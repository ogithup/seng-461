"""Translate structured model responses into validated website specifications."""

import json
from typing import Callable

from backend.generator import normalize_spec
from backend.generator.spec import SpecError

from .interpreter import UnsupportedRequest


class InvalidModelResponse(ValueError):
    """The model returned a response the application cannot use."""


class LLMInterpreter:
    """Adapter for the orchestrator's existing interpreter callable."""

    def __init__(self, complete: Callable[[str], str]):
        self._complete = complete

    def __call__(self, message: str) -> dict:
        response = self._complete(message)
        if not isinstance(response, str):
            raise InvalidModelResponse("Expected model response text.")

        try:
            result = json.loads(response)
        except (ValueError, RecursionError):
            raise InvalidModelResponse("Expected a JSON model response.") from None

        if not isinstance(result, dict):
            raise InvalidModelResponse("Expected a model response object.")

        if result == {"status": "unsupported"}:
            error = UnsupportedRequest("Describe a website you want to build, such as a café landing page.")
            error.user_message = str(error)
            raise error

        if result.keys() != {"status", "spec"} or result["status"] != "supported":
            raise InvalidModelResponse("Model response does not match the expected format.")

        try:
            spec = normalize_spec(result["spec"])
        except SpecError:
            raise InvalidModelResponse("Model returned an invalid website specification.") from None

        if [page["slug"] for page in spec["pages"]] != ["index"]:
            raise InvalidModelResponse("Expected a single index page in the website specification.")

        return spec
