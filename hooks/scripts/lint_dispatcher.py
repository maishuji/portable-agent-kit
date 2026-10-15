#!/usr/bin/env python3
"""Run the target project's configured lint command."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import project_dispatcher
from project_dispatcher import ProjectCommandError as LintConfigError
from project_dispatcher import select_command as _select_command
from project_dispatcher import run

# Kept as module attributes for callers that patch command execution in tests.
subprocess = project_dispatcher.subprocess
shutil = project_dispatcher.shutil


def select_command(root):
    """Preserve the lint-specific discovery API for callers and tests."""
    return _select_command(root, "lint")


def main(argv: list[str] | None = None) -> int:
    """Run lint using the shared project-command dispatcher."""
    import sys

    return run("lint", argv)


if __name__ == "__main__":
    raise SystemExit(main())
