"""Tests for Sprint 5 WebsiteSpec persistence, task linking, and Sprint 4 legacy compatibility."""
import base64
import copy
import json
import sqlite3

import pytest

from backend.agent import Orchestrator
from backend.api.config import Settings
from backend.api.schemas.enums import RunStatus, TaskStatus
from backend.api.services.container import build_services
from backend.generator import normalize_spec
from backend.storage.models import NotFoundError, ValidationError
from backend.storage.sqlite_storage import GenerationSpecRecord, SQLiteStorage
from tests.generator.specs import CAFE_SPEC


def _long_cafe_spec(message: str = "") -> dict:
    """Return a large validated WebsiteSpec whose serialized JSON exceeds 500 characters."""
    return {
        "site_type": "landing",
        "title": "Mavi Café",
        "tagline": "Neighborhood coffee and warm pastries.",
        "pages": [
            {
                "slug": "index",
                "title": "Home",
                "sections": [
                    {
                        "heading": "Section %d" % i,
                        "body": " ".join("brew-note-%d-%d" % (i, j) for j in range(30)),
                    }
                    for i in range(6)
                ],
            }
        ],
        "theme": {"primary": "#1e3a8a", "accent": "#f59e0b", "font": "serif"},
    }


def _assert_prompt_is_readable_without_serialized_spec(prompt: str, spec: dict) -> None:
    """Assert task prompts stay human-readable and do not embed serialized spec payloads."""
    assert json.dumps(spec, ensure_ascii=False) not in prompt
    assert json.dumps(spec, ensure_ascii=True) not in prompt
    assert "{" not in prompt
    assert "[spec:" not in prompt
    assert "[delta:" not in prompt
    first_section = spec["pages"][0]["sections"][0]
    if first_section.get("body"):
        assert first_section["body"] not in prompt


def test_save_fetch_and_link_spec_across_restart(tmp_path):
    """Saving a validated WebsiteSpec and linking pending tasks via create_tasks_for_spec
    and create_task(..., spec_id=...) resolves the identical spec after closing and
    reopening SQLite.
    """
    db_path = tmp_path / "specs.db"
    raw_spec = copy.deepcopy(CAFE_SPEC)
    raw_spec["tagline"] = "Fresh coffee every morning."
    raw_spec["theme"] = {"primary": "#1e3a8a", "accent": "#f59e0b", "font": "serif"}
    normalized_spec = normalize_spec(raw_spec)
    caller_copy = copy.deepcopy(normalized_spec)

    storage1 = SQLiteStorage(db_path)
    project = storage1.create_project("Mavi Café")
    saved = storage1.save_spec(project.id, caller_copy)
    assert isinstance(saved, GenerationSpecRecord)
    assert saved.project_id == project.id
    assert saved.spec == normalized_spec
    assert saved.created_at.tzinfo is not None

    # Mutating caller dict after save_spec must not mutate saved record or DB row.
    caller_copy["title"] = "Mutated Title"
    caller_copy["pages"][0]["sections"][0]["body"] = "Mutated Body"

    batch_tasks = storage1.create_tasks_for_spec(
        project.id,
        saved.id,
        [
            'Write index.html (landing site "Mavi Café")',
            'Write script.js (landing site "Mavi Café")',
        ],
    )
    extra_task = storage1.create_task(
        project.id,
        "step",
        'Write style.css (landing site "Mavi Café")',
        spec_id=saved.id,
    )
    all_tasks = batch_tasks + [extra_task]
    for task in all_tasks:
        _assert_prompt_is_readable_without_serialized_spec(task.prompt, normalized_spec)

    del storage1

    # Reopen SQLite from scratch to simulate a full process restart.
    storage2 = SQLiteStorage(db_path)
    assert storage2.get_spec(saved.id) == saved
    assert storage2.get_spec(saved.id, project_id=project.id) == saved
    assert storage2.list_specs(project.id) == [saved]

    reopened_tasks = storage2.list_tasks(project.id)
    assert [t.id for t in reopened_tasks] == [t.id for t in all_tasks]
    assert all(t.status == "pending" for t in reopened_tasks)

    for task in reopened_tasks:
        assert storage2.get_task_spec_id(task.id) == saved.id
        resolved_spec = storage2.get_task_spec(task.id)
        assert resolved_spec == normalized_spec


