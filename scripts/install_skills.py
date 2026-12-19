#!/usr/bin/env python3
"""Install selected portable skills into a caller-specified directory."""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILLS_ROOT = ROOT / "skills"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
# Generated interpreter caches are neither copied nor compared.
GENERATED_DIRS = frozenset({"__pycache__"})
GENERATED_SUFFIXES = frozenset({".pyc", ".pyo"})
# Variables that would make Git inspect another repository than the destination's.
GIT_ENV_OVERRIDES = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR")


class InstallError(Exception):
    """An invalid skill, destination, or conflicting installation."""


def is_generated(path: Path, relative: Path) -> bool:
    """Return whether a skill-relative path is a generated interpreter cache.

    Only real ``__pycache__`` directories, their contents, and regular
    ``*.pyc``/``*.pyo`` files qualify. Symlinks and other special entries are
    never skipped, so the tree's safety checks still apply to them.
    """
    if any(part in GENERATED_DIRS for part in relative.parts[:-1]):
        return True
    if path.is_symlink():
        return False
    if relative.name in GENERATED_DIRS:
        return path.is_dir()
    return relative.suffix in GENERATED_SUFFIXES and path.is_file()


def ignore_generated(directory: str, names: list[str]) -> set[str]:
    """``shutil.copytree`` ignore callback for generated interpreter caches."""
    base = Path(directory)
    return {name for name in names if is_generated(base / name, Path(name))}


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
        if is_generated(path, relative):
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


def validate_selection(
    skills_root: Path, destination: Path, names: list[str]
) -> tuple[list[str], Path]:
    """Validate the selected names and destination; return them deduplicated."""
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
    return selected, target_root


def git_path_state(path: Path) -> str | None:
    """Classify a path for Git: tracked, ignored, unignored, unknown, or None.

    ``None`` means Git is unavailable or the path is outside a work tree.
    ``unknown`` means the path is in a work tree but Git could not classify it.
    The check is a best-effort safeguard, not required for installation; it
    ignores ``GIT_DIR``-style overrides so it inspects the destination's own
    repository.
    """
    git = shutil.which("git")
    if git is None:
        return None
    # The destination may not exist yet: query Git from its nearest existing
    # ancestor, using a path relative to that ancestor.
    parent = path.parent
    while not parent.is_dir():
        if parent == parent.parent:
            return None
        parent = parent.parent
    relative = os.path.relpath(path, parent)

    env = {key: value for key, value in os.environ.items() if key not in GIT_ENV_OVERRIDES}

    def run(*args: str) -> subprocess.CompletedProcess[str] | None:
        try:
            return subprocess.run(
                [git, "-C", str(parent), *args],
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
                env=env,
            )
        except (OSError, subprocess.SubprocessError):
            return None

    inside = run("rev-parse", "--is-inside-work-tree")
    if inside is None or inside.returncode != 0 or inside.stdout.strip() != "true":
        # A broken or untrusted repository also fails here: report it as
        # unknown rather than silently treating the path as outside Git.
        if any((ancestor / ".git").exists() for ancestor in (parent, *parent.parents)):
            return "unknown"
        return None
    tracked = run("ls-files", "--", relative)
    if tracked is None or tracked.returncode != 0:
        return "unknown"
    if tracked.stdout.strip():
        return "tracked"
    ignored = run("check-ignore", "-q", "--", relative)
    if ignored is None or ignored.returncode not in (0, 1):
        return "unknown"
    return "ignored" if ignored.returncode == 0 else "unignored"


def git_warning(target: Path, state: str | None) -> str | None:
    """Return the warning for a link whose Git state is risky, if any."""
    if state == "unignored":
        return (
            f"Warning: {target} is not ignored by Git; do not commit this "
            "machine-local link."
        )
    if state == "tracked":
        return (
            f"Warning: {target} is tracked by Git; remove it from the index "
            "(git rm --cached) so the machine-local link is not committed."
        )
    if state == "unknown":
        return (
            f"Warning: could not check whether Git ignores {target}; do not "
            "commit this machine-local link."
        )
    return None


