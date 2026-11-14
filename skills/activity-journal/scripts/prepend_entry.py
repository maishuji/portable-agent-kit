"""Prepend a literal activity entry to an explicitly scoped Markdown journal."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from datetime import datetime, timezone

MARKER = b"<!-- activity-journal:entries -->\n"
HEADER = b"# Activity journal\n\nNewest captures first. Summaries, not a complete transcript.\n\n" + MARKER
FIELDS = ("request", "decisions", "actions", "validation", "next")


def render(entry: dict) -> bytes:
    """Validate and render user content as literal indented Markdown text."""
    for field in ("id", "title", *FIELDS):
        if not isinstance(entry.get(field), str) or not entry[field].strip():
            raise ValueError(f"nonempty string required: {field}")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", entry["id"]):
        raise ValueError("invalid entry ID")
    if any(char in entry["title"] for char in "\r\n"):
        raise ValueError("title must be a single line")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    # Escape heading punctuation; all body prose is indented as literal text.
    title = re.sub(r"([\\`*_{}\[\]<>#!|])", r"\\\1", entry["title"])
    text = f"\n## {now} — {title}\n\n<!-- entry:{entry['id']} -->\n"
    for field in FIELDS:
        text += f"\n**{field.capitalize()}:**\n\n"
        text += "\n".join("    " + line for line in entry[field].splitlines()) + "\n"
    return (text + "\n---\n").encode("utf-8")


def capture(root: Path, relative: str, entry: dict, dry_run: bool = False) -> str:
    """Insert once, preserving existing bytes and refusing unsafe destinations."""
    rendered = render(entry)
    root = root.resolve(strict=True)
    path = Path(relative)
    if path.is_absolute() or not path.parts or ".." in path.parts:
        raise ValueError("journal must be a relative in-repository path")
    target = root / path
    for part in [target, *target.parents]:
        if part == root:
            break
        if part.is_symlink():
            raise ValueError("journal path must not contain symlinks")
    if dry_run:
        return rendered.decode("utf-8")
    target.parent.mkdir(parents=True, exist_ok=True)
    lock = target.with_name(target.name + ".lock")
    with lock.open("xb"):
        try:
            old = target.read_bytes() if target.exists() else None
            content = HEADER if old is None else old
            if content.splitlines(keepends=True).count(MARKER) != 1:
                raise ValueError("existing journal must contain exactly one entries marker")
            identity = f"<!-- entry:{entry['id']} -->".encode()
            if identity in content.splitlines():
                return f"Already recorded: {entry['id']}"
            offset = content.index(MARKER) + len(MARKER)
            updated = content[:offset] + rendered + content[offset:]
            temp = None
            try:
                with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as file:
                    temp = Path(file.name)
                    file.write(updated)
                    file.flush()
                    os.fsync(file.fileno())
                current = target.read_bytes() if target.exists() else None
                if current != old:
                    raise ValueError("journal changed during capture; retry after review")
                os.replace(temp, target)
            finally:
                if temp is not None:
                    temp.unlink(missing_ok=True)
            return f"Recorded {entry['id']} in {target}"
        finally:
            lock.unlink()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--journal", default="notes/activity.md")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        entry = json.load(sys.stdin)
        if not isinstance(entry, dict):
            raise ValueError("entry must be a JSON object")
        print(capture(args.root, args.journal, entry, args.dry_run))
    except (ValueError, OSError) as exc:
        print(f"Journal not saved: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
