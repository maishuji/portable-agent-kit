#!/usr/bin/env python3
"""Select and run a project's existing lint task without installing or formatting."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path


class LintConfigError(Exception):
    """Malformed explicit lint configuration."""


def has_make_target(path: Path) -> bool:
    """Find a literal top-level lint target, not just a Makefile."""
    return bool(re.search(r"^lint\s*(?::|::)(?![=])", path.read_text(encoding="utf-8"), re.MULTILINE))


def has_just_target(path: Path) -> bool:
    """Find a literal lint recipe in a justfile."""
    return bool(re.search(r"^lint(?:\s+[^:#]+)?\s*:(?![=])", path.read_text(encoding="utf-8"), re.MULTILINE))


def has_task_target(path: Path) -> bool:
    """Find a lint key under a Taskfile's top-level tasks mapping."""
    text = path.read_text(encoding="utf-8")
    return bool(re.search(r"^tasks:\s*(?:#.*)?\n(?:(?:[ \t]+(?!lint:)[^\n]*|\s*)\n)*[ \t]+lint:\s*(?:#.*)?$", text, re.MULTILINE))


def select_command(root: Path) -> tuple[list[str], int, str] | None:
    """Return argv, timeout and evidence; never infer a linter from a language alone."""
    override = root / ".ai-hooks.json"
    if override.exists():
        try:
            data = json.loads(override.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise LintConfigError(f"Invalid {override}: {exc}") from exc
        if not isinstance(data, dict):
            raise LintConfigError(f"Invalid {override}: expected an object")
        if "lint" in data:
            lint = data["lint"]
            if not isinstance(lint, dict) or not isinstance(lint.get("command"), list):
                raise LintConfigError("lint.command must be an argv array")
            command = lint["command"]
            if not command or any(not isinstance(arg, str) or not arg or "\x00" in arg for arg in command):
                raise LintConfigError("lint.command must contain nonempty string arguments")
            timeout = lint.get("timeout", 120)
            if type(timeout) is not int or not 1 <= timeout <= 120:
                raise LintConfigError("lint.timeout must be an integer from 1 to 120")
            return command, timeout, str(override)

    for filename, command, detector in (
        ("justfile", ["just", "lint"], has_just_target),
        ("Taskfile.yml", ["task", "lint"], has_task_target),
        ("Taskfile.yaml", ["task", "lint"], has_task_target),
        ("Makefile", ["make", "lint"], has_make_target),
    ):
        path = root / filename
        if path.is_file() and detector(path):
            return command, 120, str(path)

    package = root / "package.json"
    if package.is_file():
        try:
            metadata = json.loads(package.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise LintConfigError(f"Invalid {package}: {exc}") from exc
        if not isinstance(metadata, dict):
            raise LintConfigError(f"Invalid {package}: expected an object")
        scripts = metadata.get("scripts", {})
        if isinstance(scripts, dict) and isinstance(scripts.get("lint"), str) and scripts["lint"].strip():
            manager = metadata.get("packageManager", "")
            if manager and (not isinstance(manager, str) or not re.match(r"^(npm|pnpm|yarn|bun)@", manager)):
                raise LintConfigError("Unsupported packageManager; choose a project override")
            name = manager.split("@", 1)[0] if manager else next(
                (tool for lock, tool in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lockb", "bun"), ("bun.lock", "bun")) if (root / lock).exists()), "npm"
            )
            return [name, "run", "lint"], 120, str(package)

    configured = (root / "ruff.toml").is_file() or (root / ".ruff.toml").is_file()
    pyproject = root / "pyproject.toml"
    if pyproject.is_file() and not configured:
        # Ruff intent must be explicit; do not treat a bare pyproject as lint policy.
        configured = bool(re.search(r"^\[tool\.ruff(?:\.[^]]+)?\]", pyproject.read_text(encoding="utf-8"), re.MULTILINE))
    if configured:
        if (root / "uv.lock").is_file() and shutil.which("uv"):
            return ["uv", "run", "--no-sync", "ruff", "check", "."], 120, "Ruff configuration + uv.lock"
        if shutil.which("ruff"):
            return ["ruff", "check", "."], 120, "Ruff configuration"
        return ["ruff", "check", "."], 120, "Ruff configuration (ruff unavailable)"
    return None


def main(argv: list[str] | None = None) -> int:
    """Exit with the lint process status or an actionable dispatcher error."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--allow-project-commands", action="store_true", help="explicitly trust project lint tasks")
    args = parser.parse_args(argv)
    root = args.project_root.expanduser().resolve()
    if not root.is_dir():
        print(f"Invalid project root: {root}", file=sys.stderr)
        return 2
    try:
        selected = select_command(root)
        if selected is None:
            print(f"Lint skipped: no configured lint task in {root}")
            return 0
        command, timeout, evidence = selected
        print(f"Lint selected: {evidence}; argv={command!r}; cwd={root}; timeout={timeout}s", flush=True)
        if args.dry_run:
            return 0
        if not args.allow_project_commands:
            print("Lint not run: review the command and pass --allow-project-commands to trust project code", file=sys.stderr)
            return 2
        result = subprocess.run(command, cwd=root, timeout=timeout, check=False, shell=False)
        return result.returncode
    except LintConfigError as exc:
        print(f"Lint configuration error: {exc}", file=sys.stderr)
    except FileNotFoundError as exc:
        print(f"Lint tool not found: {exc}", file=sys.stderr)
    except subprocess.TimeoutExpired as exc:
        print(f"Lint timed out after {exc.timeout}s: {exc.cmd}", file=sys.stderr)
    except OSError as exc:
        print(f"Lint failed to start: {exc}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
