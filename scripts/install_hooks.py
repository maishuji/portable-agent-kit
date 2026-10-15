#!/usr/bin/env python3
"""Opt-in installer for supported native project hooks."""

from __future__ import annotations

import argparse
import hashlib
import json
import shlex
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFINITION = ROOT / "hooks" / "definitions" / "lint.json"
SCRIPT = ROOT / "hooks" / "scripts" / "lint_dispatcher.py"


class HookError(Exception):
    """Unsupported or conflicting hook installation."""


def signature(path: Path) -> str:
    """Hash the installed dispatcher without following a symlink."""
    if path.is_symlink() or not path.is_file():
        raise HookError(f"Not a regular hook file: {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def definition() -> dict:
    """Validate the internal hook schema before translating an event."""
    data = json.loads(DEFINITION.read_text(encoding="utf-8"))
    if data.get("version") != 1 or len(data.get("hooks", [])) != 1:
        raise HookError("Unsupported hook definition version or count")
    hook = data["hooks"][0]
    if (hook.get("id"), hook.get("scope"), hook.get("event"), hook.get("action")) != (
        "project-lint", "project", "agent_stop", {"type": "command", "script": "../scripts/lint_dispatcher.py"}
    ):
        raise HookError("Unsupported lint hook definition")
    return hook


def install(project: Path, *, provider: str, trust: bool = False, dry_run: bool = False, uninstall: bool = False) -> list[str]:
    """Install or remove only the recorded Claude Code project Stop entry."""
    hook = definition()
    if provider != "claude":
        raise HookError(f"{provider!r} does not support the translated {hook['event']} event here")
    project = project.expanduser().resolve()
    if not project.is_dir():
        raise HookError(f"Project root does not exist: {project}")
    settings = project / ".claude" / "settings.json"
    managed = project / ".claude" / "hooks" / "portable-agent-kit"
    script = managed / "lint_dispatcher.py"
    manifest = managed / "manifest.json"
    if any(path.is_symlink() for path in (project / ".claude", project / ".claude" / "hooks", settings, managed, script, manifest)):
        raise HookError("Refusing symlinked hook paths")
    if settings.exists():
        data = json.loads(settings.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("hooks", {}), dict):
            raise HookError("Invalid Claude settings/hooks object")
    else:
        data = {}
    hooks = data.setdefault("hooks", {})
    stops = hooks.setdefault("Stop", [])
    if not isinstance(stops, list):
        raise HookError("Invalid Claude Stop hooks")
    if manifest.exists():
        record = json.loads(manifest.read_text(encoding="utf-8"))
        if not isinstance(record, dict) or record.get("id") != hook["id"]:
            raise HookError("Invalid managed hook manifest")
        entry = record.get("entry")
        if stops.count(entry) != 1 or signature(script) != record.get("sha256"):
            raise HookError("Managed hook was modified; refusing to overwrite or remove it")
    else:
        record = None
        if managed.exists():
            raise HookError("Unmanaged hook directory exists; refusing to overwrite")
    if uninstall:
        if record is None:
            return ["Hook not installed"]
        if dry_run:
            return [f"Would remove {hook['id']} from {settings} and {managed}"]
        stops.remove(record["entry"])
        settings.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        manifest.unlink()
        script.unlink()
        managed.rmdir()
        return [f"Removed {hook['id']} from {settings}"]
    if not trust and not dry_run:
        raise HookError("Hooks run project-controlled code: pass --trust-project-commands after reviewing the project")
    if record is not None:
        if signature(SCRIPT) != record["sha256"]:
            raise HookError("Installed version differs; uninstall then reinstall after review")
        return [f"Already installed: {hook['id']} in {settings}"]
    command = " ".join(shlex.quote(arg) for arg in (
        sys.executable, str(script), "--project-root", str(project), "--allow-project-commands"
    )) + " || printf 'Portable lint hook failed; inspect lint output above.\\n'"
    entry = {"hooks": [{"type": "command", "command": command}]}
    if entry in stops:
        raise HookError("Matching unowned hook exists; refusing duplicate")
    if dry_run:
        return [f"Would install {hook['id']} at {settings} (Stop): {command}"]
    managed.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(SCRIPT, script)
    manifest.write_text(json.dumps({"id": hook["id"], "entry": entry, "sha256": signature(script)}, indent=2) + "\n", encoding="utf-8")
    stops.append(entry)
    settings.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return [f"Installed {hook['id']} in {settings}"]


def main(argv: list[str] | None = None) -> int:
    """Expose project-scoped hook installation separately from skill installation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", required=True, help="native hook adapter (currently claude)")
    parser.add_argument("--project-root", required=True, type=Path)
    parser.add_argument("--hooks", choices=["lint"], required=True)
    parser.add_argument("--trust-project-commands", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--uninstall", action="store_true")
    args = parser.parse_args(argv)
    try:
        for line in install(args.project_root, provider=args.provider, trust=args.trust_project_commands, dry_run=args.dry_run, uninstall=args.uninstall):
            print(line)
    except (HookError, OSError, ValueError, KeyError) as exc:
        print(f"Hook installation failed: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
