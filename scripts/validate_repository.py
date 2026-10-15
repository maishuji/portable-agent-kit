#!/usr/bin/env python3
"""Validate the portable source tree without third-party dependencies."""

from __future__ import annotations

import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from hook_registry import CATALOG_PATH, HookDefinitionError, discover_hooks, render_catalog

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if len(lines) < 3 or lines[0].strip() != "---":
        raise ValueError("missing YAML frontmatter")
    try:
        end = lines.index("---", 1)
    except ValueError as exc:
        raise ValueError("unterminated YAML frontmatter") from exc

    values: dict[str, str] = {}
    for line in lines[1:end]:
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if not value.startswith(('"', "'")) and re.search(r":(?:\s|$)", value):
            raise ValueError(
                f"invalid unquoted YAML scalar for frontmatter field {key!r}; "
                "quote values containing a colon followed by whitespace"
            )
        values[key] = value.strip('"\'')
    return values


def validate_skills(errors: list[str]) -> None:
    names: dict[str, Path] = {}
    skills_root = ROOT / "skills"
    for skill_dir in sorted(path for path in skills_root.iterdir() if path.is_dir()):
        if skill_dir.name.startswith("_"):
            continue
        entry = skill_dir / "SKILL.md"
        if not entry.exists():
            errors.append(f"{entry}: missing SKILL.md")
            continue
        try:
            metadata = frontmatter(entry)
        except ValueError as exc:
            errors.append(f"{entry}: {exc}")
            continue
        for field in ("name", "description"):
            if not metadata.get(field):
                errors.append(f"{entry}: missing frontmatter field '{field}'")
        name = metadata.get("name", "")
        if name and not NAME_RE.fullmatch(name):
            errors.append(f"{entry}: invalid skill name '{name}'")
        if name in names:
            errors.append(f"{entry}: duplicate skill name '{name}' (also {names[name]})")
        elif name:
            names[name] = entry


def validate_agents(errors: list[str]) -> None:
    names: dict[str, Path] = {}
    agents_root = ROOT / "agents"
    for agent_dir in sorted(path for path in agents_root.iterdir() if path.is_dir()):
        if agent_dir.name.startswith("_"):
            continue
        entry = agent_dir / "agent.md"
        if not entry.exists():
            errors.append(f"{entry}: missing agent.md")
            continue
        try:
            metadata = frontmatter(entry)
        except ValueError as exc:
            errors.append(f"{entry}: {exc}")
            continue
        for field in ("name", "description"):
            if not metadata.get(field):
                errors.append(f"{entry}: missing frontmatter field '{field}'")
        name = metadata.get("name", "")
        if name and not NAME_RE.fullmatch(name):
            errors.append(f"{entry}: invalid agent name '{name}'")
        if name in names:
            errors.append(f"{entry}: duplicate agent name '{name}' (also {names[name]})")
        elif name:
            names[name] = entry


def validate_hooks(errors: list[str]) -> None:
    """Validate canonical hook metadata and its generated factual catalog."""
    try:
        hooks = discover_hooks()
        expected = render_catalog(hooks)
    except (HookDefinitionError, OSError) as exc:
        errors.append(f"hook definitions: {exc}")
        return
    try:
        current = CATALOG_PATH.read_text(encoding="utf-8")
    except OSError as exc:
        errors.append(f"{CATALOG_PATH}: generated hook catalog is unavailable: {exc}")
        return
    if current != expected:
        errors.append(
            f"{CATALOG_PATH}: generated hook catalog is stale; "
            "run python3 scripts/generate_hook_catalog.py"
        )


def main() -> int:
    errors: list[str] = []
    validate_skills(errors)
    validate_agents(errors)
    validate_hooks(errors)
    if errors:
        print("Repository validation failed:")
        print("\n".join(f"- {error}" for error in errors))
        return 1
    print("Repository validation passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
