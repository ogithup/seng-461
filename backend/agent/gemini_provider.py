"""Gemini transport for the website request interpreter."""

import os

from .llm_interpreter import LLMInterpreter
from .prompts import WEBSITE_SPEC_PROMPT

DEFAULT_MODEL = "gemini-3.1-flash-lite"


class GeminiProviderError(RuntimeError):
    """Gemini could not complete the request."""

    def __init__(self, status_code: int):
        self.status_code = status_code
        super().__init__("Gemini request failed (HTTP %s)." % status_code)


def build_gemini_interpreter(*, timeout_ms: int = 15_000) -> LLMInterpreter:
    """Create an interpreter using the backend process's Gemini configuration."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Set GEMINI_API_KEY before enabling the Gemini interpreter.")

    from google import genai
    from google.genai.errors import APIError

    model = os.environ.get("GEMINI_MODEL", "").strip() or DEFAULT_MODEL
    client = genai.Client(api_key=api_key, http_options={"timeout": timeout_ms})

    def complete(message: str) -> str:
        try:
            response = client.models.generate_content(
                model=model,
                contents=message,
                config={
                    "system_instruction": WEBSITE_SPEC_PROMPT,
                    "response_mime_type": "application/json",
                },
            )
        except APIError as exc:
            raise GeminiProviderError(exc.code) from None
        return response.text or ""

    return LLMInterpreter(complete)
