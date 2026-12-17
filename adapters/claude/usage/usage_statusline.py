#!/usr/bin/env python3
"""Claude Code status line that warns when subscription usage gets high.

Claude Code pipes a JSON session object to the status line command on stdin.
For Pro/Max subscribers it includes ``rate_limits.five_hour`` and
``rate_limits.seven_day`` (``used_percentage`` and ``resets_at``). This script
prints the model, both windows, and a warning once the shortest window (five
hours) reaches the threshold (80% by default, override with
``USAGE_WARN_PERCENT``). Missing fields are skipped, never guessed.

It also saves the five-hour values to a cache file for ``usage_prompt_hook.py``.
"""

from __future__ import annotations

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

YELLOW_BOLD = "\033[1;33m"
RED_BOLD = "\033[1;31m"
RESET = "\033[0m"


def five_hour(data: dict) -> tuple[float | None, float | None]:
    window = as_dict(as_dict(data.get("rate_limits")).get("five_hour"))
    return num(window.get("used_percentage")), num(window.get("resets_at"))


def render(data: dict, now: float | None = None, threshold: float | None = None) -> str:
    now = time.time() if now is None else now
    threshold = default_threshold() if threshold is None else threshold
    parts: list[str] = []

    model = as_dict(data.get("model")).get("display_name")
    if isinstance(model, str) and model:
        parts.append(model)

    five_pct, five_reset = five_hour(data)
    week = as_dict(as_dict(data.get("rate_limits")).get("seven_day"))
    week_pct = num(week.get("used_percentage"))

    if five_pct is not None:
        reset = format_reset(five_reset, now)
        parts.append(f"5h {five_pct:.0f}%" + (f" ({reset})" if reset else ""))
    if week_pct is not None:
        parts.append(f"7d {week_pct:.0f}%")

    line = " | ".join(parts)
    if five_pct is not None and five_pct >= threshold:
        colour = RED_BOLD if five_pct >= CRITICAL_THRESHOLD else YELLOW_BOLD
        line += f" {colour}⚠ 5h usage {five_pct:.0f}% (>= {threshold:.0f}%), adapt tasks{RESET}"
    return line


def save_cache(data: dict, now: float, directory: Path | None = None) -> None:
    """Record the five-hour window for the prompt hook; skip when absent or unchanged."""
    pct, resets_at = five_hour(data)
    if pct is None or resets_at is None:
        return
    path = (directory or cache_dir()) / CACHE_FILENAME
    record = {"five_hour_pct": pct, "five_hour_resets_at": resets_at}
    current = read_json(path)
    if {k: current.get(k) for k in record} == record:
        return
    write_json_atomic(path, {**record, "updated_at": now})


def main() -> int:
    try:
        data = as_dict(json.load(sys.stdin))
        print(render(data))
    except Exception:  # a status line must never crash or block the UI
        print("")
        return 0
    try:
        save_cache(data, time.time())
    except Exception:  # caching is best effort; the status line already printed
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