def test_create_generation_persists_one_spec_for_all_tasks_and_survives_restart(tmp_path):
    """create_generation atomically persists one spec per request, keeps task prompts
    readable, and lets pending tasks resolve and render the exact spec after restart.
    """
    db_path = tmp_path / "generation.db"
    workspace_root = tmp_path / "workspaces"

    spec, prompts = Orchestrator(interpreter=_long_cafe_spec).plan_spec("Build Mavi Café")
    assert len(json.dumps(spec)) > 500
    assert len(prompts) == 3

    storage1 = SQLiteStorage(db_path)
    project = storage1.create_project("Mavi Café")
    created_tasks = storage1.create_generation(project.id, spec, prompts)
    assert len(created_tasks) == 3
    for task in created_tasks:
        assert task.status == "pending"
        _assert_prompt_is_readable_without_serialized_spec(task.prompt, spec)

    del storage1

    # Restart SQLite and services with the default deterministic interpreter only.
    storage2 = SQLiteStorage(db_path)
    specs = storage2.list_specs(project.id)
    assert len(specs) == 1
    assert specs[0].spec == spec

    pending_tasks = storage2.list_tasks(project.id)
    assert all(t.status == "pending" for t in pending_tasks)
    assert {storage2.get_task_spec_id(t.id) for t in pending_tasks} == {specs[0].id}
    for task in pending_tasks:
        assert storage2.get_task_spec(task.id) == spec

    settings = Settings(
        workspace_root=workspace_root,
        database_path=db_path,
        rate_limit_per_minute=0,
    )
    restarted = build_services(settings, agent=Orchestrator())
    with restarted.chat._runner.exclusive(project.id):
        restarted.chat._runner.run_pending(project.id)

    state = restarted.tasks.state(project.id)
    assert state.status == RunStatus.COMPLETED
    assert [t.status for t in state.tasks] == [TaskStatus.SUCCEEDED] * 3

    index_html = (restarted.workspace.project_dir(project.id) / "index.html").read_text(
        encoding="utf-8"
    )
    assert "Mavi Café" in index_html
    assert "brew-note-0-0" in index_html
    assert "brew-note-5-29" in index_html


def test_spec_validation_project_scoping_and_atomic_rollback(tmp_path):
    """Invalid specs/prompts/IDs raise ValidationError without partial writes, and missing
    or cross-project references raise NotFoundError.
    """
    storage = SQLiteStorage(tmp_path / "validation.db")
    project_a = storage.create_project("Project A")
    project_b = storage.create_project("Project B")
    valid_spec = normalize_spec(copy.deepcopy(CAFE_SPEC))

    for bad_spec in ({}, [], "not-a-dict", None, {"bad": {1, 2}}, {"title": float("nan")}):
        with pytest.raises(ValidationError):
            storage.save_spec(project_a.id, bad_spec)  # type: ignore[arg-type]
        with pytest.raises(ValidationError):
            storage.create_generation(
                project_a.id, bad_spec, ['Write index.html (landing site "Mavi Café")']  # type: ignore[arg-type]
            )

    for bad_prompts in ("Write index.html", b"Write index.html", [], ["Write index.html", "   "]):
        with pytest.raises(ValidationError):
            storage.create_generation(project_a.id, valid_spec, bad_prompts)  # type: ignore[arg-type]

    assert storage.list_specs(project_a.id) == []
    assert storage.list_tasks(project_a.id) == []

    spec_a = storage.save_spec(project_a.id, valid_spec)

    for bad_spec_id in (0, -1, "1", True, None):
        if bad_spec_id is not None:
            with pytest.raises(ValidationError):
                storage.create_task(
                    project_a.id, "step", "Write index.html", spec_id=bad_spec_id  # type: ignore[arg-type]
                )
        with pytest.raises(ValidationError):
            storage.create_tasks_for_spec(
                project_a.id, bad_spec_id, ["Write index.html"]  # type: ignore[arg-type]
            )

    # Missing project or missing spec ID -> NotFoundError
    with pytest.raises(NotFoundError):
        storage.save_spec(999, valid_spec)
    with pytest.raises(NotFoundError):
        storage.create_generation(999, valid_spec, ["Write index.html"])
    with pytest.raises(NotFoundError):
        storage.create_task(project_a.id, "step", "Write index.html", spec_id=999)
    with pytest.raises(NotFoundError):
        storage.create_tasks_for_spec(project_a.id, 999, ["Write index.html"])

    # Cross-project spec link is refused without inserting tasks
    with pytest.raises(NotFoundError):
        storage.create_task(project_b.id, "step", "Write index.html", spec_id=spec_a.id)
    with pytest.raises(NotFoundError):
        storage.create_tasks_for_spec(project_b.id, spec_a.id, ["Write index.html"])
    assert storage.list_tasks(project_b.id) == []

    # Missing lookups return None / empty list
    assert storage.get_spec(spec_a.id, project_id=project_b.id) is None
    assert storage.get_spec(999) is None
    assert storage.list_specs(999) == []
    assert storage.get_task_spec(999) is None
    assert storage.get_task_spec_id(999) is None


