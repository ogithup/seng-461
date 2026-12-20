import json

import pytest

from .interpreter import UnsupportedRequest
from .llm_interpreter import InvalidModelResponse, LLMInterpreter
from .orchestrator import Orchestrator


CAFE_REQUEST = "Build a landing page for Mavi Café with a welcome and weekday hours."
CAFE_SPEC = {
    "site_type": "landing",
    "title": "Mavi Café",
    "pages": [
        {
            "slug": "index",
            "title": "Home",
            "sections": [
                {"heading": "Welcome to Mavi Café", "body": "Come in for a coffee."},
                {"heading": "Opening hours", "body": "Weekdays, 9:00 to 18:00."},
            ],
        }
    ],
}


def test_stubbed_model_copy_reaches_generated_html():
    def complete(message):
        assert message == CAFE_REQUEST
        return json.dumps({"status": "supported", "spec": CAFE_SPEC})

    agent = Orchestrator(interpreter=LLMInterpreter(complete))
    index_task = agent.plan(CAFE_REQUEST)[0]
    action = agent.next_action({"prompt": index_task}, None)

    assert action["path"] == "index.html"
    assert "Welcome to Mavi Café" in action["content"]
    assert "Weekdays, 9:00 to 18:00." in action["content"]


def test_unsupported_model_result_uses_existing_agent_error():
    interpreter = LLMInterpreter(lambda _: '{"status": "unsupported"}')
    with pytest.raises(UnsupportedRequest) as error:
        interpreter("Explain gravity")
    assert error.value.code == "unsupported_request"


@pytest.mark.parametrize(
    "response",
    [
        None,
        "Here is a website",
        "[]",
        '{"status": "supported"}',
        '{"status": "supported", "spec": {"title": "Incomplete"}}',
        json.dumps({
            "status": "supported",
            "spec": {
                **CAFE_SPEC,
                "pages": CAFE_SPEC["pages"] + [
                    {**CAFE_SPEC["pages"][0], "slug": "about"},
                ],
            },
        }),
    ],
)
def test_invalid_model_responses_are_rejected(response):
    with pytest.raises(InvalidModelResponse):
        LLMInterpreter(lambda _: response)(CAFE_REQUEST)


def test_gemini_adapter_uses_backend_config_and_validates_response(monkeypatch):
    from types import SimpleNamespace

    from google import genai

    from .gemini_provider import build_gemini_interpreter

    def generate_content(*, model, contents, config):
        assert model == "test-model"
        assert contents == CAFE_REQUEST
        assert config["response_mime_type"] == "application/json"
        assert "site_type" in config["system_instruction"]
        return SimpleNamespace(text=json.dumps({"status": "supported", "spec": CAFE_SPEC}))

    def client(*, api_key, http_options):
        assert api_key == "fake-test-key"
        assert http_options == {"timeout": 15_000}
        return SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))

    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "test-model")
    monkeypatch.setattr(genai, "Client", client)
    assert build_gemini_interpreter()(CAFE_REQUEST)["title"] == "Mavi Café"


def test_gemini_adapter_requires_its_own_key(monkeypatch):
    from .gemini_provider import build_gemini_interpreter

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="Set GEMINI_API_KEY"):
        build_gemini_interpreter()