def plan_links(
    skills_root: Path,
    destination: Path,
    names: list[str],
    *,
    replace: bool = False,
) -> list[dict[str, object]]:
    """Validate every selected skill and link target before changing anything."""
    selected, target_root = validate_selection(skills_root, destination, names)

    plans: list[dict[str, object]] = []
    needs_backup = False
    for name in selected:
        source = (skills_root / name).resolve()
        source_signature = tree_signature(source)
        target = target_root / name
        existing_signature = None
        backup = False

        if target.is_symlink():
            if target.resolve() == source:
                status = "current"
            else:
                raise InstallError(
                    f"Refusing to replace a symlink that points elsewhere: "
                    f"{target} -> {os.readlink(target)}"
                )
        elif target.exists():
            try:
                existing_signature = tree_signature(target)
            except InstallError as exc:
                raise InstallError(
                    f"Refusing unsafe existing destination {target}: {exc}"
                ) from exc
            if not replace:
                raise InstallError(
                    f"Destination already contains a copy: {target}. Rerun with "
                    "--replace to replace it with a link (a differing copy is "
                    "backed up first)."
                )
            status = "convert"
            backup = existing_signature != source_signature
            needs_backup = needs_backup or backup
        else:
            status = "link"

        git_state = git_path_state(target) if status != "current" else None
        if git_state == "tracked":
            raise InstallError(
                f"Refusing to link a Git-tracked skill: {target}. A machine-local "
                "link would be committed in place of the shared copy; keep a copy "
                "and update it without --link."
            )

        plans.append(
            {
                "name": name,
                "source": source,
                "link_text": os.path.relpath(source, target_root),
                "target": target,
                "existing_signature": existing_signature,
                "status": status,
                "backup": backup,
                "git_state": git_state,
            }
        )

    if needs_backup:
        backup_root = choose_backup_root(target_root)
        for plan in plans:
            if plan["backup"]:
                plan["backup"] = backup_root / str(plan["name"])
    return plans


def link_skills(
    skills_root: Path,
    destination: Path,
    names: list[str],
    *,
    dry_run: bool = False,
    replace: bool = False,
) -> list[str]:
    """Install skills as relative symlinks to their canonical directories.

    Links always reflect the canonical working tree, including uncommitted or
    branch-specific changes. They are machine-local: they break if the kit is
    moved and must not be committed to a shared repository.
    """
    plans = plan_links(skills_root, destination, names, replace=replace)
    target_root = destination.expanduser().resolve()

    if dry_run:
        results: list[str] = []
        for plan in plans:
            target, status = plan["target"], plan["status"]
            if status == "current":
                results.append(f"Already linked: {target}")
                continue
            if plan["backup"]:
                results.append(f"Would back up {target} to {plan['backup']}")
            verb = "replace copy" if status == "convert" else "link"
            results.append(f"Would {verb} {target} -> {plan['link_text']}")
            warning = git_warning(Path(target), plan["git_state"])
            if warning:
                results.append(warning)
        return results

    pending = [plan for plan in plans if plan["status"] != "current"]

    def check_unchanged(plan: dict[str, object]) -> None:
        target = Path(plan["target"])
        if plan["status"] == "convert":
            if target.is_symlink() or tree_signature(target) != plan["existing_signature"]:
                raise InstallError(
                    f"Existing destination changed during installation: {target}"
                )
        elif target.exists() or target.is_symlink():
            raise InstallError(
                f"Destination appeared during installation; refusing to overwrite: {target}"
            )

    # Check every target before changing any of them.
    for plan in pending:
        check_unchanged(plan)

    results = []
    if pending:
        target_root.mkdir(parents=True, exist_ok=True)
    backups = [plan for plan in pending if plan["backup"]]
    if backups:
        Path(backups[0]["backup"]).parent.mkdir(parents=True, exist_ok=False)
        for plan in backups:
            shutil.copytree(
                plan["target"], plan["backup"], copy_function=shutil.copy2, symlinks=True
            )
            if tree_signature(plan["backup"]) != plan["existing_signature"]:
                raise InstallError(
                    f"Existing skill changed while backing up: {plan['target']}"
                )

    completed: list[str] = []
    # Old copies are moved here and deleted only once they are no longer
    # needed; the directory is kept if a copy could not be restored.
    retired_root = (
        Path(tempfile.mkdtemp(prefix=".install-skills-", dir=target_root))
        if pending
        else None
    )
    keep_retired_root = False
    try:
        for plan in plans:
            target = Path(plan["target"])
            if plan["status"] == "current":
                results.append(f"Already linked: {target}")
                continue
            check_unchanged(plan)
            retired = None
            created = False
            try:
                if plan["status"] == "convert":
                    moved = retired_root / str(plan["name"])
                    os.replace(target, moved)
                    retired = moved
                os.symlink(plan["link_text"], target, target_is_directory=True)
                created = True
                if target.resolve() != plan["source"]:
                    raise InstallError(
                        f"Link does not resolve to the canonical skill: {target}"
                    )
            except BaseException as exc:
                if created and target.is_symlink():
                    target.unlink()
                if retired is not None:
                    try:
                        os.replace(retired, target)
                    except OSError as restore_exc:
                        keep_retired_root = True
                        raise InstallError(
                            f"{exc}; could not restore {target} ({restore_exc}). "
                            f"The previous copy is kept at {retired}"
                        ) from exc
                raise
            message = f"Linked {target} -> {plan['link_text']}"
            if plan["backup"]:
                message += f"; backup: {plan['backup']}"
            results.append(message)
            completed.append(str(target))
    except (InstallError, OSError) as exc:
        done = ", ".join(completed) if completed else "none"
        raise InstallError(f"{exc} (already linked in this run: {done})") from exc
    finally:
        if retired_root is not None and not keep_retired_root:
            shutil.rmtree(retired_root)

    # Check the actual links: Git treats a symlink as a file, so a
    # directory-only ignore rule that matched the old copy may not match it.
    for plan in plans:
        warning = git_warning(Path(plan["target"]), git_path_state(Path(plan["target"])))
        if warning:
            results.append(warning)
    return results


