#!/usr/bin/env python3
"""Install selected portable skills into a caller-specified directory."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import stat
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILLS_ROOT = ROOT / "skills"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# Generated interpreter caches are neither installed nor compared.
GENERATED_DIRS = frozenset({"__pycache__"})
GENERATED_SUFFIXES = frozenset({".pyc", ".pyo"})
IGNORE_GENERATED = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo")


class InstallError(Exception):
    """An invalid skill, destination, or conflicting installation."""


def is_generated(relative: Path) -> bool:
    """Return whether a skill-relative path is a generated interpreter cache."""
    return (
        any(part in GENERATED_DIRS for part in relative.parts)
        or relative.suffix in GENERATED_SUFFIXES
    )


def read_skill_metadata(skill_dir: Path) -> dict[str, str]:
    """Read and validate the required skill frontmatter."""
    entry = skill_dir / "SKILL.md"
    if entry.is_symlink():
        raise InstallError(f"Refusing symlinked skill entry point: {entry}")
    try:
        lines = entry.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise InstallError(f"Cannot read {entry}: {exc}") from exc

    if len(lines) < 3 or lines[0].strip() != "---":
        raise InstallError(f"{entry}: missing YAML frontmatter")
    try:
        end = lines.index("---", 1)
    except ValueError as exc:
        raise InstallError(f"{entry}: unterminated YAML frontmatter") from exc

    metadata: dict[str, str] = {}
    for line in lines[1:end]:
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if not value.startswith(("\"", "'")) and re.search(r":(?:\s|$)", value):
            raise InstallError(
                f"{entry}: invalid unquoted YAML scalar for frontmatter field {key!r}; "
                "quote values containing a colon followed by whitespace"
            )
        if key in metadata:
            raise InstallError(f"{entry}: duplicate frontmatter field {key!r}")
        metadata[key] = value.strip("\"'")

    for required in ("name", "description"):
        if not metadata.get(required):
            raise InstallError(f"{entry}: missing frontmatter field {required!r}")
    if not NAME_RE.fullmatch(metadata["name"]):
        raise InstallError(f"{entry}: invalid skill name {metadata['name']!r}")
    if metadata["name"] != skill_dir.name:
        raise InstallError(
            f"{entry}: skill name {metadata['name']!r} does not match "
            f"directory {skill_dir.name!r}"
        )
    return metadata


def discover_skills(skills_root: Path) -> dict[str, dict[str, str]]:
    """Return the validated, provider-neutral skill directories."""
    if not skills_root.is_dir():
        raise InstallError(f"Skills directory does not exist: {skills_root}")

    skills: dict[str, dict[str, str]] = {}
    for skill_dir in sorted(skills_root.iterdir()):
        if skill_dir.name.startswith("_"):
            continue
        if skill_dir.is_symlink():
            raise InstallError(f"Refusing symlinked skill entry: {skill_dir}")
        if not skill_dir.is_dir():
            continue
        if not NAME_RE.fullmatch(skill_dir.name):
            raise InstallError(f"Invalid skill directory name: {skill_dir.name!r}")
        skills[skill_dir.name] = read_skill_metadata(skill_dir)
    return skills


def tree_signature(root: Path) -> dict[Path, tuple[str, int, int, str]]:
    """Describe a regular-file/directory tree without following symlinks."""
    if root.is_symlink() or not root.is_dir():
        raise InstallError(f"Expected a regular skill directory: {root}")

    entries: dict[Path, tuple[str, int, int, str]] = {
        Path("."): ("directory", stat.S_IMODE(root.lstat().st_mode), 0, "")
    }
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        if is_generated(relative):
            continue
        if path.is_symlink():
            raise InstallError(f"Refusing symlink in skill tree: {path}")
        info = path.lstat()
        permissions = stat.S_IMODE(info.st_mode)
        if stat.S_ISDIR(info.st_mode):
            entries[relative] = ("directory", permissions, 0, "")
        elif stat.S_ISREG(info.st_mode):
            digest = hashlib.sha256()
            with path.open("rb") as file:
                for chunk in iter(lambda: file.read(1024 * 1024), b""):
                    digest.update(chunk)
            entries[relative] = (
                "file",
                permissions,
                info.st_size,
                digest.hexdigest(),
            )
        else:
            raise InstallError(f"Refusing non-regular skill entry: {path}")
    return entries


def choose_backup_root(destination: Path) -> Path:
    """Choose a unique backup directory alongside, not inside, the target."""
    backup_parent = destination.parent / f".{destination.name}-skill-backups"
    if backup_parent.exists() and not backup_parent.is_dir():
        raise InstallError(f"Backup path is not a directory: {backup_parent}")

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    candidate = backup_parent / timestamp
    suffix = 1
    while candidate.exists():
        candidate = backup_parent / f"{timestamp}-{suffix:02d}"
        suffix += 1
    return candidate


def plan_installation(
    skills_root: Path,
    destination: Path,
    names: list[str],
    *,
    replace: bool = False,
) -> list[dict[str, object]]:
    """Validate every selected skill and target before installing anything."""
    skills = discover_skills(skills_root)
    if not names:
        raise InstallError("Select one or more skills to install")

    source_root = skills_root.resolve()
    target_root = destination.expanduser().resolve()
    if target_root != source_root and source_root in target_root.parents:
        raise InstallError(
            f"Destination cannot be nested inside the canonical skills directory: "
            f"{target_root}"
        )

    selected: list[str] = []
    for name in names:
        if name not in skills:
            choices = ", ".join(sorted(skills))
            raise InstallError(f"Unknown skill {name!r}. Available skills: {choices}")
        if name not in selected:
            selected.append(name)

    if target_root.exists() and not target_root.is_dir():
        raise InstallError(f"Destination is not a directory: {target_root}")

    plans: list[dict[str, object]] = []
    replacements: list[str] = []
    for name in selected:
        source = skills_root / name
        source_signature = tree_signature(source)
        target = target_root / name
        if target.is_symlink():
            raise InstallError(f"Refusing symlinked destination: {target}")
        existing_signature = None
        if target.exists():
            try:
                existing_signature = tree_signature(target)
            except InstallError as exc:
                raise InstallError(
                    f"Refusing unsafe existing destination {target}: {exc}"
                ) from exc
            if source_signature == existing_signature:
                status = "current"
            elif replace:
                status = "replace"
                replacements.append(name)
            else:
                raise InstallError(
                    f"Destination already exists with different content: {target}. "
                    "Inspect and preserve local changes, then rerun with --replace "
                    "to save a backup before updating."
                )
        else:
            status = "install"
        plans.append(
            {
                "name": name,
                "source": source,
                "source_signature": source_signature,
                "target": target,
                "existing_signature": existing_signature,
                "status": status,
            }
        )

    if replacements:
        backup_root = choose_backup_root(target_root)
        for plan in plans:
            if plan["status"] == "replace":
                plan["backup"] = backup_root / str(plan["name"])
    return plans


def install_skills(
    skills_root: Path,
    destination: Path,
    names: list[str],
    *,
    dry_run: bool = False,
    replace: bool = False,
) -> list[str]:
    """Install full skill directories without overwriting by default."""
    plans = plan_installation(skills_root, destination, names, replace=replace)
    target_root = destination.expanduser().resolve()

    if dry_run:
        results = []
        for plan in plans:
            name = str(plan["name"])
            status = str(plan["status"])
            if status == "current":
                results.append(f"Already current: {plan['target']}")
            elif status == "replace":
                results.append(f"Would back up {plan['target']} to {plan['backup']}")
                results.append(f"Would update {plan['target']}")
            else:
                results.append(f"Would install {name} to {plan['target']}")
        return results

    pending = [plan for plan in plans if plan["status"] != "current"]
    if not pending:
        return [f"Already current: {plan['target']}" for plan in plans]

    target_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".install-skills-", dir=target_root) as temp:
        staging_root = Path(temp)
        for plan in pending:
            staged = staging_root / str(plan["name"])
            shutil.copytree(
                plan["source"],
                staged,
                copy_function=shutil.copy2,
                symlinks=True,
                ignore=IGNORE_GENERATED,
            )
            if tree_signature(staged) != plan["source_signature"]:
                raise InstallError(
                    f"Canonical skill changed during installation: {plan['source']}"
                )

        for plan in pending:
            target = Path(plan["target"])
            if plan["status"] == "replace":
                if tree_signature(target) != plan["existing_signature"]:
                    raise InstallError(
                        f"Existing destination changed during installation: {target}"
                    )
            elif target.exists() or target.is_symlink():
                raise InstallError(
                    f"Destination appeared during installation; refusing to overwrite: {target}"
                )

        backups = [plan for plan in pending if plan["status"] == "replace"]
        if backups:
            backup_root = Path(backups[0]["backup"]).parent
            backup_root.mkdir(parents=True, exist_ok=False)
            for plan in backups:
                shutil.copytree(
                    plan["target"],
                    plan["backup"],
                    copy_function=shutil.copy2,
                    symlinks=True,
                )
                if tree_signature(plan["backup"]) != plan["existing_signature"]:
                    raise InstallError(
                        f"Existing skill changed while backing up: {plan['target']}"
                    )

        results = []
        for plan in pending:
            name = str(plan["name"])
            target = Path(plan["target"])
            staged = staging_root / name
            if plan["status"] == "replace":
                if tree_signature(target) != plan["existing_signature"]:
                    raise InstallError(
                        f"Existing destination changed during installation: {target}"
                    )
                previous = staging_root / f"{name}-previous"
                os.replace(target, previous)
                try:
                    os.replace(staged, target)
                except OSError:
                    os.replace(previous, target)
                    raise
                results.append(f"Updated {target}; backup: {plan['backup']}")
            else:
                if target.exists() or target.is_symlink():
                    raise InstallError(
                        f"Destination appeared during installation; refusing to overwrite: {target}"
                    )
                os.replace(staged, target)
                results.append(f"Installed {target}")
    return results


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Install complete, provider-neutral skill directories into any "
            "user-selected skills directory."
        )
    )
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument(
        "--skill",
        nargs="+",
        metavar="NAME",
        help="install selected skill names",
    )
    selection.add_argument(
        "--all",
        action="store_true",
        help="install every canonical skill",
    )
    selection.add_argument(
        "--list",
        action="store_true",
        help="list canonical skill names and descriptions",
    )
    parser.add_argument(
        "--destination",
        type=Path,
        help="target skills directory (client/provider paths are not assumed)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="show planned actions without creating files or directories",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="update differing copies after making a timestamped backup",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list:
        if args.destination is not None or args.dry_run or args.replace:
            parser.error("--list cannot be combined with installation options")
        try:
            for name, metadata in sorted(discover_skills(SKILLS_ROOT).items()):
                print(f"{name}\t{metadata['description']}")
        except InstallError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        return 0

    if args.destination is None:
        parser.error("--destination is required unless using --list")
    names = sorted(discover_skills(SKILLS_ROOT)) if args.all else args.skill
    try:
        for result in install_skills(
            SKILLS_ROOT,
            args.destination,
            names,
            dry_run=args.dry_run,
            replace=args.replace,
        ):
            print(result)
    except (InstallError, OSError) as exc:
        print(f"Install failed: {exc}", file=sys.stderr)
        print(
            "Inspect the destination and any reported backup before retrying; "
            "multi-skill filesystem operations may be partially complete.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
