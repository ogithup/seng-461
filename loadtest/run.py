"""Start the API on a throwaway database and run one headless Locust scenario against it.

    python loadtest/run.py                      # "load": 50 users for 2 minutes
    python loadtest/run.py --profile stress     # 200 users, find where latency breaks
    python loadtest/run.py --profile ratelimit  # default limiter on, expect 429s

Reports land in loadtest/results/<profile>_* (HTML, CSV). The run fails (exit 1) when
the failure ratio or the p95 latency is above the profile's threshold.
"""
import argparse
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "loadtest" / "results"

# users, spawn rate/s, duration, rate limit per minute (0 = off), max fail %, max p95 ms
PROFILES = {
    "smoke": dict(users=5, spawn=5, time="20s", rate_limit=0, max_fail=0.0, max_p95=500),
    "load": dict(users=50, spawn=5, time="2m", rate_limit=0, max_fail=1.0, max_p95=1000),
    "stress": dict(users=200, spawn=10, time="3m", rate_limit=0, max_fail=5.0, max_p95=3000),
    "ratelimit": dict(users=20, spawn=20, time="30s", rate_limit=30, max_fail=None, max_p95=None),
}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for(url: str, timeout: float = 30) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1):
                return
        except OSError:
            time.sleep(0.3)
    raise RuntimeError("API did not come up at %s" % url)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=sorted(PROFILES), default="load")
    parser.add_argument("--workers", type=int, default=1, help="uvicorn worker processes")
    args = parser.parse_args()
    profile = PROFILES[args.profile]

    tmp = Path(tempfile.mkdtemp(prefix="seng461-load-"))
    port = free_port()
    env = dict(
        os.environ,
        DATABASE_PATH=str(tmp / "load.db"),
        WORKSPACE_ROOT=str(tmp / "workspaces"),
        API_RATE_LIMIT_PER_MINUTE=str(profile["rate_limit"]),
    )
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:app", "--port", str(port),
         "--workers", str(args.workers), "--log-level", "warning"],
        cwd=ROOT, env=env,
    )
    try:
        host = "http://127.0.0.1:%d" % port
        wait_for(host + "/api/health")
        RESULTS.mkdir(parents=True, exist_ok=True)
        prefix = RESULTS / args.profile
        cmd = [
            sys.executable, "-m", "locust", "-f", str(ROOT / "loadtest" / "locustfile.py"),
            "--host", host, "--headless", "--only-summary",
            "-u", str(profile["users"]), "-r", str(profile["spawn"]), "-t", profile["time"],
            "--csv", str(prefix), "--html", str(prefix) + ".html",
        ]
        if profile["max_fail"] is not None:
            cmd += ["--exit-code-on-error", "0"]
        locust = subprocess.run(cmd, cwd=ROOT)
        return check_thresholds(prefix, profile) if locust.returncode in (0, 1) else locust.returncode
    finally:
        server.terminate()
        server.wait(timeout=10)
        shutil.rmtree(tmp, ignore_errors=True)


def check_thresholds(prefix: Path, profile: dict) -> int:
    import csv

    with open(str(prefix) + "_stats.csv", newline="") as f:
        total = next(row for row in csv.DictReader(f) if row["Name"] == "Aggregated")
    requests = int(total["Request Count"])
    fail_pct = 100.0 * int(total["Failure Count"]) / max(requests, 1)
    p95 = float(total["95%"])
    print("\n[%s] requests=%d rps=%.1f fail=%.2f%% p50=%sms p95=%.0fms p99=%sms" % (
        prefix.name, requests, float(total["Requests/s"]), fail_pct,
        total["50%"], p95, total["99%"]))

    if profile["max_fail"] is None:  # ratelimit profile: the limiter must have kicked in
        with open(str(prefix) + "_failures.csv", newline="") as f:
            limited = sum(int(r["Occurrences"]) for r in csv.DictReader(f)
                          if "rate_limited" in r["Error"])
        print("rate_limited responses: %d" % limited)
        return 0 if limited > 0 else 1

    ok = fail_pct <= profile["max_fail"] and p95 <= profile["max_p95"]
    print("thresholds: fail <= %.1f%%, p95 <= %dms -> %s" % (
        profile["max_fail"], profile["max_p95"], "PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
