#!/usr/bin/env python3
"""Claude Code ``UserPromptSubmit`` hook that tells the agent when usage is high.

Reads the five-hour usage cached by ``usage_statusline.py``. Below the threshold
it prints nothing (no tokens added). At 80% (``USAGE_WARN_PERCENT``) and again
at 95% it adds a short notice to the agent's context, once per session and
limit window, so each parallel session learns it exactly once per level.

Usage only grows inside a window, so a cached value is a valid lower bound
until its reset time; after that it is ignored. Any error exits silently with
status 0: this hook must never block a prompt.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from usage_common import (  # noqa: E402
    CACHE_FILENAME,
    CRITICAL_THRESHOLD,
    as_dict,
    cache_dir,
    format_reset,
    num,
    read_json,
    threshold as default_threshold,
    write_json_atomic,
)

MARKER_MAX_AGE_SECONDS = 8 * 24 * 3600
# Reset times a few minutes apart belong to the same window; tolerate jitter.
SAME_WINDOW_SECONDS = 300


def _marker_path(directory: Path, session_id: str) -> Path:
    digest = hashlib.sha256(session_id.encode("utf-8")).hexdigest()[:32]
    return directory / "usage-warned" / f"{digest}.json"


def _cleanup_markers(directory: Path, now: float) -> None:
    for marker in (directory / "usage-warned").glob("*.json"):
        try:
            if now - marker.stat().st_mtime > MARKER_MAX_AGE_SECONDS:
                marker.unlink()
        except OSError:
            pass


def notice(
    hook_input: dict,
    *,
    now: float,
    directory: Path,
    threshold: float,
) -> str | None:
    """Return the context to inject, or None, and record that it was sent."""
    cached = read_json(directory / CACHE_FILENAME)
    pct = num(cached.get("five_hour_pct"))
    resets_at = num(cached.get("five_hour_resets_at"))
    if pct is None or resets_at is None or resets_at <= now or pct < threshold:
        return None

    level = CRITICAL_THRESHOLD if pct >= CRITICAL_THRESHOLD > threshold else threshold
    session_id = hook_input.get("session_id")
    session_id = session_id if isinstance(session_id, str) and session_id else "unknown"
    marker = _marker_path(directory, session_id)
    seen = read_json(marker)
    seen_reset = num(seen.get("resets_at"))
    same_window = seen_reset is not None and abs(seen_reset - resets_at) < SAME_WINDOW_SECONDS
    if same_window and (num(seen.get("level")) or 0) >= level:
        return None
    write_json_atomic(marker, {"resets_at": resets_at, "level": level})
    _cleanup_markers(directory, now)

    return (
        f"Usage notice from the usage hook: the owner's 5-hour Claude usage is at "
        f"{pct:.0f}% ({format_reset(resets_at, now)}). Tell the owner briefly at the "
        "start of your reply so they can adapt their tasks. Until the reset, prefer "
        "lighter models for sub-agents when they are likely to succeed, keep scope "
        "tight, and ask before starting large or parallel work."
    )


def main() -> int:
    try:
        raw = sys.stdin.read()
        hook_input = as_dict(json.loads(raw)) if raw.strip() else {}
        text = notice(
            hook_input,
            now=time.time(),
            directory=cache_dir(),
            threshold=default_threshold(),
        )
        if text:
            print(
                json.dumps(
                    {
                        "hookSpecificOutput": {
                            "hookEventName": "UserPromptSubmit",
                            "additionalContext": text,
                        }
                    }
                )
            )
    except Exception:  # never block or disturb the user's prompt
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
