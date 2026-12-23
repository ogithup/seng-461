"""Claude transport for the website request interpreter.

Configured only from the backend process's environment:

    LLM_PROVIDER=claude
    ANTHROPIC_API_KEY=...          (never commit it; it is read from the environment only)
    CLAUDE_MODEL=claude-sonnet-5-6 (optional)
"""

import json
import os

from .llm_interpreter import InvalidModelResponse, LLMInterpreter
from .prompts import CLAUDE_SPEC_PROMPT

DEFAULT_MODEL = "claude-sonnet-5-6"
MAX_PAGES = 4
MAX_OUTPUT_TOKENS = 6000


class ClaudeProviderError(RuntimeError):
    """Claude could not complete the request. `status_code` follows the API error contract."""

    def __init__(self, status_code: int):
        self.status_code = status_code
        super().__init__("Claude request failed (HTTP %s)." % status_code)


def extract_json(text: str) -> str:
    """The JSON object inside a model answer, tolerating code fences or a short preamble."""
    text = (text or "").strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return text
    return text[start:end + 1]


def _retrying(interpreter: LLMInterpreter):
    """One more attempt when the first answer is not a usable spec (models are not deterministic)."""

    def interpret(message: str) -> dict:
        try:
            return interpreter(message)
        except InvalidModelResponse:
            return interpreter(message)

    return interpret


def build_claude_interpreter(*, timeout_seconds: float = 45.0):
    """Create an interpreter that asks Claude for a complete, designed website spec."""
    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Set ANTHROPIC_API_KEY before enabling the Claude interpreter.")

    import anthropic

    model = os.environ.get("CLAUDE_MODEL", "").strip() or DEFAULT_MODEL
    client = anthropic.Anthropic(api_key=api_key, timeout=timeout_seconds, max_retries=0)

    def complete(message: str) -> str:
        try:
            response = client.messages.create(
                model=model,
                max_tokens=MAX_OUTPUT_TOKENS,
                system=CLAUDE_SPEC_PROMPT,
                messages=[{"role": "user", "content": message}],
            )
        except anthropic.APITimeoutError:
            raise ClaudeProviderError(504) from None
        except anthropic.APIStatusError as exc:
            raise ClaudeProviderError(exc.status_code) from None
        except anthropic.APIConnectionError:
            raise ClaudeProviderError(503) from None
        if getattr(response, "stop_reason", None) == "max_tokens":
            raise InvalidModelResponse("Claude's answer was cut off.")
        text = "".join(
            block.text for block in response.content if getattr(block, "type", "") == "text"
        )
        return extract_json(text)

    return _retrying(LLMInterpreter(complete, max_pages=MAX_PAGES))