def plan_installation(
    skills_root: Path,
    destination: Path,
    names: list[str],
    *,
    replace: bool = False,
) -> list[dict[str, object]]:
    """Validate every selected skill and target before installing anything."""
    selected, target_root = validate_selection(skills_root, destination, names)

    plans: list[dict[str, object]] = []
    replacements: list[str] = []
    for name in selected:
        source = skills_root / name
        source_signature = tree_signature(source)
        target = target_root / name
        if target.is_symlink():
            raise InstallError(
                f"Refusing symlinked destination: {target}. "
                "Use --link to manage linked installations."
            )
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
                ignore=ignore_generated,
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
        action="append",
        help=(
            "target skills directory (client/provider paths are not assumed); "
            "repeat it to install into several clients' directories, for example "
            "both .agents/skills and .claude/skills"
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="show planned actions without creating files or directories",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help=(
            "update differing copies after making a timestamped backup; with "
            "--link, replace existing copies with links"
        ),
    )
    parser.add_argument(
        "--link",
        action="store_true",
        help=(
            "install relative symlinks to the canonical skills instead of copies "
            "(machine-local; reflects the kit's working tree)"
        ),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list:
        if args.destination is not None or args.dry_run or args.replace or args.link:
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
    resolved = [destination.expanduser().resolve() for destination in args.destination]
    if len(set(resolved)) != len(resolved):
        parser.error("each --destination must be a different directory")
    names = sorted(discover_skills(SKILLS_ROOT)) if args.all else args.skill
    completed: list[Path] = []
    try:
        install = link_skills if args.link else install_skills
        for destination in args.destination:
            for result in install(
                SKILLS_ROOT,
                destination,
                names,
                dry_run=args.dry_run,
                replace=args.replace,
            ):
                print(result)
            completed.append(destination)
    except (InstallError, OSError) as exc:
        print(f"Install failed: {exc}", file=sys.stderr)
        print(
            "Inspect the destination and any reported backup before retrying; "
            "multi-skill filesystem operations may be partially complete.",
            file=sys.stderr,
        )
        if completed:
            print(
                "Destinations already completed (rerunning is safe): "
                + ", ".join(str(path) for path in completed),
                file=sys.stderr,
            )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
