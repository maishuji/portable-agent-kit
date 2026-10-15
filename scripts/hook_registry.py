"""Discover and validate canonical hook definitions without third-party packages."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFINITIONS_ROOT = ROOT / "hooks" / "definitions"
CATALOG_PATH = ROOT / "docs" / "generated" / "hooks-catalog.md"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ALLOWED_FAMILIES = {"agent", "vcs", "automation"}
ALLOWED_FAILURE_POLICIES = {"report", "block", "context"}
ALLOWED_ENGINES = {"script", "prompt", "agent"}
ALLOWED_AI_POLICIES = {"forbidden", "optional", "required"}
ALLOWED_NETWORK_POLICIES = {"forbidden", "optional", "required"}
ALLOWED_MUTATION_POLICIES = {"none", "project", "external"}
ALLOWED_ADAPTER_STATUSES = {"supported", "unsupported", "experimental"}


class HookDefinitionError(Exception):
    """A canonical hook definition is malformed, unsafe, or inconsistent."""


@dataclass(frozen=True)
class HookDefinition:
    """A validated hook definition normalized across supported schema versions."""

    name: str
    hook_id: str
    description: str
    scope: str
    trigger_family: str
    trigger_event: str
    action_type: str
    script: Path
    shared_scripts: tuple[Path, ...]
    failure_policy: str
    timeout_seconds: int
    engine: str
    ai_policy: str
    network: str
    mutation: str
    guide: Path
    adapters: dict[str, dict[str, str]]
    source: Path
    source_version: int

    @property
    def installed_files(self) -> tuple[Path, ...]:
        """Return action files in stable installation order without duplicates."""
        result: list[Path] = []
        for path in (self.script, *self.shared_scripts):
            if path not in result:
                result.append(path)
        return tuple(result)

    def public_metadata(self, root: Path = ROOT) -> dict[str, object]:
        """Return deterministic metadata suitable for CLI JSON output."""
        return {
            "name": self.name,
            "id": self.hook_id,
            "description": self.description,
            "scope": self.scope,
            "trigger": {"family": self.trigger_family, "event": self.trigger_event},
            "failure_policy": self.failure_policy,
            "timeout_seconds": self.timeout_seconds,
            "execution": {
                "engine": self.engine,
                "ai_policy": self.ai_policy,
                "network": self.network,
                "mutation": self.mutation,
            },
            "documentation": {"guide": self.guide.relative_to(root).as_posix()},
            "adapters": self.adapters,
        }


def _object(value: object, label: str, source: Path) -> dict:
    if not isinstance(value, dict):
        raise HookDefinitionError(f"{source}: {label} must be an object")
    return value


def _nonempty(value: object, label: str, source: Path) -> str:
    if not isinstance(value, str) or not value.strip():
        raise HookDefinitionError(f"{source}: {label} must be a nonempty string")
    return value.strip()


def _contains_symlink(path: Path, root: Path) -> bool:
    """Return whether a repository-relative path traverses a symlink."""
    normalized = Path(os.path.abspath(path))
    allowed = Path(os.path.abspath(root))
    try:
        relative = normalized.relative_to(allowed)
    except ValueError:
        return normalized.is_symlink()
    current = allowed
    for part in relative.parts:
        current /= part
        if current.is_symlink():
            return True
    return False


def _safe_file(
    base: Path, value: object, label: str, source: Path, *, root: Path
) -> Path:
    relative = Path(_nonempty(value, label, source))
    if relative.is_absolute():
        raise HookDefinitionError(f"{source}: {label} must be relative")
    candidate = base / relative
    if _contains_symlink(candidate, root):
        raise HookDefinitionError(f"{source}: {label} must not be a symlink: {relative}")
    resolved = candidate.resolve()
    allowed = root.resolve()
    if resolved != allowed and allowed not in resolved.parents:
        raise HookDefinitionError(f"{source}: {label} escapes the repository: {relative}")
    if not resolved.is_file():
        raise HookDefinitionError(f"{source}: {label} does not name a regular file: {relative}")
    return resolved


def _migrate_v1(name: str, hook: dict, source: Path) -> dict:
    """Normalize the released v1 agent-stop shape without changing its behavior."""
    event = _nonempty(hook.get("event"), "event", source)
    adapters: dict[str, dict[str, str]] = {}
    if event == "agent_stop":
        adapters["claude"] = {
            "status": "supported",
            "event": "Stop",
            "minimum_version": "unverified",
        }
    migrated = dict(hook)
    migrated.pop("event", None)
    migrated.update(
        {
            "name": name,
            "trigger": {"family": "agent", "event": event},
            "failure_policy": "report",
            "execution": {
                "engine": "script",
                "ai_policy": "forbidden",
                "network": "forbidden",
                "mutation": "none",
            },
            "documentation": {"guide": f"docs/hooks/{name}.md"},
            "adapters": adapters,
        }
    )
    return migrated


def load_definition(path: Path, *, root: Path = ROOT) -> HookDefinition:
    """Load one definition file, migrate v1 in memory, and validate all paths."""
    if path.is_symlink() or not path.is_file():
        raise HookDefinitionError(f"Refusing non-regular hook definition: {path}")
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HookDefinitionError(f"{path}: invalid JSON: {exc}") from exc
    document = _object(document, "document", path)
    version = document.get("version")
    hooks = document.get("hooks")
    if version not in (1, 2) or not isinstance(hooks, list) or len(hooks) != 1:
        raise HookDefinitionError(f"{path}: expected schema version 1 or 2 with exactly one hook")
    name = path.stem
    if not NAME_RE.fullmatch(name):
        raise HookDefinitionError(f"{path}: invalid definition name {name!r}")
    hook = _object(hooks[0], "hooks[0]", path)
    if version == 1:
        hook = _migrate_v1(name, hook, path)

    declared_name = _nonempty(hook.get("name"), "name", path)
    if declared_name != name:
        raise HookDefinitionError(f"{path}: name {declared_name!r} does not match filename {name!r}")
    hook_id = _nonempty(hook.get("id"), "id", path)
    if not NAME_RE.fullmatch(hook_id):
        raise HookDefinitionError(f"{path}: invalid hook id {hook_id!r}")
    description = _nonempty(hook.get("description"), "description", path)
    scope = _nonempty(hook.get("scope"), "scope", path)

    trigger = _object(hook.get("trigger"), "trigger", path)
    family = _nonempty(trigger.get("family"), "trigger.family", path)
    if family not in ALLOWED_FAMILIES:
        raise HookDefinitionError(f"{path}: unsupported trigger family {family!r}")
    event = _nonempty(trigger.get("event"), "trigger.event", path)

    action = _object(hook.get("action"), "action", path)
    action_type = _nonempty(action.get("type"), "action.type", path)
    if action_type != "command":
        raise HookDefinitionError(f"{path}: only command actions are currently supported")
    script = _safe_file(
        path.parent, action.get("script"), "action.script", path, root=root
    )
    raw_shared = action.get("shared_scripts", [])
    if not isinstance(raw_shared, list):
        raise HookDefinitionError(f"{path}: action.shared_scripts must be an array")
    shared = tuple(
        _safe_file(
            path.parent,
            item,
            f"action.shared_scripts[{index}]",
            path,
            root=root,
        )
        for index, item in enumerate(raw_shared)
    )

    failure = _nonempty(hook.get("failure_policy"), "failure_policy", path)
    if failure not in ALLOWED_FAILURE_POLICIES:
        raise HookDefinitionError(f"{path}: unsupported failure policy {failure!r}")
    timeout = hook.get("timeout_seconds")
    if type(timeout) is not int or not 1 <= timeout <= 600:
        raise HookDefinitionError(f"{path}: timeout_seconds must be an integer from 1 to 600")

    execution = _object(hook.get("execution"), "execution", path)
    engine = _nonempty(execution.get("engine"), "execution.engine", path)
    ai_policy = _nonempty(execution.get("ai_policy"), "execution.ai_policy", path)
    network = _nonempty(execution.get("network"), "execution.network", path)
    mutation = _nonempty(execution.get("mutation"), "execution.mutation", path)
    if engine not in ALLOWED_ENGINES:
        raise HookDefinitionError(f"{path}: unsupported execution engine {engine!r}")
    if ai_policy not in ALLOWED_AI_POLICIES:
        raise HookDefinitionError(f"{path}: unsupported AI policy {ai_policy!r}")
    if network not in ALLOWED_NETWORK_POLICIES:
        raise HookDefinitionError(f"{path}: unsupported network policy {network!r}")
    if mutation not in ALLOWED_MUTATION_POLICIES:
        raise HookDefinitionError(f"{path}: unsupported mutation policy {mutation!r}")
    if engine == "script" and ai_policy == "required":
        raise HookDefinitionError(f"{path}: script hooks cannot require AI")

    documentation = _object(hook.get("documentation"), "documentation", path)
    guide_value = _nonempty(documentation.get("guide"), "documentation.guide", path)
    guide_relative = Path(guide_value)
    if guide_relative.is_absolute() or ".." in guide_relative.parts:
        raise HookDefinitionError(f"{path}: documentation.guide must be repository-relative")
    guide_candidate = root / guide_relative
    if _contains_symlink(guide_candidate, root):
        raise HookDefinitionError(f"{path}: documentation guide must not be a symlink")
    guide = guide_candidate.resolve()
    allowed_root = root.resolve()
    if allowed_root not in guide.parents or not guide.is_file():
        raise HookDefinitionError(f"{path}: documentation guide does not exist: {guide_value}")
    if f"`{hook_id}`" not in guide.read_text(encoding="utf-8"):
        raise HookDefinitionError(
            f"{path}: guide must name canonical id {hook_id!r} as inline code"
        )

    raw_adapters = _object(hook.get("adapters", {}), "adapters", path)
    adapters: dict[str, dict[str, str]] = {}
    for provider, raw in sorted(raw_adapters.items()):
        if not NAME_RE.fullmatch(provider):
            raise HookDefinitionError(f"{path}: invalid adapter name {provider!r}")
        adapter = _object(raw, f"adapters.{provider}", path)
        status = _nonempty(adapter.get("status"), f"adapters.{provider}.status", path)
        if status not in ALLOWED_ADAPTER_STATUSES:
            raise HookDefinitionError(f"{path}: unsupported adapter status {status!r}")
        adapters[provider] = {
            "status": status,
            "event": _nonempty(adapter.get("event"), f"adapters.{provider}.event", path),
            "minimum_version": _nonempty(
                adapter.get("minimum_version"),
                f"adapters.{provider}.minimum_version",
                path,
            ),
        }

    return HookDefinition(
        name=declared_name,
        hook_id=hook_id,
        description=description,
        scope=scope,
        trigger_family=family,
        trigger_event=event,
        action_type=action_type,
        script=script,
        shared_scripts=shared,
        failure_policy=failure,
        timeout_seconds=timeout,
        engine=engine,
        ai_policy=ai_policy,
        network=network,
        mutation=mutation,
        guide=guide,
        adapters=adapters,
        source=path.resolve(),
        source_version=version,
    )


def discover_hooks(
    definitions_root: Path = DEFINITIONS_ROOT, *, root: Path = ROOT
) -> dict[str, HookDefinition]:
    """Discover definitions in stable order and reject duplicate canonical ids."""
    if definitions_root.is_symlink() or not definitions_root.is_dir():
        raise HookDefinitionError(f"Hook definitions directory does not exist: {definitions_root}")
    hooks: dict[str, HookDefinition] = {}
    ids: dict[str, Path] = {}
    for path in sorted(definitions_root.glob("*.json")):
        hook = load_definition(path, root=root)
        if hook.name in hooks:
            raise HookDefinitionError(f"Duplicate hook name {hook.name!r}: {path}")
        if hook.hook_id in ids:
            raise HookDefinitionError(
                f"Duplicate hook id {hook.hook_id!r}: {path} and {ids[hook.hook_id]}"
            )
        hooks[hook.name] = hook
        ids[hook.hook_id] = path
    if not hooks:
        raise HookDefinitionError(f"No hook definitions found in {definitions_root}")
    return hooks


def render_catalog(hooks: dict[str, HookDefinition], *, root: Path = ROOT) -> str:
    """Render a stable factual catalog; explanatory prose remains human-authored."""
    lines = [
        "<!-- Generated by scripts/generate_hook_catalog.py; do not edit manually. -->",
        "# Hook catalog",
        "",
        "This table is generated from the canonical files in `hooks/definitions/`. See",
        "[`docs/hooks.md`](../hooks.md) for concepts, safety, and installation guidance.",
        "",
        "| Name | Canonical ID | Trigger | Failure | AI | Network | Mutation | Adapters | Guide |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    catalog_parent = root / "docs" / "generated"
    for name in sorted(hooks):
        hook = hooks[name]
        adapters = ", ".join(
            f"{name} ({data['status']}: {data['event']})"
            for name, data in sorted(hook.adapters.items())
        ) or "none"
        guide = Path(os.path.relpath(hook.guide, catalog_parent)).as_posix()
        lines.append(
            f"| `{hook.name}` | `{hook.hook_id}` | "
            f"`{hook.trigger_family}:{hook.trigger_event}` | `{hook.failure_policy}` | "
            f"`{hook.ai_policy}` | `{hook.network}` | `{hook.mutation}` | "
            f"{adapters} | [{hook.guide.stem}]({guide}) |"
        )
    lines.extend(
        [
            "",
            "Generated facts are intentionally concise. Each linked guide explains behavior,",
            "trust boundaries, limitations, and authoritative CI counterparts.",
            "",
        ]
    )
    return "\n".join(lines)
