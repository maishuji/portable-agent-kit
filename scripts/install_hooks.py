#!/usr/bin/env python3
"""Inspect, install, or remove supported native project hooks."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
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
    names: list[str] | None,
    available: dict[str, HookDefinition],
    provider: str | None = None,
) -> list[HookDefinition]:
    selected_names = names or ["lint"]
    if "all" in selected_names:
        # "all" means every hook the chosen provider supports.
        selected_names = [
            name
            for name, hook in available.items()
            if provider is None
            or hook.adapters.get(provider, {}).get("status") == "supported"
        ]
        if not selected_names:
            raise HookError(f"No hook supports the provider {provider!r}")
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
    if provider == "git":
        return install_git(project, hooks=hooks, dry_run=dry_run, uninstall=uninstall)
    available = discover_hooks()
    selected = _selected(hooks, available, provider)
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


# ---- Git provider -------------------------------------------------------------

GIT_MINIMUM = (2, 28)
HOOK_MANAGERS = (".pre-commit-config.yaml", ".husky", "lefthook.yml", ".lefthook.yml", "lefthook.yaml")
WRAPPER_MARK = "# Managed by portable-agent-kit; do not edit."
GIT_MANAGED = "portable-agent-kit"


def _git(project: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(project), *args], capture_output=True, text=True
    )
    if result.returncode != 0:
        raise HookError(f"git {' '.join(args)} failed in {project}: {result.stderr.strip()}")
    return result.stdout.strip()


def git_version() -> tuple[int, int]:
    out = subprocess.run(["git", "--version"], capture_output=True, text=True).stdout
    match = re.search(r"(\d+)\.(\d+)", out)
    if not match:
        raise HookError(f"Cannot read the Git version: {out.strip()!r}")
    return int(match.group(1)), int(match.group(2))


def _worktrees(project: Path) -> list[Path]:
    out = _git(project, "worktree", "list", "--porcelain")
    return [Path(line[len("worktree "):]) for line in out.splitlines() if line.startswith("worktree ")]


def git_layout(project: Path) -> tuple[Path, Path]:
    """Return (hooks directory, Git common directory), both absolute, after checks."""
    version = git_version()
    if version < GIT_MINIMUM:
        raise HookError(
            f"Git {version[0]}.{version[1]} is older than 2.28, which has no "
            "reference-transaction hook; refusing a partial install"
        )
    if _git(project, "rev-parse", "--is-bare-repository") == "true":
        raise HookError("Refusing a bare repository")
    common = Path(os.path.abspath(project / _git(project, "rev-parse", "--git-common-dir")))
    hooks = Path(os.path.abspath(project / _git(project, "rev-parse", "--git-path", "hooks")))
    if common not in hooks.parents:
        raise HookError(
            f"Hooks directory {hooks} is outside the Git directory {common} "
            "(core.hooksPath?); installing there would change tracked files or other "
            "repositories"
        )
    configured = subprocess.run(
        ["git", "-C", str(project), "config", "core.hooksPath"], capture_output=True, text=True
    ).stdout.strip()
    if configured and not Path(configured).expanduser().is_absolute():
        raise HookError(
            f"core.hooksPath is relative ({configured}); Git resolves it per worktree, "
            "so linked worktrees would run no hooks. Use an absolute path or unset it"
        )
    managers = sorted(
        {name for tree in _worktrees(project) for name in HOOK_MANAGERS if (tree / name).exists()}
    )
    if managers:
        raise HookError(
            f"A hook manager is configured ({', '.join(managers)}); refusing to compete "
            "with it. This repository gets no protection until chaining is supported"
        )
    return hooks, common


def _wrapper(event: str, script: str) -> str:
    # The guard is located at run time, so a moved repository keeps working;
    # if Git cannot answer, `exec` fails and the hook refuses.
    guard = (
        f'{shlex.quote(sys.executable)} "$(git rev-parse --git-common-dir)"'
        f'/{GIT_MANAGED}/{shlex.quote(script)} {event} "$@"'
    )
    lines = ["#!/bin/sh", WRAPPER_MARK]
    if event == "reference-transaction":
        # Fast exits that change no result, so housekeeping stays fast (`gc`
        # prunes each loose ref in its own transaction): the guard checks only
        # the `prepared` state, and deletions are always allowed and bring no
        # new commits. The deletion test mirrors `vcs_guard.is_zero`.
        lines += [
            '[ "$1" = prepared ] || exit 0',
            'input=$(cat)',
            "if printf '%s\\n' \"$input\" | grep -qvE '^[0-9a-f]+ 0+ '; then",
            f"  printf '%s\\n' \"$input\" | {guard}",
            "  exit $?",
            "fi",
            "exit 0",
        ]
    else:
        lines.append(f"exec {guard}")
    return "\n".join(lines) + "\n"


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _managed_path(common: Path, key: str, allowed: set[str]) -> Path:
    if key not in allowed:
        raise HookError(
            f"Unexpected path in the managed hook manifest: {key}. Remove the "
            "portable-agent-kit hook files and manifest by hand, then reinstall"
        )
    return common / key


def install_git(
    project: Path,
    *,
    hooks: list[str] | None,
    dry_run: bool = False,
    uninstall: bool = False,
) -> list[str]:
    """Install, update or remove the Git protection hooks of one repository."""
    available = discover_hooks()
    selected = _selected(hooks, available, "git")
    events = {hook.hook_id: _adapter(hook, "git")["event"] for hook in selected}
    project = project.expanduser().resolve()
    if not project.is_dir():
        raise HookError(f"Project root does not exist: {project}")
    hooks_dir, common = git_layout(project)
    managed = common / GIT_MANAGED
    manifest = managed / "hooks-manifest.json"
    if any(p.is_symlink() for p in (hooks_dir, managed, manifest)):
        raise HookError("Refusing symlinked hook paths")
    records = _read_manifest(manifest)

    def key(path: Path) -> str:
        return str(path.relative_to(common))

    # The only paths a manifest may name: the kit's scripts and Git event hooks.
    allowed = set()
    for hook in available.values():
        adapter = hook.adapters.get("git")
        if adapter and adapter.get("status") == "supported":
            allowed.add(key(managed / hook.script.name))
            allowed.add(key(hooks_dir / adapter["event"]))

    def managed_path(path_key: str) -> Path:
        return _managed_path(common, path_key, allowed)

    def verify(hook_id: str) -> None:
        for path_key, digest in records[hook_id].get("files", {}).items():
            path = managed_path(path_key)
            if not path.is_file() or path.is_symlink() or signature(path) != digest:
                raise HookError(
                    f"Managed {hook_id} file is missing or modified: {path}. Restore it or "
                    "remove the hook files and the manifest entry by hand"
                )

    def save() -> None:
        if records:
            managed.mkdir(parents=True, exist_ok=True)
            manifest.write_text(
                json.dumps({"version": 2, "hooks": records}, indent=2) + "\n", encoding="utf-8"
            )
        elif manifest.exists():
            manifest.unlink()
            if managed.is_dir() and not any(managed.iterdir()):
                managed.rmdir()

    results: list[str] = []
    for hook in selected:
        if hook.hook_id in records:
            verify(hook.hook_id)

    if uninstall:
        for hook in selected:
            record = records.get(hook.hook_id)
            if record is None:
                results.append(f"Hook not installed: {hook.hook_id}")
                continue
            if dry_run:
                results.append(f"Would remove {hook.hook_id} from {hooks_dir}")
                continue
            still = {f for other_id, other in records.items() if other_id != hook.hook_id for f in other["files"]}
            for path_key in record["files"]:
                if path_key not in still:
                    managed_path(path_key).unlink()
            records.pop(hook.hook_id)
            save()
            results.append(f"Removed {hook.hook_id} from {hooks_dir}")
        return results

    owned = {f for record in records.values() for f in record["files"]}
    planned: dict[Path, str] = {}
    actions: list[tuple[HookDefinition, str]] = []
    for hook in selected:
        event = events[hook.hook_id]
        guard = managed / hook.script.name
        wanted = {
            guard: hook.script.read_text(encoding="utf-8"),
            hooks_dir / event: _wrapper(event, hook.script.name),
        }
        expected = {key(path): _digest(text) for path, text in wanted.items()}
        record = records.get(hook.hook_id)
        if record is not None and record["files"] == expected:
            results.append(f"Already installed: {hook.hook_id} in {hooks_dir}")
            continue
        for path, text in wanted.items():
            if os.path.lexists(path) and path.is_symlink():
                raise HookError(f"Refusing a symlink at a hook path: {path}")
            if os.path.lexists(path) and key(path) not in owned:
                raise HookError(f"A hook not managed by this kit exists; refusing to overwrite: {path}")
            if path in planned and planned[path] != text:
                raise HookError(f"Conflicting contents planned for {path}")
            planned[path] = text
        actions.append((hook, "Updated" if record is not None else "Installed"))

    # A shared file owned by a hook that is not being changed must keep its contents.
    changing = {hook.hook_id for hook, _ in actions}
    for other_id, record in records.items():
        for path_key, digest in record["files"].items():
            path = managed_path(path_key)
            if path in planned and (not path.is_file() or path.is_symlink() or signature(path) != digest):
                raise HookError(
                    f"Managed file {path} (owned by {other_id}) is missing or modified; "
                    "restore it or remove the hook files and the manifest entry by hand"
                )
            if other_id in changing:
                continue
            if path in planned and _digest(planned[path]) != digest:
                raise HookError(
                    f"{path} is shared with {other_id}; update it too (for example --hooks all)"
                )

    if dry_run:
        verb = {"Installed": "Would install", "Updated": "Would update"}
        return results + [f"{verb[a]} {h.hook_id} as {hooks_dir / events[h.hook_id]}" for h, a in actions]
    if not actions:
        return results

    made_dirs = [d for d in (hooks_dir, managed) if not d.exists()]
    hooks_dir.mkdir(parents=True, exist_ok=True)
    managed.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    temporaries: list[Path] = []
    previous = {path: path.read_bytes() for path in planned if path.is_file()}
    try:
        for path, text in planned.items():
            if not path.is_file() or path.read_text(encoding="utf-8") != text:
                if not path.exists():
                    created.append(path)
                temporary = path.with_name(path.name + ".pak-tmp")
                if os.path.lexists(temporary):
                    raise HookError(f"Leftover temporary file; remove it after review: {temporary}")
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
                descriptor = os.open(temporary, flags, 0o755)
                temporaries.append(temporary)
                with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                    handle.write(text)
                os.replace(temporary, path)
        for hook, action in actions:
            event = events[hook.hook_id]
            files = {key(managed / hook.script.name): "", key(hooks_dir / event): ""}
            records[hook.hook_id] = {
                "event": event,
                "files": {k: signature(managed_path(k)) for k in files},
            }
            results.append(f"{action} {hook.hook_id} as {hooks_dir / event}")
        save()
    except BaseException:
        for path in temporaries:
            if path.is_file() and not path.is_symlink():
                path.unlink()
        for path in created:
            if path.is_file() and not path.is_symlink():
                path.unlink()
        for path, data in previous.items():
            path.write_bytes(data)
        for directory in reversed(made_dirs):
            if directory.is_dir() and not any(directory.iterdir()):
                directory.rmdir()
        raise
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
    parser.add_argument("--provider", choices=("claude", "git"), help="native hook adapter")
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
