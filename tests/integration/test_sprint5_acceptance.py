"""Sprint 5: spec handoff, bounded provider calls and stable errors through POST /api/chat.

The interpreter is always a stub; no test calls a real provider.
"""
import threading

import pytest

from backend.agent import Orchestrator
from backend.agent.interpreter import interpret
from backend.api.config import Settings
from backend.api.services.container import build_services
from backend.storage.sqlite_storage import SQLiteStorage


def long_spec(message=""):
    """Far larger than a task prompt can carry."""
    return {
        "site_type": "landing",
        "title": "Mavi Café",
        "pages": [
            {
                "slug": "index",
                "title": "Home",
                "sections": [
                    {
                        "heading": "Section %d" % i,
                        "body": " ".join("detail-%d-%d" % (i, j) for j in range(60)),
                    }
                    for i in range(12)
                ],
            }
        ],
    }


def agent_with(interpreter):
    return Orchestrator(interpreter=interpreter)


def tasks_of(app, project_id):
    return app.client.get("/api/tasks", params={"project_id": project_id}).json()["tasks"]


def test_long_spec_goes_through_chat_to_the_preview(make_app):
    app = make_app(agent=agent_with(long_spec))
    project_id = app.project("Mavi Café")

    response = app.chat(project_id, "Build the café page")

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "completed"
    page = (app.project_dir(project_id) / "index.html").read_text(encoding="utf-8")
    assert "detail-0-0" in page and "detail-11-59" in page
    prompts = [t["prompt"] for t in tasks_of(app, project_id)]
    assert 'Write index.html (landing site "Mavi Café")' in prompts
    assert not any("[" in p for p in prompts)


def test_all_tasks_of_a_request_share_one_spec(make_app):
    app = make_app(agent=agent_with(long_spec))
    project_id = app.project()
    assert app.chat(project_id).status_code == 200

    storage = SQLiteStorage(app.services.settings.database_path)
    specs = [storage.get_task_spec(t.id) for t in storage.list_tasks(project_id)]

    assert len(specs) > 1
    assert all(spec == specs[0] for spec in specs)
    with storage._connect() as conn:
        assert conn.execute("SELECT count(*) FROM generation_specs").fetchone()[0] == 1


def test_pending_work_resolves_its_spec_after_a_restart(make_app):
    app = make_app(agent=agent_with(long_spec))
    project_id = app.project()
    settings = app.services.settings
    spec, prompts = agent_with(long_spec).plan_spec("Build the café page")
    SQLiteStorage(settings.database_path).create_generation(project_id, spec, prompts)

    # A new process: nothing in memory, and an interpreter that would give a different answer.
    restarted = build_services(settings, agent=agent_with(interpret))
    with restarted.chat._runner.exclusive(project_id):
        restarted.chat._runner.run_pending(project_id)

    assert {t["status"] for t in tasks_of(app, project_id)} == {"succeeded"}
    page = (app.project_dir(project_id) / "index.html").read_text(encoding="utf-8")
    assert "detail-11-59" in page


def test_sprint4_task_records_are_still_run(make_app):
    app = make_app()
    project_id = app.project()
    storage = SQLiteStorage(app.services.settings.database_path)
    legacy = Orchestrator().plan("Create a landing page for Acme; section: Legacy benefits")
    assert all("[delta:" in step for step in legacy)
    for step in legacy:
        storage.create_task(project_id, "step", step)

    with app.services.chat._runner.exclusive(project_id):
        app.services.chat._runner.run_pending(project_id)

    assert {t["status"] for t in tasks_of(app, project_id)} == {"succeeded"}
    page = (app.project_dir(project_id) / "index.html").read_text(encoding="utf-8")
    assert "Legacy benefits" in page


class GeminiLikeError(RuntimeError):
    def __init__(self, status_code):
        super().__init__("secret provider detail")
        self.status_code = status_code


class InvalidModelResponse(ValueError):
    """Same name as the interpreter's error, which is how the API recognises it."""


class ReadTimeout(Exception):
    """Same name as httpx's."""


@pytest.mark.parametrize(
    "error, status, code, retryable",
    [
        (GeminiLikeError(429), 429, "provider_rate_limited", True),
        (GeminiLikeError(500), 503, "provider_unavailable", True),
        (GeminiLikeError(403), 503, "provider_unavailable", False),
        (GeminiLikeError(504), 504, "provider_timeout", True),
        (ReadTimeout("secret provider detail"), 504, "provider_timeout", True),
        (InvalidModelResponse("secret provider detail"), 502, "provider_invalid_response", True),
        (RuntimeError("secret provider detail"), 502, "agent_error", True),
    ],
)
def test_provider_failure_is_mapped_and_releases_the_project(
    make_app, error, status, code, retryable
):
    failures = [error]

    def interpreter(message):
        if failures:
            raise failures.pop()
        return long_spec()

    app = make_app(agent=agent_with(interpreter))
    project_id = app.project()

    response = app.chat(project_id)

    assert response.status_code == status, response.text
    body = response.json()["error"]
    assert (body["code"], body["retryable"]) == (code, retryable)
    assert "secret provider detail" not in response.text
    assert tasks_of(app, project_id) == []
    assert app.chat(project_id).status_code == 200


def test_busy_project_gets_409_and_a_hanging_provider_times_out(make_app):
    entered, release = threading.Event(), threading.Event()
    calls = []

    def interpreter(message):
        calls.append(message)
        if len(calls) == 1:
            entered.set()
            release.wait(10)
        return long_spec()

    app = make_app(agent=agent_with(interpreter), provider_timeout_seconds=1)
    project_id = app.project()
    first = []
    thread = threading.Thread(target=lambda: first.append(app.chat(project_id)))
    thread.start()
    try:
        assert entered.wait(5)
        busy = app.chat(project_id)
        thread.join(10)
    finally:
        release.set()

    assert busy.status_code == 409, busy.text
    assert busy.json()["error"]["code"] == "project_busy"
    assert first[0].status_code == 504, first[0].text
    assert first[0].json()["error"]["code"] == "provider_timeout"
    assert tasks_of(app, project_id) == []  # the late result is dropped
    assert app.chat(project_id).status_code == 200


def test_a_retry_with_the_same_idempotency_key_runs_after_a_failure(make_app):
    failures = [GeminiLikeError(429)]

    def interpreter(message):
        if failures:
            raise failures.pop()
        return long_spec()

    app = make_app(agent=agent_with(interpreter))
    project_id = app.project()
    headers = {"Idempotency-Key": "cafe-1"}

    assert app.chat(project_id, headers=headers).status_code == 429
    assert app.chat(project_id, headers=headers).status_code == 200


def test_offline_interpreter_is_the_default():
    assert Settings().llm_provider == ""


def test_unknown_provider_name_is_refused(tmp_path):
    settings = Settings(
        llm_provider="nope", database_path=tmp_path / "x.db", workspace_root=tmp_path
    )
    with pytest.raises(ValueError, match="LLM_PROVIDER"):
        build_services(settings)