def test_sprint4_legacy_database_with_delta_and_spec_payloads_reads_and_runs_without_manual_migration(
    tmp_path,
):
    """A Sprint 4 database (user_version=1, no generation_specs/task_specs tables) containing
    [delta:...], [spec:...], and plain task prompts upgrades automatically on open, keeps all
    legacy records readable, returns None for get_task_spec, and executes pending legacy tasks.
    """
    db_path = tmp_path / "sprint4_legacy.db"
    workspace_root = tmp_path / "workspaces"

    # Build realistic Sprint 4 [delta:...] prompts using Orchestrator().plan().
    delta_prompts = Orchestrator().plan(
        "Create a landing page for Solar Grid; section: Clean Energy; primary: #112233"
    )
    assert any("[delta:" in p for p in delta_prompts)

    # Build realistic Sprint 4 [spec:...] prompts using base64url-encoded WebsiteSpec JSON.
    spec_payload_dict = normalize_spec(
        {
            "site_type": "blog",
            "title": "Field Journal",
            "pages": [
                {
                    "slug": "index",
                    "title": "Home",
                    "sections": [
                        {
                            "heading": "Trail Dispatch",
                            "body": "Notes recorded directly from the field.",
                        }
                    ],
                }
            ],
        }
    )
    encoded_spec = (
        base64.urlsafe_b64encode(
            json.dumps(spec_payload_dict, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        )
        .decode("ascii")
        .rstrip("=")
    )
    spec_prompts = [
        'Write %s (blog site "Field Journal") [spec:%s]' % (fname, encoded_spec)
        for fname in ("index.html", "script.js", "style.css")
    ]
    plain_prompt = 'Write index.html (portfolio site "Ada")'

    # Construct a Sprint 4 schema (user_version = 1, before generation_specs/task_specs existed).
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(
        """
        CREATE TABLE projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            started_at TEXT NOT NULL
        );
        CREATE INDEX idx_sessions_project ON sessions(project_id);
        CREATE TABLE tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            type TEXT NOT NULL,
            prompt TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending'
        );
        CREATE INDEX idx_tasks_project ON tasks(project_id);
        CREATE TABLE executions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
            command TEXT NOT NULL,
            status TEXT NOT NULL,
            stdout TEXT NOT NULL DEFAULT '',
            stderr TEXT NOT NULL DEFAULT '',
            retry_count INTEGER NOT NULL DEFAULT 0,
            duration_ms INTEGER NOT NULL DEFAULT 0,
            reason TEXT,
            created_at TEXT NOT NULL
        );
        CREATE INDEX idx_executions_task ON executions(task_id);
        CREATE TABLE idempotency_keys (
            owner TEXT NOT NULL,
            scope TEXT NOT NULL,
            key TEXT NOT NULL,
            fingerprint TEXT NOT NULL,
            status_code INTEGER,
            response_json TEXT,
            created_at REAL NOT NULL,
            PRIMARY KEY (owner, scope, key)
        );
        CREATE INDEX idx_idempotency_created ON idempotency_keys(created_at);
        CREATE TABLE file_metadata (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            path TEXT NOT NULL,
            size_bytes INTEGER NOT NULL,
            sha256 TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE (project_id, path)
        );
        CREATE INDEX idx_file_metadata_project ON file_metadata(project_id);
        PRAGMA user_version = 1;
        """
    )

    p_delta_pending = conn.execute(
        "INSERT INTO projects (name, created_at) VALUES (?, ?)",
        ("Solar Grid Pending", "2026-11-15T10:00:00Z"),
    ).lastrowid
    p_delta_done = conn.execute(
        "INSERT INTO projects (name, created_at) VALUES (?, ?)",
        ("Solar Grid Completed", "2026-11-15T10:05:00Z"),
    ).lastrowid
    p_spec_pending = conn.execute(
        "INSERT INTO projects (name, created_at) VALUES (?, ?)",
        ("Field Journal", "2026-11-15T10:10:00Z"),
    ).lastrowid
    p_plain_pending = conn.execute(
        "INSERT INTO projects (name, created_at) VALUES (?, ?)",
        ("Ada Portfolio", "2026-11-15T10:15:00Z"),
    ).lastrowid

    conn.execute(
        "INSERT INTO sessions (project_id, started_at) VALUES (?, ?)",
        (p_delta_done, "2026-11-15T10:05:00Z"),
    )

    for prompt in delta_prompts:
        conn.execute(
            "INSERT INTO tasks (project_id, type, prompt, status) VALUES (?, 'step', ?, 'pending')",
            (p_delta_pending, prompt),
        )

    done_task_id = conn.execute(
        "INSERT INTO tasks (project_id, type, prompt, status) VALUES (?, 'step', ?, 'succeeded')",
        (p_delta_done, delta_prompts[0]),
    ).lastrowid
    conn.execute(
        "INSERT INTO executions (task_id, command, status, stdout, stderr, retry_count, duration_ms, reason, created_at)"
        " VALUES (?, 'write_file index.html', 'succeeded', 'wrote index.html', '', 0, 14, 'generated index.html', ?)",
        (done_task_id, "2026-11-15T10:05:05Z"),
    )

    for prompt in spec_prompts:
        conn.execute(
            "INSERT INTO tasks (project_id, type, prompt, status) VALUES (?, 'step', ?, 'pending')",
            (p_spec_pending, prompt),
        )

    conn.execute(
        "INSERT INTO tasks (project_id, type, prompt, status) VALUES (?, 'step', ?, 'pending')",
        (p_plain_pending, plain_prompt),
    )

    conn.commit()
    conn.close()

    # Opening with SQLiteStorage automatically applies Migration 2 & Migration 3.
    storage = SQLiteStorage(db_path)
    version = sqlite3.connect(db_path).execute("PRAGMA user_version").fetchone()[0]
    assert version == 3

    assert [p.id for p in storage.list_projects()] == [
        p_delta_pending,
        p_delta_done,
        p_spec_pending,
        p_plain_pending,
    ]
    assert [t.prompt for t in storage.list_tasks(p_delta_pending)] == delta_prompts
    assert [t.prompt for t in storage.list_tasks(p_delta_done)] == [delta_prompts[0]]
    assert [t.prompt for t in storage.list_tasks(p_spec_pending)] == spec_prompts
    assert [t.prompt for t in storage.list_tasks(p_plain_pending)] == [plain_prompt]

    done_execs = storage.list_executions(p_delta_done)
    assert len(done_execs) == 1
    assert done_execs[0].status == "succeeded"

    for pid in (p_delta_pending, p_delta_done, p_spec_pending, p_plain_pending):
        assert storage.list_specs(pid) == []
        for task in storage.list_tasks(pid):
            assert storage.get_task_spec(task.id) is None
            assert storage.get_task_spec_id(task.id) is None

    # Execute pending Sprint 4 tasks ([delta:...], [spec:...], and plain) through real services.
    services = build_services(
        Settings(workspace_root=workspace_root, database_path=db_path, rate_limit_per_minute=0)
    )
    for pid in (p_delta_pending, p_spec_pending, p_plain_pending):
        with services.chat._runner.exclusive(pid):
            services.chat._runner.run_pending(pid)
        assert services.tasks.state(pid).status == RunStatus.COMPLETED

    delta_html = (services.workspace.project_dir(p_delta_pending) / "index.html").read_text(
        encoding="utf-8"
    )
    delta_css = (services.workspace.project_dir(p_delta_pending) / "style.css").read_text(
        encoding="utf-8"
    )
    assert "Solar Grid" in delta_html
    assert "Clean Energy" in delta_html
    assert "#112233" in delta_css

    spec_html = (services.workspace.project_dir(p_spec_pending) / "index.html").read_text(
        encoding="utf-8"
    )
    assert "Field Journal" in spec_html
    assert "Trail Dispatch" in spec_html
    assert "Notes recorded directly from the field." in spec_html

    plain_html = (services.workspace.project_dir(p_plain_pending) / "index.html").read_text(
        encoding="utf-8"
    )
    assert "Ada" in plain_html

    # Sprint 5 spec-linked generations work cleanly alongside legacy records in the same DB.
    sprint5_spec, sprint5_prompts = Orchestrator(interpreter=lambda _: CAFE_SPEC).plan_spec(
        "Build café page"
    )
    new_tasks = storage.create_generation(p_delta_done, sprint5_spec, sprint5_prompts)
    assert len(new_tasks) == 3
    assert all(storage.get_task_spec(t.id) == sprint5_spec for t in new_tasks)
    assert storage.get_task_spec(done_task_id) is None
