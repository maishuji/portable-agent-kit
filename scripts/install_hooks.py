#!/usr/bin/env python3
"""Inspect, install, or remove supported native project hooks."""

from __future__ import annotations

import argparse
import hashlib
import json
import shlex
import shutil
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from hook_registry import HookDefinition, HookDefinitionError, ROOT, discover_hooks


class HookError(Exception):
    """Unsupported or conflicting hook installation."""


def signature(path: Path) -> str:
    """Hash an installed regular file without following a symlink."""
    if path.is_symlink() or not path.is_file():
        raise HookError(f"Not a regular hook file: {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def definition(name: str) -> HookDefinition:
    """Return one validated canonical hook definition."""
    hooks = discover_hooks()
    try:
        return hooks[name]
    except KeyError as exc:
        raise HookError(f"Unknown hook {name!r}; choose {', '.join(hooks)}, or all") from exc


def _selected(
    names: list[str] | None, available: dict[str, HookDefinition]
) -> list[HookDefinition]:
    selected_names = names or ["lint"]
    if "all" in selected_names:
        selected_names = list(available)
    result: list[HookDefinition] = []
    for name in selected_names:
        if name not in available:
            choices = ", ".join((*available, "all"))
            raise HookError(f"Unknown hook {name!r}; choose {choices}")
        hook = available[name]
        if hook not in result:
            result.append(hook)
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
    # Preserve support for the released single-hook manifest. Its legacy
    # sha256 field is normalized only after the matching definition is known.
    if isinstance(data, dict) and isinstance(data.get("id"), str):
        return {data["id"]: data}
    raise HookError("Invalid managed hook manifest")


def _command(script: Path, project: Path, label: str) -> str:
    command = " ".join(
        shlex.quote(arg)
        for arg in (
            sys.executable,
            str(script),
            "--project-root",
            str(project),
            "--allow-project-commands",
        )
    )
    message = f"Portable {label} hook failed; inspect output above.\\n"
    return f"{command} || printf {shlex.quote(message)}"


def _source_files(hook: HookDefinition) -> dict[str, Path]:
    files: dict[str, Path] = {}
    for source in hook.installed_files:
        filename = source.name
        previous = files.get(filename)
        if previous is not None and previous != source:
            raise HookError(
                f"Hook {hook.hook_id} has colliding installed filenames: {filename}"
            )
        files[filename] = source
    return files


def _record_event(record: dict) -> str:
    event = record.get("event", "Stop")
    if not isinstance(event, str) or not event:
        raise HookError("Managed hook manifest contains an invalid native event")
    return event


def _validate_record(
    record: dict, hook: HookDefinition, managed: Path, *, compare_source: bool
) -> None:
    entry = record.get("entry")
    files = record.get("files")
    if files is None and isinstance(record.get("sha256"), str):
        # Normalize the first-version single-hook manifest so it can still be
        # inspected and explicitly removed.
        files = {hook.script.name: record["sha256"]}
        record["files"] = files
    if not isinstance(entry, dict) or not isinstance(files, dict):
        raise HookError("Managed hook manifest is missing ownership data")
    _record_event(record)
    for filename, digest in files.items():
        relative = Path(filename) if isinstance(filename, str) else Path("/")
        if relative.is_absolute() or ".." in relative.parts:
            raise HookError("Managed hook manifest contains an unsafe path")
        path = managed / relative
        if not isinstance(digest, str) or signature(path) != digest:
            raise HookError(
                f"Managed {hook.hook_id} files were modified; refusing to overwrite or remove them"
            )
    if compare_source:
        expected = {
            filename: signature(source)
            for filename, source in _source_files(hook).items()
        }
        if files != expected:
            raise HookError(
                f"Installed {hook.hook_id} version differs; uninstall then reinstall after review"
            )


def _adapter(hook: HookDefinition, provider: str) -> dict[str, str]:
    adapter = hook.adapters.get(provider)
    if adapter is None or adapter["status"] != "supported":
        raise HookError(
            f"{provider!r} does not support {hook.trigger_family}:{hook.trigger_event} "
            f"for {hook.hook_id}"
        )
    return adapter


def _event_entries(native_hooks: dict, event: str) -> list:
    entries = native_hooks.setdefault(event, [])
    if not isinstance(entries, list):
        raise HookError(f"Invalid Claude {event} hooks")
    return entries


def install(
    project: Path,
    *,
    provider: str,
    hooks: list[str] | None = None,
    trust: bool = False,
    dry_run: bool = False,
    uninstall: bool = False,
) -> list[str]:
    """Install or remove selected project hooks through a supported adapter."""
    available = discover_hooks()
    selected = _selected(hooks, available)
    adapters = {hook.name: _adapter(hook, provider) for hook in selected}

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
    records = _read_manifest(manifest)

    by_id = {hook.hook_id: hook for hook in available.values()}
    for hook_id, record in records.items():
        known = by_id.get(hook_id)
        if known is not None:
            _validate_record(
                record,
                known,
                managed,
                compare_source=not uninstall and known in selected,
            )
            entries = _event_entries(native_hooks, _record_event(record))
            if record["entry"] not in entries or entries.count(record["entry"]) != 1:
                raise HookError(
                    f"Managed {known.hook_id} entry was modified; refusing to overwrite or remove it"
                )

    if uninstall:
        uninstall_results: list[str] = []
        changed = False
        for hook in selected:
            record = records.get(hook.hook_id)
            if record is None:
                uninstall_results.append(f"Hook not installed: {hook.hook_id}")
                continue
            _validate_record(record, hook, managed, compare_source=False)
            entries = _event_entries(native_hooks, _record_event(record))
            if record["entry"] not in entries or entries.count(record["entry"]) != 1:
                raise HookError(
                    f"Managed {hook.hook_id} entry was modified; refusing to remove it"
                )
            if dry_run:
                uninstall_results.append(f"Would remove {hook.hook_id} from {settings}")
                continue

            entries.remove(record["entry"])
            records.pop(hook.hook_id)
            still_owned = {
                filename
                for other in records.values()
                for filename in other.get("files", {})
            }
            for filename in record["files"]:
                if filename not in still_owned:
                    (managed / filename).unlink()
            changed = True
            uninstall_results.append(f"Removed {hook.hook_id} from {settings}")

        if dry_run or not changed:
            return uninstall_results
        if records:
            manifest.write_text(
                json.dumps({"version": 1, "hooks": records}, indent=2) + "\n",
                encoding="utf-8",
            )
        else:
            manifest.unlink(missing_ok=True)
            managed.rmdir()
        settings.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        return uninstall_results

    if not trust and not dry_run:
        raise HookError(
            "Hooks run project-controlled code: pass --trust-project-commands after reviewing the project"
        )

    results: list[str] = []
    additions: list[tuple[HookDefinition, str, dict, dict[str, str]]] = []
    owned_files = {
        filename for record in records.values() for filename in record.get("files", {})
    }
    planned_hashes: dict[str, str] = {}
    for hook in selected:
        record = records.get(hook.hook_id)
        if record is not None:
            results.append(f"Already installed: {hook.hook_id} in {settings}")
            continue

        adapter = adapters[hook.name]
        event = adapter["event"]
        entries = _event_entries(native_hooks, event)
        sources = _source_files(hook)
        files = {filename: signature(source) for filename, source in sources.items()}
        for filename, digest in files.items():
            previous = planned_hashes.get(filename)
            if previous is not None and previous != digest:
                raise HookError(f"Selected hooks contain conflicting file {filename}")
            planned_hashes[filename] = digest
            target = managed / filename
            if target.exists():
                if filename not in owned_files:
                    raise HookError(
                        f"Unmanaged dispatcher exists; refusing to overwrite: {target}"
                    )
                if signature(target) != digest:
                    raise HookError(
                        f"Installed shared file differs; uninstall dependent hooks first: {target}"
                    )

        script = managed / hook.script.name
        entry = {
            "hooks": [
                {
                    "type": "command",
                    "command": _command(script, project, hook.name.replace("-", " ")),
                }
            ]
        }
        if entry in entries:
            raise HookError(
                f"Matching unowned hook exists; refusing duplicate: {hook.hook_id}"
            )
        additions.append((hook, event, entry, files))
        owned_files.update(files)
        if dry_run:
            results.append(f"Would install {hook.hook_id} at {settings} ({event})")

    if dry_run or not additions:
        return results

    if not managed.exists():
        managed.mkdir(parents=True, exist_ok=False)
    for hook, event, entry, files in additions:
        for filename, source in _source_files(hook).items():
            target = managed / filename
            if not target.exists():
                shutil.copyfile(source, target)
        records[hook.hook_id] = {"event": event, "entry": entry, "files": files}
        _event_entries(native_hooks, event).append(entry)
        results.append(f"Installed {hook.hook_id} in {settings}")

    manifest.write_text(
        json.dumps({"version": 1, "hooks": records}, indent=2) + "\n",
        encoding="utf-8",
    )
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return results


def _text_list(hooks: dict[str, HookDefinition]) -> str:
    lines = []
    for hook in hooks.values():
        adapters = ", ".join(
            f"{name}:{data['status']}" for name, data in sorted(hook.adapters.items())
        ) or "none"
        lines.append(
            f"{hook.name} ({hook.hook_id}) - {hook.description} "
            f"[AI={hook.ai_policy}, network={hook.network}, adapters={adapters}]"
        )
    return "\n".join(lines)


def _text_description(hook: HookDefinition) -> str:
    guide = hook.guide.relative_to(ROOT).as_posix()
    return "\n".join(
        (
            f"Name: {hook.name}",
            f"Canonical ID: {hook.hook_id}",
            f"Description: {hook.description}",
            f"Trigger: {hook.trigger_family}:{hook.trigger_event}",
            f"Failure policy: {hook.failure_policy}",
            f"AI policy: {hook.ai_policy}",
            f"Network policy: {hook.network}",
            f"Mutation policy: {hook.mutation}",
            f"Guide: {guide}",
            "Adapters: "
            + (", ".join(sorted(hook.adapters)) if hook.adapters else "none"),
        )
    )


def main(argv: list[str] | None = None) -> int:
    """Expose deterministic inspection and project-scoped hook installation."""
    try:
        available = discover_hooks()
    except HookDefinitionError as exc:
        print(f"Hook discovery failed: {exc}", file=sys.stderr)
        return 2

    parser = argparse.ArgumentParser(description=__doc__)
    inspection = parser.add_mutually_exclusive_group()
    inspection.add_argument("--list-hooks", action="store_true")
    inspection.add_argument("--describe", metavar="NAME_OR_ID")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--provider", help="native hook adapter (currently claude)")
    parser.add_argument("--project-root", type=Path)
    parser.add_argument("--hooks", nargs="+", choices=(*available, "all"))
    parser.add_argument("--trust-project-commands", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--uninstall", action="store_true")
    args = parser.parse_args(argv)

    if args.list_hooks:
        if args.format == "json":
            print(
                json.dumps(
                    [hook.public_metadata() for hook in available.values()],
                    indent=2,
                    sort_keys=True,
                )
            )
        else:
            print(_text_list(available))
        return 0

    if args.describe:
        hook = available.get(args.describe)
        if hook is None:
            hook = next(
                (item for item in available.values() if item.hook_id == args.describe),
                None,
            )
        if hook is None:
            print(f"Unknown hook: {args.describe}", file=sys.stderr)
            return 2
        if args.format == "json":
            print(json.dumps(hook.public_metadata(), indent=2, sort_keys=True))
        else:
            print(_text_description(hook))
        return 0

    if args.provider is None or args.project_root is None or args.hooks is None:
        parser.error(
            "installation requires --provider, --project-root, and --hooks; "
            "use --list-hooks or --describe for inspection"
        )

    try:
        for line in install(
            args.project_root,
            provider=args.provider,
            hooks=args.hooks,
            trust=args.trust_project_commands,
            dry_run=args.dry_run,
            uninstall=args.uninstall,
        ):
            print(line)
    except (HookDefinitionError, HookError, OSError, ValueError, KeyError) as exc:
        print(f"Hook installation failed: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
