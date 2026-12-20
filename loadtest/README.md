# Load tests

[Locust](https://locust.io) scenarios for the REST API in `backend/`.

| User | Share | What it does |
|---|---|---|
| `ReaderUser` | 4/5 | Polls like the open frontend: `/api/tasks`, `/api/logs`, `/api/files`, `/api/preview`, `/api/projects`, `/api/health` |
| `BuilderUser` | 1/5 | Creates projects and sends `POST /api/chat` with an `Idempotency-Key`; rejects a pending command on `409` |

## Run

From the repository root:

```bash
pip install -r backend/requirements.txt -r loadtest/requirements.txt
python loadtest/run.py --profile load
```

`run.py` starts uvicorn on a free port with a throwaway `DATABASE_PATH` and `WORKSPACE_ROOT`,
runs Locust headless, writes `loadtest/results/<profile>.html` and `<profile>_*.csv`,
and exits 1 if a threshold is missed.

| Profile | Users | Duration | Rate limit | Pass if |
|---|---|---|---|---|
| `smoke` | 5 | 20s | off | 0% failures, p95 ≤ 500 ms |
| `load` | 50 | 2m | off | ≤ 1% failures, p95 ≤ 1000 ms |
| `stress` | 200 | 3m | off | ≤ 5% failures, p95 ≤ 3000 ms |
| `ratelimit` | 20 | 30s | 30/min (default) | at least one `rate_limited` (429) |

`--workers N` runs uvicorn with N processes. Note that the rate limiter and idempotency
store live in process memory, so with several workers each one counts separately.

To watch it live in the Locust web UI against a server you started yourself:

```bash
API_RATE_LIMIT_PER_MINUTE=0 uvicorn backend.main:app --port 8000
locust -f loadtest/locustfile.py --host http://127.0.0.1:8000
```
