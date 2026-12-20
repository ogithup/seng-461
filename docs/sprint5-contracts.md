# Sprint 5 contracts (published by Oğuz, base branch `integration/sprint-5`)

Goal: one real LLM provider behind the existing interpreter callable, with stable errors and a
spec handoff that survives a restart. The deterministic interpreter stays the default.

## 1. Branches

Feature branches start from `integration/sprint-5` and open their PR against it.
`integration/sprint-5` goes to `main` after the integration checks in section 7.

## 2. Interpreter interface (unchanged)

```python
interpreter(message: str) -> dict     # a WebsiteSpec; validated with normalize_spec
```

It raises an explicit error otherwise. It is injected as `Orchestrator(interpreter=...)`.
The first LLM flow supports one `index` page using the existing fields. Supplied facts are kept;
details the user did not give are omitted.

## 3. Provider setup

| Variable | Default | Meaning |
|---|---|---|
| `LLM_PROVIDER` | empty | empty: deterministic interpreter (offline). `gemini`: `backend/agent/gemini_provider.py` |
| `GEMINI_API_KEY` | none | required with `LLM_PROVIDER=gemini`; the server refuses to start without it |
| `GEMINI_MODEL` | provider default | optional model override |
| `PROVIDER_TIMEOUT_SECONDS` | `20` | upper bound on planning one chat request |

Keys come from the environment only. Automated tests stub the provider.

## 4. Errors of `POST /api/chat`

Standard envelope `{"error": {code, message, retryable, project_id, request_id, details}}`.

| HTTP | `code` | `retryable` | When |
|---|---|---|---|
| 409 | `project_busy` | true | another request for the same project is active |
| 409 | `pending_action_exists` | false | a command is waiting for approval |
| 422 | `unsupported_request` | false | outside the supported scope |
| 429 | `provider_rate_limited` | true | the provider throttled us (`rate_limited` is our own limiter) |
| 502 | `provider_invalid_response` | true | the model's output is not usable |
| 503 | `provider_unavailable` | see below | the provider failed; not retryable for its 4xx (e.g. bad key) |
| 504 | `provider_timeout` | true | no plan within `PROVIDER_TIMEOUT_SECONDS` |
| 502 | `agent_error`, `agent_empty_plan` | varies | any other planning failure |

For every row except the two 409s: no spec and no task is created, and the project is released,
so the next request can succeed. Provider error text is never sent to the browser. A result
that arrives after the timeout is discarded.

How the API recognises a failure (checked in this order):

1. `exc.code == "unsupported_request"` with `exc.user_message`
2. `exc.code` equal to one of the four `provider_*` codes
3. `InvalidModelResponse` (by class name) -> `provider_invalid_response`
4. an integer `exc.status_code` (e.g. `GeminiProviderError`): 429 -> rate limited,
   408/504 -> timeout, anything else -> unavailable
5. a timeout exception (class name ends in `Timeout` or `TimeoutError`) -> `provider_timeout`
6. an `httpx` transport error -> `provider_unavailable`

## 5. Spec handoff (plan-to-task contract)

One validated spec is stored per generation request, and each file task points to it. Task
prompts stay readable: `Write index.html (landing site "Mavi Café")`.

Optional `AgentPort` methods:

```python
plan_spec(user_request: str) -> tuple[dict, list[str]]    # (validated spec, readable steps)
next_action(task, last_result, spec: dict | None = None)  # spec is passed only when stored
```

Optional `StoragePort` methods:

```python
create_generation(project_id: int, spec: dict, prompts: list[str]) -> list[Task]
    # one transaction: the spec, its pending tasks and the links, or nothing
get_task_spec(task_id: int) -> dict | None                # None for tasks without a stored spec
```

The API uses the handoff only when the agent and storage both provide their methods; otherwise
it calls `plan()` and `create_task()` as before. This replaces the 500-character limit that
made large specs fail.

**Legacy tasks.** Records with `[delta:...]` or `[spec:...]` payloads, or with no payload, have
no stored spec and are still read from the prompt. `plan()` keeps producing that format.

## 6. Café fixture

The shared example is `CAFE_REQUEST` / `CAFE_SPEC` in `backend/agent/test_llm_interpreter.py`
(Bejan): title `Mavi Café`, one `index` page with the sections `Welcome to Mavi Café` and
`Opening hours` (`Weekdays, 9:00 to 18:00.`).

## 7. Owners and integration checks

| Person | Delivers |
|---|---|
| Oğuz | this contract, timeout and error mapping, plan-to-task wiring, integration |
| Bejan | provider interpreter in `backend/agent/`; reviews `plan_spec` in the orchestrator |
| Rana | café fixture through the generator |
| Sam | waiting state, task labels, messages for the codes in section 4 |
| Koray | storage side of section 5, restart and interrupted-write coverage |

Before `integration/sprint-5` goes to `main`:

- [ ] all backend and frontend tests pass
- [ ] long spec succeeds through `POST /api/chat`
- [ ] a second request to a busy project gets 409; after a provider failure the next one succeeds
- [ ] pending work reads the same spec after reopening SQLite
- [ ] a Sprint 4 `[delta:...]` task still runs
- [ ] one live provider call through the application
