"""Shared helpers for the Claude Code usage status line and prompt hook.

The status line is the only place where Claude Code exposes subscription usage.
It saves the latest values to a small cache file that the ``UserPromptSubmit``
hook reads, so the agent itself can learn that usage is high.
"""

from __future__ import annotations

import json
import math
import os
import tempfile
from pathlib import Path

DEFAULT_THRESHOLD = 80.0
CRITICAL_THRESHOLD = 95.0
CACHE_FILENAME = "claude-usage.json"


def num(value: object) -> float | None:
    """Return a finite number, or None for bools, junk, NaN and infinity."""
    if isinstance(value, bool):
        return None
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def as_dict(value: object) -> dict:
    return value if isinstance(value, dict) else {}


def threshold() -> float:
    value = num(os.environ.get("USAGE_WARN_PERCENT"))
    return value if value is not None and 0 < value <= 100 else DEFAULT_THRESHOLD


def cache_dir() -> Path:
    # PAK_USAGE_CACHE_DIR is a test/debug override; normal use needs no setup.
    override = os.environ.get("PAK_USAGE_CACHE_DIR")
    if override:
        return Path(override)
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "portable-agent-kit"


def write_json_atomic(path: Path, data: dict) -> None:
    """Write via a temporary file and rename, so readers never see partial data."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_json(path: Path) -> dict:
    try:
        return as_dict(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return {}


def format_reset(resets_at: float | None, now: float) -> str:
    if resets_at is None:
        return ""
    minutes = max(0, int((resets_at - now) // 60))
    hours, minutes = divmod(minutes, 60)
    return f"resets in {hours}h{minutes:02d}" if hours else f"resets in {minutes}m"
