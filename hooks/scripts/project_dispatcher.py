#!/usr/bin/env python3
"""Shared project-command discovery and execution for portable hooks."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path


class ProjectCommandError(Exception):
    """Malformed configuration or failure to start a project command."""


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ProjectCommandError(f"Invalid {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ProjectCommandError(f"Invalid {path}: expected an object")
    return data


def _override(root: Path, kind: str) -> tuple[list[str], int, str] | None:
    path = root / ".ai-hooks.json"
    if not path.exists():
        return None
    data = _read_json(path)
    if kind not in data:
        return None
    config = data[kind]
    if not isinstance(config, dict) or not isinstance(config.get("command"), list):
        raise ProjectCommandError(f"{kind}.command must be an argv array")
    command = config["command"]
    if not command or any(not isinstance(arg, str) or not arg or "\x00" in arg for arg in command):
        raise ProjectCommandError(f"{kind}.command must contain nonempty string arguments")
    timeout = config.get("timeout", 120)
    if type(timeout) is not int or not 1 <= timeout <= 120:
        raise ProjectCommandError(f"{kind}.timeout must be an integer from 1 to 120")
    return command, timeout, str(path)


def _has_make_target(path: Path, target: str) -> bool:
    return bool(re.search(rf"^{re.escape(target)}\s*(?::|::)(?![=])", path.read_text(encoding="utf-8"), re.MULTILINE))


def _has_just_target(path: Path, target: str) -> bool:
    return bool(re.search(rf"^{re.escape(target)}(?:\s+[^:#]+)?\s*:(?![=])", path.read_text(encoding="utf-8"), re.MULTILINE))


def _has_task_target(path: Path, target: str) -> bool:
    text = path.read_text(encoding="utf-8")
    return bool(re.search(rf"^tasks:\s*(?:#.*)?\n(?:(?:[ \t]+(?!{re.escape(target)}:)[^\n]*|\s*)\n)*[ \t]+{re.escape(target)}:\s*(?:#.*)?$", text, re.MULTILINE))


def _package_manager(root: Path, metadata: dict) -> str:
    manager = metadata.get("packageManager", "")
    if manager and (not isinstance(manager, str) or not re.match(r"^(npm|pnpm|yarn|bun)@", manager)):
        raise ProjectCommandError("Unsupported packageManager; choose a project override")
    if manager:
        return manager.split("@", 1)[0]
    return next(
        (tool for lock, tool in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lockb", "bun"), ("bun.lock", "bun")) if (root / lock).exists()),
        "npm",
    )


def _configured_python_tests(root: Path) -> bool:
    for name in ("pytest.ini", ".pytest.ini", "tox.ini"):
        path = root / name
        if path.is_file() and re.search(r"^\[pytest(?:\]|\s)", path.read_text(encoding="utf-8"), re.MULTILINE):
            return True
    setup = root / "setup.cfg"
    if setup.is_file() and re.search(r"^\[tool:pytest\]", setup.read_text(encoding="utf-8"), re.MULTILINE):
        return True
    pyproject = root / "pyproject.toml"
    return pyproject.is_file() and bool(re.search(r"^\[tool\.pytest(?:\.[^]]+)?\]", pyproject.read_text(encoding="utf-8"), re.MULTILINE))


def select_command(root: Path, kind: str) -> tuple[list[str], int, str] | None:
    """Select one configured command for ``lint`` or ``unit_tests``."""
    if kind not in {"lint", "unit_tests"}:
        raise ProjectCommandError(f"Unsupported project command kind: {kind}")
    selected = _override(root, kind)
    if selected is not None:
        return selected

    target = "lint" if kind == "lint" else "test"
    for filename, command, detector in (
        ("justfile", ["just", target], _has_just_target),
        ("Taskfile.yml", ["task", target], _has_task_target),
        ("Taskfile.yaml", ["task", target], _has_task_target),
        ("Makefile", ["make", target], _has_make_target),
    ):
        path = root / filename
        if path.is_file() and detector(path, target):
            return command, 120, str(path)

    package = root / "package.json"
    if package.is_file():
        metadata = _read_json(package)
        scripts = metadata.get("scripts", {})
        script = "lint" if kind == "lint" else "test"
        if isinstance(scripts, dict) and isinstance(scripts.get(script), str) and scripts[script].strip():
            return [_package_manager(root, metadata), "run", script], 120, str(package)

    if kind == "lint":
        configured = (root / "ruff.toml").is_file() or (root / ".ruff.toml").is_file()
        pyproject = root / "pyproject.toml"
        if pyproject.is_file() and not configured:
            configured = bool(re.search(r"^\[tool\.ruff(?:\.[^]]+)?\]", pyproject.read_text(encoding="utf-8"), re.MULTILINE))
        if configured:
            if (root / "uv.lock").is_file() and shutil.which("uv"):
                return ["uv", "run", "--no-sync", "ruff", "check", "."], 120, "Ruff configuration + uv.lock"
            return ["ruff", "check", "."], 120, "Ruff configuration"
    elif _configured_python_tests(root):
        if (root / "uv.lock").is_file() and shutil.which("uv"):
            return ["uv", "run", "--no-sync", "pytest"], 120, "pytest configuration + uv.lock"
        return ["pytest"], 120, "pytest configuration"

    if kind == "unit_tests" and (root / "Cargo.toml").is_file():
        return ["cargo", "test"], 120, str(root / "Cargo.toml")
    if kind == "unit_tests" and (root / "go.mod").is_file():
        return ["go", "test", "./..."], 120, str(root / "go.mod")
    return None


def fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 2


def run(kind: str, argv: list[str] | None = None) -> int:
    """Run a selected project command with explicit trust and bounded execution."""
    import argparse

    parser = argparse.ArgumentParser(description=f"Run the project's configured {kind} command.")
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--allow-project-commands", action="store_true")
    args = parser.parse_args(argv)
    root = args.project_root.expanduser().resolve()
    if not root.is_dir():
        return fail(f"Invalid project root: {root}")
    try:
        selected = select_command(root, kind)
        label = "unit tests" if kind == "unit_tests" else kind
        if selected is None:
            print(f"{label.capitalize()} skipped: no configured {label} task in {root}")
            return 0
        command, timeout, evidence = selected
        print(f"{label.capitalize()} selected: {evidence}; argv={command!r}; cwd={root}; timeout={timeout}s", flush=True)
        if args.dry_run:
            return 0
        if not args.allow_project_commands:
            return fail(f"{label.capitalize()} not run: review the command and pass --allow-project-commands to trust project code")
        return subprocess.run(command, cwd=root, timeout=timeout, check=False, shell=False).returncode
    except ProjectCommandError as exc:
        return fail(f"{kind.replace('_', ' ').capitalize()} configuration error: {exc}")
    except FileNotFoundError as exc:
        return fail(f"{kind.replace('_', ' ').capitalize()} tool not found: {exc}")
    except subprocess.TimeoutExpired as exc:
        return fail(f"{kind.replace('_', ' ').capitalize()} timed out after {exc.timeout}s: {exc.cmd}")
    except OSError as exc:
        return fail(f"{kind.replace('_', ' ').capitalize()} failed to start: {exc}")


def main(kind: str, argv: list[str] | None = None) -> int:
    return run(kind, argv)
