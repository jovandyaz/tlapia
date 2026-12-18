"""Minimal .env loading for local runs. Real environments set variables directly."""

import os
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


def load_env_file(path: Path = ENV_FILE) -> None:
    """Set variables from a KEY=VALUE file without overriding ones already set."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        if value:
            os.environ.setdefault(key, value)
