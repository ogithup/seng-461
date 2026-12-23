import json
import types

import pytest

from .claude_provider import (
    ClaudeProviderError,
    build_claude_interpreter,
    extract_json,
)
from .interpreter import UnsupportedRequest
from .llm_interpreter import InvalidModelResponse
from .orchestrator import Orchestrator

REQUEST = "Create a website for a cosy café called Mavi Café"
SPEC = {
    "site_type": "landing",
    "title": "Mavi Café",
    "tagline": "Specialty coffee",
    "theme": {"primary": "#5b3a29", "accent": "#e9a23b", "font": "serif", "mood": "elegant", "motif": "coffee"},
    "pages": [
        {"slug": "index", "title": "Home", "sections": [
            {"kind": "hero", "heading": "Your slow morning starts here",
             "body": "Single-origin coffee and fresh pastries.",
             "cta": {"label": "See the menu", "href": "menu.html"}},
            {"kind": "features", "heading": "Why guests come back", "items": [
                {"icon": "☕", "title": "Small batches", "body": "Roasted weekly."},
                {"icon": "🥐", "title": "Baked daily", "body": "Out of the oven before we open."},
            ]},
        ]},
        {"slug": "menu", "title": "Menu", "sections": [
            {"kind": "cards", "heading": "Favourites", "items": [
                {"title": "Flat white", "meta": "Espresso", "body": "Silky microfoam."}]}]},
    ],
}


class FakeAnthropic:
    """Stands in for anthropic.Anthropic; `replies` are returned (or raised) in order."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []
        self.messages = types.SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        text, stop = reply if isinstance(reply, tuple) else (reply, "end_turn")
        block = types.SimpleNamespace(type="text", text=text)
        return types.SimpleNamespace(content=[block], stop_reason=stop)


@pytest.fixture
def install(monkeypatch):
    import anthropic

    def _install(replies):
        fake = FakeAnthropic(replies)
        monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
        monkeypatch.setattr(anthropic, "Anthropic", lambda **kwargs: fake)
        return fake

    return _install


def ok(spec=SPEC):
    return json.dumps({"status": "supported", "spec": spec})


def test_extract_json_handles_fences_and_preamble():
    assert json.loads(extract_json('```json\n{"a": 1}\n```')) == {"a": 1}
    assert json.loads(extract_json('Sure! {"a": {"b": 2}} Enjoy.')) == {"a": {"b": 2}}
    assert extract_json("no json here") == "no json here"


def test_missing_key_is_a_clear_error(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        build_claude_interpreter()


def test_valid_answer_becomes_a_multi_page_spec_with_design(install):
    fake = install(["```json\n" + ok() + "\n```"])
    spec = build_claude_interpreter()(REQUEST)

    assert [p["slug"] for p in spec["pages"]] == ["index", "menu"]
    assert spec["theme"]["mood"] == "elegant"
    assert spec["pages"][0]["sections"][1]["items"][0]["icon"] == "☕"
    call = fake.calls[0]
    assert call["model"] == "claude-sonnet-5-6"
    assert call["messages"] == [{"role": "user", "content": REQUEST}]
    assert "design engine" in call["system"]


def test_model_can_be_overridden(install, monkeypatch):
    fake = install([ok()])
    monkeypatch.setenv("CLAUDE_MODEL", "claude-haiku-5-5")
    build_claude_interpreter()(REQUEST)
    assert fake.calls[0]["model"] == "claude-haiku-5-5"


def test_designed_spec_reaches_generated_files(install):
    install([ok()])
    agent = Orchestrator(interpreter=build_claude_interpreter())
    spec, steps = agent.plan_spec(REQUEST)
    paths = [s.split()[1] for s in steps]
    assert paths == [
        "index.html", "images/art-1.svg", "images/art-2.svg", "images/art-3.svg",
        "images/hero.svg", "menu.html", "script.js", "style.css",
    ]

    task = {"prompt": steps[0]}
    html = agent.next_action(task, None, spec=spec)["content"]
    css = agent.next_action({"prompt": steps[-1]}, None, spec=spec)["content"]
    svg = agent.next_action({"prompt": steps[4]}, None, spec=spec)["content"]
    assert svg.startswith("<svg") and "coffee" in svg.lower()
    assert "mood-elegant" in html and 'class="icon"' in html and "☕" in html
    assert "#5b3a29" in css


def test_unsupported_answer_is_not_retried(install):
    fake = install(['{"status": "unsupported"}'])
    with pytest.raises(UnsupportedRequest):
        build_claude_interpreter()("Explain gravity")
    assert len(fake.calls) == 1


def test_invalid_first_answer_is_retried_once(install):
    fake = install(["not json", ok()])
    assert build_claude_interpreter()(REQUEST)["title"] == "Mavi Café"
    assert len(fake.calls) == 2


def test_two_invalid_answers_fail_with_invalid_response(install):
    fake = install(["not json", '{"status": "supported", "spec": {"title": "x"}}'])
    with pytest.raises(InvalidModelResponse):
        build_claude_interpreter()(REQUEST)
    assert len(fake.calls) == 2


def test_truncated_answer_is_invalid(install):
    install([(ok(), "max_tokens"), (ok(), "max_tokens")])
    with pytest.raises(InvalidModelResponse):
        build_claude_interpreter()(REQUEST)


def test_too_many_pages_is_invalid(install):
    pages = [{"slug": "index", "title": "Home", "sections": [{"heading": "a", "body": "b"}]}] + [
        {"slug": "p%d" % i, "title": "P%d" % i, "sections": [{"heading": "a", "body": "b"}]}
        for i in range(5)
    ]
    install([ok(dict(SPEC, pages=pages))] * 2)
    with pytest.raises(InvalidModelResponse):
        build_claude_interpreter()(REQUEST)


@pytest.mark.parametrize("status", [401, 429, 500, 529])
def test_api_errors_carry_the_status_code(install, status):
    import anthropic
    import httpx

    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    error = anthropic.APIStatusError(
        "boom", response=httpx.Response(status, request=request), body=None
    )
    install([error])
    with pytest.raises(ClaudeProviderError) as caught:
        build_claude_interpreter()(REQUEST)
    assert caught.value.status_code == status
    assert "boom" not in str(caught.value)


def test_timeout_maps_to_504(install):
    import anthropic
    import httpx

    install([anthropic.APITimeoutError(request=httpx.Request("POST", "https://api.anthropic.com"))])
    with pytest.raises(ClaudeProviderError) as caught:
        build_claude_interpreter()(REQUEST)
    assert caught.value.status_code == 504
