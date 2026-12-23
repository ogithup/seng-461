"""Claude interpreter through the real chat endpoint, with only the Anthropic client stubbed."""

import json
import types

import anthropic
import httpx

from backend.agent import Orchestrator
from backend.agent.claude_provider import build_claude_interpreter
from backend.agent.test_claude_provider import SPEC, FakeAnthropic

REQUEST = "Create a website for a cosy café called Mavi Café"


def _status_error(status):
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    return anthropic.APIStatusError("private provider detail", response=httpx.Response(status, request=request), body=None)


def test_claude_chat_maps_errors_then_serves_a_designed_site_with_images(make_app, monkeypatch, caplog):
    fake = FakeAnthropic([
        '{"status":"unsupported"}',
        _status_error(429),
        _status_error(401),
        "no json at all", "still no json",
        json.dumps({"status": "supported", "spec": SPEC}),
    ])
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(anthropic, "Anthropic", lambda **kwargs: fake)

    app = make_app(agent=Orchestrator(interpreter=build_claude_interpreter()))
    project_id = app.project("Mavi Café")

    for request, status, code in (
        ("Explain gravity", 422, "unsupported_request"),
        (REQUEST, 429, "provider_rate_limited"),
        (REQUEST, 503, "provider_unavailable"),
        (REQUEST, 502, "provider_invalid_response"),
    ):
        response = app.chat(project_id, request)
        assert response.status_code == status, response.text
        assert response.json()["error"]["code"] == code
        assert app.client.get("/api/tasks", params={"project_id": project_id}).json()["tasks"] == []
    assert "private provider detail" not in caplog.text

    response = app.chat(project_id, REQUEST)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "completed"

    preview = app.client.get("/api/preview", params={"project_id": project_id}).json()
    page = app.client.get(preview["url"])
    assert "Your slow morning starts here" in page.text and "mood-elegant" in page.text
    assert 'class="hero-art"' in page.text

    menu = app.client.get(preview["url"] + "menu.html")
    assert "Flat white" in menu.text and 'class="card-art"' in menu.text

    picture = app.client.get(preview["url"] + "images/hero.svg")
    assert picture.status_code == 200
    assert picture.headers["content-type"].startswith("image/svg+xml")
    assert "<svg" in picture.text
