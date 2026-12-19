"""Checks for the release-management changelog gate."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "release-management" / "scripts" / "check_changelog.py"
SPEC = importlib.util.spec_from_file_location("check_changelog", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)

READY = """# Changelog

## Unreleased

## [1.2.0] - 2026-12-01

### Added

- Added a feature.

## [1.1.0] - 2026-11-01

- Older entry.

[Unreleased]: https://example.test/compare/v1.2.0...HEAD
[1.2.0]: https://example.test/releases/tag/v1.2.0
[1.1.0]: https://example.test/releases/tag/v1.1.0
"""


class CheckChangelogTests(unittest.TestCase):
    def problems(self, text: str, version: str = "1.2.0") -> list[str]:
        return checker.check(text, version)[0]

    def test_ready_changelog_passes_and_returns_notes(self) -> None:
        problems, notes = checker.check(READY, "1.2.0")
        self.assertEqual(problems, [])
        self.assertEqual(notes, "### Added\n\n- Added a feature.\n")
        self.assertNotIn("1.1.0", notes)

    def test_missing_section_is_reported(self) -> None:
        self.assertIn("missing section", self.problems(READY, "1.3.0")[0])

    def test_entries_left_in_unreleased_fail(self) -> None:
        text = READY.replace("## Unreleased\n", "## Unreleased\n\n- Not rolled over.\n")
        self.assertTrue(any("'Unreleased' still has entries" in p for p in self.problems(text)))

    def test_missing_unreleased_fails(self) -> None:
        text = READY.replace("## Unreleased\n\n", "")
        self.assertTrue(any("missing 'Unreleased'" in p for p in self.problems(text)))

    def test_empty_section_fails(self) -> None:
        text = READY.replace("### Added\n\n- Added a feature.\n", "")
        self.assertTrue(any("has no entries" in p for p in self.problems(text)))

    def test_bad_or_missing_date_fails(self) -> None:
        for heading in ("## [1.2.0]", "## [1.2.0] - 2026-13-01", "## [1.2.0] - soon"):
            text = READY.replace("## [1.2.0] - 2026-12-01", heading)
            self.assertTrue(any("needs a date" in p for p in self.problems(text)), heading)

    def test_duplicate_section_fails(self) -> None:
        text = READY.replace("## [1.1.0] - 2026-11-01", "## [1.2.0] - 2026-11-01")
        self.assertTrue(any("appears 2 times" in p for p in self.problems(text)))

    def test_missing_link_only_when_links_are_used(self) -> None:
        text = READY.replace("[1.2.0]: https://example.test/releases/tag/v1.2.0\n", "")
        self.assertTrue(any("link reference" in p for p in self.problems(text)))
        no_links = "\n".join(l for l in READY.splitlines() if not l.startswith("[")) + "\n"
        self.assertEqual(self.problems(no_links), [])

    def test_prerelease_and_bracketed_unreleased(self) -> None:
        text = READY.replace("1.2.0", "2.0.0-rc.1").replace("## Unreleased", "## [Unreleased]")
        self.assertEqual(self.problems(text, "2.0.0-rc.1"), [])

    def test_crlf_and_build_metadata(self) -> None:
        self.assertEqual(self.problems(READY.replace("\n", "\r\n")), [])
        text = READY.replace("1.2.0", "1.2.0+build.5")
        self.assertEqual(self.problems(text, "1.2.0+build.5"), [])

    def run_cli(self, *args: str, stdin: str = READY) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args], input=stdin,
            capture_output=True, text=True,
        )

    def test_cli_print_notes_from_stdin_with_v_prefix(self) -> None:
        result = self.run_cli("v1.2.0", "--file", "-", "--print-notes")
        self.assertEqual(result.returncode, 0)
        self.assertIn("- Added a feature.", result.stdout)

    def test_cli_failure_prints_nothing_on_stdout(self) -> None:
        result = self.run_cli("1.3.0", "--file", "-", "--print-notes")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("missing section", result.stderr)

    def test_cli_success_without_notes_prints_to_stderr_only(self) -> None:
        result = self.run_cli("1.2.0", "--file", "-")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("ready for 1.2.0", result.stderr)

    def test_cli_usage_errors(self) -> None:
        self.assertEqual(self.run_cli("1.2", "--file", "-").returncode, 2)
        self.assertEqual(self.run_cli("1.2.0", "--file", "/nonexistent/CHANGELOG.md").returncode, 2)


if __name__ == "__main__":
    unittest.main()
