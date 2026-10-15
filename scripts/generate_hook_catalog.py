#!/usr/bin/env python3
"""Generate or verify the factual hook catalog from canonical definitions."""

from __future__ import annotations

import argparse
import sys

from hook_registry import CATALOG_PATH, HookDefinitionError, discover_hooks, render_catalog


def main(argv: list[str] | None = None) -> int:
    """Render deterministically, writing only when explicitly requested."""
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="fail when the catalog is stale")
    mode.add_argument("--dry-run", action="store_true", help="print generated content without writing")
    args = parser.parse_args(argv)
    try:
        rendered = render_catalog(discover_hooks())
        if args.dry_run:
            print(rendered, end="")
            return 0
        if args.check:
            try:
                current = CATALOG_PATH.read_text(encoding="utf-8")
            except OSError as exc:
                print(f"Hook catalog check failed: {exc}", file=sys.stderr)
                return 1
            if current != rendered:
                print(
                    f"Hook catalog is stale: run {sys.executable} scripts/generate_hook_catalog.py",
                    file=sys.stderr,
                )
                return 1
            print("Hook catalog is current.")
            return 0
        CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CATALOG_PATH.write_text(rendered, encoding="utf-8")
        print(f"Generated {CATALOG_PATH}")
        return 0
    except (HookDefinitionError, OSError) as exc:
        print(f"Hook catalog generation failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
