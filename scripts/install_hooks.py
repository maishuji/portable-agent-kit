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
HOOKS = {
    "lint": {
        "id": "project-lint",
        "definition": ROOT / "hooks" / "definitions" / "lint.json",
        "script": "lint_dispatcher.py",
        "label": "lint",
    },
    "unit-tests": {
        "id": "project-unit-tests",
        "definition": ROOT / "hooks" / "definitions" / "unit-tests.json",
        "script": "unit_test_dispatcher.py",
        "label": "unit tests",
    },
}
SHARED_SCRIPT = ROOT / "hooks" / "scripts" / "project_dispatcher.py"


class HookError(Exception):
    """Unsupported or conflicting hook installation."""


def signature(path: Path) -> str:
    """Hash an installed regular file without following a symlink."""
    if path.is_symlink() or not path.is_file():
        raise HookError(f"Not a regular hook file: {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def definition(name: str) -> dict:
    """Validate one internal hook definition before translating its event."""
    config = HOOKS[name]
    try:
        data = json.loads(config["definition"].read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HookError(f"Invalid hook definition for {name}: {exc}") from exc
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("hooks"), list) or len(data["hooks"]) != 1:
        raise HookError(f"Unsupported hook definition version or count for {name}")
    hook = data["hooks"][0]
    expected = {
        "id": config["id"],
        "scope": "project",
        "event": "agent_stop",
        "action": {"type": "command", "script": f"../scripts/{config['script']}"},
    }
    if any(hook.get(key) != value for key, value in expected.items()):
        raise HookError(f"Unsupported {name} hook definition")
    return hook


def _selected(names: list[str] | None) -> list[str]:
    names = names or ["lint"]
    if "all" in names:
        names = list(HOOKS)
    result: list[str] = []
    for name in names:
        if name not in HOOKS:
            raise HookError(f"Unknown hook {name!r}; choose lint, unit-tests, or all")
        if name not in result:
            result.append(name)
    return result


def _read_manifest(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HookError(f"Invalid managed hook manifest: {exc}") from exc
    if isinstance(data, dict) and isinstance(data.get("hooks"), dict):
        return data["hooks"]
    # Read the first-version single-hook manifest so an old installation can be
    # removed explicitly; source changes still require a fresh installation.
    if isinstance(data, dict) and isinstance(data.get("id"), str):
        return {data["id"]: data}
    raise HookError("Invalid managed hook manifest")


def _command(script: Path, project: Path, label: str) -> str:
    command = " ".join(shlex.quote(arg) for arg in (
        sys.executable, str(script), "--project-root", str(project), "--allow-project-commands"
    ))
    message = f"Portable {label} hook failed; inspect output above.\\n"
    return f"{command} || printf {shlex.quote(message)}"


def _validate_record(record: dict, config: dict, managed: Path) -> None:
    entry = record.get("entry")
    files = record.get("files")
    if files is None and isinstance(record.get("sha256"), str):
        # Normalize the single-hook manifest written by the previous installer.
        files = {config["script"]: record["sha256"]}
        record["files"] = files
    if not isinstance(entry, dict) or not isinstance(files, dict):
        raise HookError("Managed hook manifest is missing ownership data")
    for filename, digest in files.items():
        if not isinstance(filename, str) or Path(filename).is_absolute() or ".." in Path(filename).parts:
            raise HookError("Managed hook manifest contains an unsafe path")
        path = managed / filename
        if not isinstance(digest, str) or signature(path) != digest:
            raise HookError(f"Managed {config['id']} files were modified; refusing to overwrite or remove them")


def install(
    project: Path,
    *,
    provider: str,
    hooks: list[str] | None = None,
    trust: bool = False,
    dry_run: bool = False,
    uninstall: bool = False,
) -> list[str]:
    """Install or remove selected Claude Code project Stop entries."""
    names = _selected(hooks)
    definitions = {name: definition(name) for name in names}
    if provider != "claude":
        events = ", ".join(hook["event"] for hook in definitions.values())
        raise HookError(f"{provider!r} does not support the translated events here: {events}")
    project = project.expanduser().resolve()
    if not project.is_dir():
        raise HookError(f"Project root does not exist: {project}")
    claude = project / ".claude"
    settings = claude / "settings.json"
    hooks_dir = claude / "hooks"
    managed = hooks_dir / "portable-agent-kit"
    manifest = managed / "manifest.json"
    if any(path.is_symlink() for path in (claude, hooks_dir, settings, managed, manifest)):
        raise HookError("Refusing symlinked hook paths")
    if settings.exists():
        try:
            data = json.loads(settings.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise HookError(f"Invalid Claude settings: {exc}") from exc
        if not isinstance(data, dict) or not isinstance(data.get("hooks", {}), dict):
            raise HookError("Invalid Claude settings/hooks object")
    else:
        data = {}
    native_hooks = data.setdefault("hooks", {})
    stops = native_hooks.setdefault("Stop", [])
    if not isinstance(stops, list):
        raise HookError("Invalid Claude Stop hooks")
    records = _read_manifest(manifest)
    for name in names:
        config = HOOKS[name]
        record = records.get(config["id"])
        if record is not None:
            _validate_record(record, HOOKS[name], managed)
            if not uninstall and record["files"].get(config["script"]) != signature(ROOT / "hooks" / "scripts" / config["script"]):
                raise HookError(f"Installed {config['id']} version differs; uninstall then reinstall after review")
            if record["entry"] not in stops or stops.count(record["entry"]) != 1:
                raise HookError(f"Managed {config['id']} entry was modified; refusing to overwrite or remove it")
        elif managed.exists() and not uninstall:
            target = managed / config["script"]
            if target.exists():
                raise HookError(f"Unmanaged dispatcher exists; refusing to overwrite: {target}")
    if uninstall:
        results: list[str] = []
        changed = False
        for name in names:
            config = HOOKS[name]
            record = records.get(config["id"])
            if record is None:
                results.append(f"Hook not installed: {config['id']}")
                continue
            if dry_run:
                results.append(f"Would remove {config['id']} from {settings}")
                continue
            stops.remove(record["entry"])
            for filename in record["files"]:
                (managed / filename).unlink()
            records.pop(config["id"])
            changed = True
            results.append(f"Removed {config['id']} from {settings}")
        if dry_run or not changed:
            return results
        if records:
            manifest.write_text(json.dumps({"version": 1, "hooks": records}, indent=2) + "\n", encoding="utf-8")
        else:
            manifest.unlink(missing_ok=True)
            managed.rmdir()
        settings.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        return results
    if not trust and not dry_run:
        raise HookError("Hooks run project-controlled code: pass --trust-project-commands after reviewing the project")
    results = []
    additions: list[tuple[str, dict, dict[str, str]]] = []
    for name in names:
        config = HOOKS[name]
        record = records.get(config["id"])
        if record is not None:
            results.append(f"Already installed: {config['id']} in {settings}")
            continue
        script = managed / config["script"]
        entry = {"hooks": [{"type": "command", "command": _command(script, project, config["label"])}]}
        if entry in stops:
            raise HookError(f"Matching unowned hook exists; refusing duplicate: {config['id']}")
        files = {config["script"]: signature(ROOT / "hooks" / "scripts" / config["script"]), "project_dispatcher.py": signature(SHARED_SCRIPT)}
        additions.append((name, entry, files))
        if dry_run:
            results.append(f"Would install {config['id']} at {settings} (Stop)")
    if dry_run:
        return results
    if not managed.exists():
        managed.mkdir(parents=True, exist_ok=False)
    for name, entry, files in additions:
        config = HOOKS[name]
        shutil.copyfile(ROOT / "hooks" / "scripts" / config["script"], managed / config["script"])
        shared = managed / "project_dispatcher.py"
        if not shared.exists():
            shutil.copyfile(SHARED_SCRIPT, shared)
        records[config["id"]] = {"entry": entry, "files": files}
        stops.append(entry)
        results.append(f"Installed {config['id']} in {settings}")
    manifest.write_text(json.dumps({"version": 1, "hooks": records}, indent=2) + "\n", encoding="utf-8")
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return results


def main(argv: list[str] | None = None) -> int:
    """Expose project-scoped hook installation separately from skill installation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", required=True, help="native hook adapter (currently claude)")
    parser.add_argument("--project-root", required=True, type=Path)
    parser.add_argument("--hooks", nargs="+", choices=["lint", "unit-tests", "all"], required=True)
    parser.add_argument("--trust-project-commands", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--uninstall", action="store_true")
    args = parser.parse_args(argv)
    try:
        for line in install(args.project_root, provider=args.provider, hooks=args.hooks, trust=args.trust_project_commands, dry_run=args.dry_run, uninstall=args.uninstall):
            print(line)
    except (HookError, OSError, ValueError, KeyError) as exc:
        print(f"Hook installation failed: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
