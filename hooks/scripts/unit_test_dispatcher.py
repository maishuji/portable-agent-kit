#!/usr/bin/env python3
"""Run the target project's configured unit-test command."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import project_dispatcher
from project_dispatcher import run


if __name__ == "__main__":
    raise SystemExit(run("unit_tests"))
