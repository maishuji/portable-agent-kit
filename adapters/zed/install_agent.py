#!/usr/bin/env python3
"""Project a neutral agent profile into an installable Zed skill."""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from install_skills import InstallError, NAME_RE, install_skills, tree_signature  # noqa: E402
from validate_repository import frontmatter  # noqa: E402


def render_agent(agent_name: str, output: Path) -> None:
    """Render a validated neutral agent into a project-local skill tree."""
    if not NAME_RE.fullmatch(agent_name) or len(agent_name) > 64:
        raise InstallError(f"Invalid agent name: {agent_name!r}")
    source = ROOT / "agents" / agent_name
    tree_signature(source)  # Reject symlinks and non-regular files before reading.
    entry = source / "agent.md"
    if not entry.is_file():
        raise InstallError(f"Missing agent profile: {entry}")
    try:
        metadata = frontmatter(entry)
        if metadata.get("name") != agent_name or not metadata.get("description"):
            raise InstallError(f"Invalid profile name or description in {entry}")
        raw = entry.read_text(encoding="utf-8")
        policy = (ROOT / "shared" / "policy.md").read_text(encoding="utf-8")
    except (OSError, ValueError) as exc:
        raise InstallError(f"Cannot render agent {agent_name}: {exc}") from exc
    lines = raw.splitlines(keepends=True)
    end = next((index for index in range(1, len(lines)) if lines[index].strip() == "---"), None)
    if end is None:
        raise InstallError(f"Unterminated frontmatter in {entry}")
    description = metadata["description"].replace("\n", " ")
    if len(description) > 1024:
        raise InstallError(f"Agent description exceeds Zed skill limit: {entry}")
    skill_dir = output / agent_name
    skill_dir.mkdir()
    body = "".join(lines[end + 1 :]).lstrip()
    (skill_dir / "SKILL.md").write_text(
        f"---\nname: {agent_name}\ndescription: {description}\n---\n\n"
        "# Zed role adapter\n\n"
        "Follow the role below for this task. Read `references/policy.md` for the "
        "portable kit's mandatory policy before taking any action. "
        "A skill supplies task instructions; it does not create a separate Zed agent "
        "or grant additional tools or permissions.\n\n"
        + body,
        encoding="utf-8",
    )
    references = skill_dir / "references"
    references.mkdir()
    (references / "policy.md").write_text(policy, encoding="utf-8")


def install_agent(
    agent_name: str, destination: Path, *, dry_run: bool = False, replace: bool = False
) -> list[str]:
    """Install a generated skill without silently replacing a local copy."""
    with tempfile.TemporaryDirectory(prefix="zed-agent-") as temp:
        root = Path(temp)
        render_agent(agent_name, root)
        return install_skills(root, destination, [agent_name], dry_run=dry_run, replace=replace)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent", required=True, help="canonical agent name")
    parser.add_argument(
        "--destination", required=True, type=Path, help="Zed project .agents/skills directory"
    )
    parser.add_argument("--dry-run", action="store_true", help="preview without writing")
    parser.add_argument("--replace", action="store_true", help="back up a differing copy")
    args = parser.parse_args(argv)
    try:
        for message in install_agent(
            args.agent, args.destination, dry_run=args.dry_run, replace=args.replace
        ):
            print(message)
    except (InstallError, OSError) as exc:
        print(f"Install failed: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
