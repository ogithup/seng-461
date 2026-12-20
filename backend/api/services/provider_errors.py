"""Bounded planning calls and stable API errors for provider failures.

The codes and the recognition order are in docs/sprint5-contracts.md, section 4. Exceptions are
recognised by their attributes and names so the API does not import any provider SDK.
"""
import threading
from typing import Any, Callable, Optional

from backend.api.errors import ApiError

TIMEOUT = "provider_timeout"
RATE_LIMITED = "provider_rate_limited"
INVALID_RESPONSE = "provider_invalid_response"
UNAVAILABLE = "provider_unavailable"

_ERRORS = {
    TIMEOUT: (504, "The language model took too long to answer. Try again."),
    RATE_LIMITED: (429, "The language model is receiving too many requests. Try again shortly."),
    INVALID_RESPONSE: (502, "The language model returned an unusable answer. Try again."),
    UNAVAILABLE: (503, "The language model is not available right now."),
}


class PlanningTimeout(TimeoutError):
    """Planning did not finish in time."""


def call_with_timeout(call: Callable[[], Any], seconds: float) -> Any:
    """Return `call()`, or raise PlanningTimeout after `seconds`.

    A thread cannot be killed, so a late call keeps running and its result is dropped. `call`
    must therefore have no side effects; planning has none. The provider client also gets its
    own network timeout, which ends the abandoned thread.
    """
    outcome = {}
    done = threading.Event()

    def work() -> None:
        try:
            outcome["value"] = call()
        except BaseException as exc:  # re-raised in the request thread
            outcome["error"] = exc
        finally:
            done.set()

    threading.Thread(target=work, name="agent-plan", daemon=True).start()
    if not done.wait(seconds):
        raise PlanningTimeout("planning exceeded %s seconds" % seconds)
    if "error" in outcome:
        raise outcome["error"]
    return outcome["value"]


def provider_error(exc: BaseException, project_id: int) -> Optional[ApiError]:
    """The API error for a provider failure, or None if `exc` is something else.

    Only fixed messages are used: provider error text never reaches the browser.
    """
    name = type(exc).__name__
    status = getattr(exc, "status_code", None)
    retryable = True

    if getattr(exc, "code", None) in _ERRORS:
        code = exc.code
    elif name == "InvalidModelResponse":
        code = INVALID_RESPONSE
    elif isinstance(status, int):
        if status == 429:
            code = RATE_LIMITED
        elif status in (408, 504):
            code = TIMEOUT
        else:
            code = UNAVAILABLE
            retryable = status >= 500
    elif isinstance(exc, TimeoutError) or name.endswith(("Timeout", "TimeoutError")):
        code = TIMEOUT
    elif type(exc).__module__.split(".")[0] == "httpx":
        code = UNAVAILABLE
    else:
        return None

    http_status, message = _ERRORS[code]
    return ApiError(http_status, code, message, retryable=retryable, project_id=project_id)
