#!/usr/bin/env python3
"""Emit a read-only JSON inventory of Git worktrees."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

PER_COMMAND_TIMEOUT_SECONDS = 2.0
OVERALL_STATUS_BUDGET_SECONDS = 20.0
MAX_STATUS_INSPECTIONS = 30
GIT_ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
GIT_ENV.update(GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")


def parse_worktrees(data: bytes) -> list[dict[str, Any]]:
    """Parse `git worktree list --porcelain -z` output."""
    records: list[dict[str, Any]] = []
    current: dict[str, Any] = {}

    for token in data.split(b"\0"):
        if not token:
            if current:
                records.append(current)
                current = {}
            continue
        key, separator, value = token.partition(b" ")
        name = key.decode("utf-8", errors="replace")
        text = os.fsdecode(value) if separator else ""
        if name == "worktree":
            current["path"] = text
        elif name == "HEAD":
            current["head"] = text
        elif name == "branch":
            current["branch"] = text.removeprefix("refs/heads/")
        elif name in {"detached", "bare", "locked", "prunable"}:
            current[name] = True
            if text:
                current[f"{name}_reason"] = text

    if current:
        records.append(current)

    # Git lists the main worktree (or bare repository) before linked checkouts.
    for index, record in enumerate(records):
        record["kind"] = "bare" if record.get("bare") else ("main" if index == 0 else "linked")
        record["branch"] = record.get("branch", "detached" if record.get("detached") else None)
        record["locked"] = record.get("locked", False)
        record["prunable"] = record.get("prunable", False)
        record["status"] = {"state": "not_applicable" if record["kind"] == "bare" else "unknown"}
    return records


def inspect_status(path: str, timeout: float) -> dict[str, Any]:
    """Return tracked and untracked status counts, without scanning ignored files."""
    try:
        result = subprocess.run(
            ["git", "--no-optional-locks", "-C", path, "-c", "core.fsmonitor=false", "status", "--porcelain=v1", "-z", "--untracked-files=normal", "--ignore-submodules=all"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=GIT_ENV,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"state": "unknown"}

    if result.returncode != 0:
        return {"state": "unknown"}

    entries = result.stdout.split(b"\0")
    tracked = 0
    untracked = 0
    index = 0
    while index < len(entries):
        entry = entries[index]
        if not entry:
            index += 1
            continue
        code = entry[:2]
        if code == b"??":
            untracked += 1
        else:
            tracked += 1
        # Porcelain -z emits a second NUL-delimited path for rename/copy entries.
        if code[:1] in (b"R", b"C") or code[1:2] in (b"R", b"C"):
            index += 1
        index += 1
    return {"state": "known", "tracked": tracked, "untracked": untracked}


def main() -> int:
    parser = argparse.ArgumentParser(description="Print a read-only JSON inventory of Git worktrees.")
    parser.add_argument("--repo", required=True, help="path to the Git repository")
    args = parser.parse_args()

    try:
        result = subprocess.run(
            ["git", "--no-optional-locks", "-C", str(Path(args.repo)), "worktree", "list", "--porcelain", "-z"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=GIT_ENV,
            check=False,
            timeout=PER_COMMAND_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        print(json.dumps({"error": f"unable to list worktrees: {error}"}), file=sys.stderr)
        return 2

    if result.returncode != 0:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        print(json.dumps({"error": "unable to list worktrees", "detail": message}), file=sys.stderr)
        return 2

    worktrees = parse_worktrees(result.stdout)
    started = time.monotonic()
    inspected = 0
    for worktree in worktrees:
        if worktree["kind"] != "linked" or worktree["prunable"]:
            continue
        remaining = OVERALL_STATUS_BUDGET_SECONDS - (time.monotonic() - started)
        if inspected >= MAX_STATUS_INSPECTIONS or remaining <= 0:
            worktree["status"] = {"state": "unknown"}
            continue
        inspected += 1
        worktree["status"] = inspect_status(worktree["path"], min(PER_COMMAND_TIMEOUT_SECONDS, remaining))

    print(json.dumps({"repo": str(Path(args.repo)), "worktrees": worktrees}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
