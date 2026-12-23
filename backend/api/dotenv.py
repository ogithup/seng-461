"""Minimal `.env` loader for the API process (no extra dependency).

Reads KEY=VALUE lines from the repository's `.env`. Variables that are already set in the
environment win, so a value typed in the shell overrides the file. Only `backend/main.py` calls
this; tests and library code never read the file.
"""
import os
from pathlib import Path
from typing import Optional

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


def load_dotenv(path: Optional[Path] = None) -> int:
    """Set variables from `path` (default: `<repo>/.env`); returns how many were set."""
    path = Path(path) if path else ENV_FILE
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return 0
    loaded = 0
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if value[:1] in "\"'" and value[-1:] == value[:1] and len(value) >= 2:
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        if key and value and not os.environ.get(key):
            os.environ[key] = value
            loaded += 1
    return loaded
