"""Exercise the Sprint 5 interpreter through chat with only Gemini stubbed."""

import json
from types import SimpleNamespace

from google import genai
from google.genai import errors

from backend.agent import Orchestrator
from backend.agent.gemini_provider import build_gemini_interpreter
from backend.agent.test_llm_interpreter import CAFE_REQUEST, CAFE_SPEC


def test_gemini_chat_rejects_bad_output_and_serves_a_preview(make_app, monkeypatch, caplog):
    responses = iter([
        '{"status":"unsupported"}',
        '{"status":"supported","spec":{}}',
        None,
        json.dumps({"status": "supported", "spec": CAFE_SPEC}),
    ])

    class ProviderAPIError(Exception):
        code = 429

    def generate_content(**kwargs):
        response = next(responses)
        if response is None:
            raise ProviderAPIError("private provider detail")
        return SimpleNamespace(text=response)

    monkeypatch.setattr(errors, "APIError", ProviderAPIError)

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(
        genai,
        "Client",
        lambda **kwargs: SimpleNamespace(
            models=SimpleNamespace(generate_content=generate_content),
        ),
    )

    app = make_app(agent=Orchestrator(interpreter=build_gemini_interpreter()))
    project_id = app.project("Mavi Café")

    for request, status, code in (
        ("Explain gravity", 422, "unsupported_request"),
        (CAFE_REQUEST, 502, "provider_invalid_response"),
        (CAFE_REQUEST, 429, "provider_rate_limited"),
    ):
        response = app.chat(project_id, request)
        assert response.status_code == status, response.text
        assert response.json()["error"]["code"] == code
        tasks = app.client.get("/api/tasks", params={"project_id": project_id})
        assert tasks.json()["tasks"] == []

    assert "Gemini request failed (HTTP 429)" in caplog.text
    assert "private provider detail" not in caplog.text

    response = app.chat(project_id, CAFE_REQUEST)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "completed"

    preview = app.client.get("/api/preview", params={"project_id": project_id})
    assert preview.status_code == 200, preview.text
    page = app.client.get(preview.json()["url"])
    assert page.status_code == 200, page.text
    assert "Welcome to Mavi Café" in page.text
    assert "Weekdays, 9:00 to 18:00." in page.text
