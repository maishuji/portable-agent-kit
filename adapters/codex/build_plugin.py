#!/usr/bin/env python3
"""Build a self-contained Codex Agent Plugin from canonical skills."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
SKILLS_ROOT = ROOT / "skills"
VERSION_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-(?:0|[1-9]\d*|[0-9A-Za-z-]*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9]\d*|[0-9A-Za-z-]*[A-Za-z-][0-9A-Za-z-]*))*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$"
)


class BuildError(ValueError):
    """Invalid package selection, version, or output destination."""


def selected_skills(skills_root: Path, names: list[str] | None) -> list[Path]:
    """Validate and return selected canonical skill directories in stable order."""
    from scripts.install_skills import InstallError, discover_skills, tree_signature

    try:
        available = discover_skills(skills_root)
        for name in available:
            tree_signature(skills_root / name)
    except InstallError as exc:
        raise BuildError(str(exc)) from exc
    selected = sorted(available) if names is None else names
    if not selected:
        raise BuildError("select at least one skill")
    if len(set(selected)) != len(selected):
        raise BuildError("duplicate skill names are not allowed")
    unknown = sorted(set(selected) - set(available))
    if unknown:
        raise BuildError(f"unknown skill(s): {', '.join(unknown)}")
    return [skills_root / name for name in sorted(selected)]


def manifest(version: str) -> dict[str, object]:
    """Return the minimal portable Agent Plugin manifest."""
    if not VERSION_RE.fullmatch(version):
        raise BuildError(f"invalid semantic version: {version!r}")
    return {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        "name": "portable-agent-kit",
        "version": version,
        "description": "Provider-neutral agent skills for software engineering and research workflows.",
        "license": "MIT",
        "repository": "https://github.com/maishuji/portable-agent-kit",
        "keywords": ["agents", "skills", "software-engineering"],
    }


def build_plugin(
    skills_root: Path,
    destination: Path,
    version: str,
    names: list[str] | None = None,
    *,
    dry_run: bool = False,
) -> list[str]:
    """Build the package atomically without overwriting existing user files."""
    package_manifest = manifest(version)
    sources = selected_skills(skills_root, names)
    source_root = skills_root.resolve(strict=True)
    target = destination.expanduser().resolve()
    if target == source_root or source_root in target.parents:
        raise BuildError("destination must not be inside the canonical skills directory")
    if target.exists() or target.is_symlink():
        raise BuildError(f"destination already exists; refusing to overwrite: {target}")
    skill_names = [source.name for source in sources]
    if dry_run:
        return [
            f"Would build {package_manifest['name']} v{version} at {target}",
            "Skills: " + ", ".join(skill_names),
            "No hooks or MCP servers will be included.",
        ]

    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".codex-plugin-", dir=target.parent))
    try:
        package = staging / "package"
        package.mkdir()
        (package / "skills").mkdir()
        from scripts.install_skills import tree_signature

        for source in sources:
            signature = tree_signature(source)
            copied = package / "skills" / source.name
            shutil.copytree(source, copied, symlinks=False)
            if tree_signature(copied) != signature:
                raise BuildError(f"canonical skill changed or copied incorrectly: {source}")
        (package / "plugin.json").write_text(
            json.dumps(package_manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        # Recheck the destination immediately before atomic publication.
        if target.exists() or target.is_symlink():
            raise BuildError(f"destination appeared during build: {target}")
        os.replace(package, target)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return [f"Built {target}", "Skills: " + ", ".join(skill_names)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", required=True, type=Path)
    parser.add_argument("--version", required=True, help="plugin package SemVer")
    parser.add_argument("--skill", action="append", dest="skills", help="include a skill; repeat to select several (default: all)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    try:
        for line in build_plugin(
            SKILLS_ROOT, args.destination, args.version, args.skills,
            dry_run=args.dry_run,
        ):
            print(line)
    except (BuildError, OSError) as exc:
        print(f"Plugin build failed: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
