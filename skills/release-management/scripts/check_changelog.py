#!/usr/bin/env python3
"""Check that a Keep a Changelog-style file is ready for one release.

Usage:
    check_changelog.py VERSION [--file PATH|-] [--print-notes]

Checks, for VERSION (``1.2.3`` or ``v1.2.3``):

- exactly one ``## [VERSION] - YYYY-MM-DD`` heading with a valid date;
- that section has at least one list entry;
- an ``Unreleased`` heading exists and has no list entries (rolled over);
- if the file defines link references, one exists for ``[VERSION]``.

``--print-notes`` prints the section body, for use as hosted release notes
(``gh release create vX.Y.Z --verify-tag --notes-file notes.md``). Notes are
printed only when every check passes. ``--file -`` reads standard input, for
example ``git show vX.Y.Z:CHANGELOG.md``.

Exit status: 0 ready, 1 a check failed, 2 usage or read error. Standard
library only; repositories with another changelog format should not use it.

Limitation: lines inside fenced code blocks are not special, so a ``## ``
heading in a fence ends the section and ``- `` lines in a fence count as entries.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

VERSION_RE = re.compile(r"^v?(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?)$")
HEADING_RE = re.compile(r"^## (?!#)(.*)$")
ENTRY_RE = re.compile(r"^\s*[-*+] \S")
LINK_DEF_RE = re.compile(r"^\[([^\]]+)\]:\s*\S")


def _sections(lines: list[str]) -> list[tuple[str, list[str]]]:
    """Split into (level-2 heading text, body lines); text before the first is dropped."""
    sections: list[tuple[str, list[str]]] = []
    for line in lines:
        match = HEADING_RE.match(line)
        if match:
            sections.append((match.group(1).strip(), []))
        elif sections:
            sections[-1][1].append(line)
    return sections


def _strip_link_defs(body: list[str]) -> list[str]:
    return [line for line in body if not LINK_DEF_RE.match(line)]


def check(text: str, version: str) -> tuple[list[str], str]:
    """Return (problems, notes) for VERSION; notes is empty when problems exist."""
    lines = text.splitlines()
    sections = _sections(lines)
    problems: list[str] = []

    heading_re = re.compile(rf"^\[{re.escape(version)}\](?:\s+-\s+(.*))?$")
    matches = [(h, body) for h, body in sections if heading_re.match(h)]
    notes = ""
    if not matches:
        problems.append(f"missing section '## [{version}] - YYYY-MM-DD'")
    elif len(matches) > 1:
        problems.append(f"section [{version}] appears {len(matches)} times")
    else:
        heading, body = matches[0]
        date_text = (heading_re.match(heading).group(1) or "").strip()  # type: ignore[union-attr]
        try:
            dt.date.fromisoformat(date_text)
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_text):
                raise ValueError
        except ValueError:
            problems.append(f"section [{version}] needs a date as YYYY-MM-DD, got {date_text or 'none'!r}")
        body = _strip_link_defs(body)
        if not any(ENTRY_RE.match(line) for line in body):
            problems.append(f"section [{version}] has no entries")
        notes = "\n".join(body).strip("\n") + "\n"

    unreleased = [body for h, body in sections if re.fullmatch(r"\[?Unreleased\]?", h, re.I)]
    if not unreleased:
        problems.append("missing 'Unreleased' section for the next cycle")
    elif any(ENTRY_RE.match(line) for line in _strip_link_defs(unreleased[0])):
        problems.append("'Unreleased' still has entries; move them into the release section")

    link_names = {m.group(1) for m in map(LINK_DEF_RE.match, lines) if m}
    if link_names and version not in link_names:
        problems.append(f"missing link reference '[{version}]: <url>'")

    return problems, ("" if problems else notes)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("version", help="release version, e.g. 1.2.3 or v1.2.3")
    parser.add_argument("--file", default="CHANGELOG.md", help="changelog path, or - for stdin")
    parser.add_argument("--print-notes", action="store_true", help="print the release section body")
    args = parser.parse_args(argv)

    match = VERSION_RE.match(args.version)
    if not match:
        print(f"error: not a Semantic Version: {args.version!r}", file=sys.stderr)
        return 2
    version = match.group(1)
    try:
        text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"error: cannot read {args.file}: {exc}", file=sys.stderr)
        return 2

    problems, notes = check(text, version)
    if problems:
        for problem in problems:
            print(f"changelog not ready for {version}: {problem}", file=sys.stderr)
        return 1
    if args.print_notes:
        sys.stdout.write(notes)
    else:
        print(f"changelog ready for {version}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
