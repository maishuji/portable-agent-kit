"""Checks for the Zed projection of a canonical agent profile."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "zed_install_agent", ROOT / "adapters" / "zed" / "install_agent.py"
)
assert SPEC is not None and SPEC.loader is not None
adapter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(adapter)


class ZedAdapterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.destination = Path(self.temp.name) / "project" / ".agents" / "skills"
        self.target = self.destination / "rust-validation-engineer"

    def test_renders_role_and_mandatory_policy(self) -> None:
        results = adapter.install_agent("rust-validation-engineer", self.destination)
        self.assertEqual(results, [f"Installed {self.target}"])
        skill = (self.target / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("name: rust-validation-engineer", skill)
        self.assertIn("# Role", skill)
        self.assertIn("# Review workflow", skill)
        self.assertIn("An environment/toolchain blocker is not a valid red test", skill)
        self.assertIn("external write", (self.target / "references" / "policy.md").read_text(encoding="utf-8"))

    def test_dry_run_is_non_mutating(self) -> None:
        results = adapter.install_agent(
            "rust-validation-engineer", self.destination, dry_run=True
        )
        self.assertIn("Would install", results[0])
        self.assertFalse(self.destination.exists())

    def test_repeat_install_does_not_overwrite(self) -> None:
        adapter.install_agent("rust-validation-engineer", self.destination)
        self.assertEqual(
            adapter.install_agent("rust-validation-engineer", self.destination),
            [f"Already current: {self.target}"],
        )

    def test_local_edits_need_explicit_replace_and_are_backed_up(self) -> None:
        adapter.install_agent("rust-validation-engineer", self.destination)
        skill = self.target / "SKILL.md"
        skill.write_text(skill.read_text(encoding="utf-8") + "Local edit\n", encoding="utf-8")
        with self.assertRaisesRegex(adapter.InstallError, "different content"):
            adapter.install_agent("rust-validation-engineer", self.destination)
        self.assertIn("Local edit", skill.read_text(encoding="utf-8"))
        preview = adapter.install_agent(
            "rust-validation-engineer", self.destination, dry_run=True, replace=True
        )
        self.assertTrue(any("Would back up" in item for item in preview))
        self.assertIn("Local edit", skill.read_text(encoding="utf-8"))
        adapter.install_agent("rust-validation-engineer", self.destination, replace=True)
        backups = list(self.destination.parent.glob(".skills-skill-backups/*/rust-validation-engineer"))
        self.assertEqual(len(backups), 1)
        self.assertIn("Local edit", (backups[0] / "SKILL.md").read_text(encoding="utf-8"))
        self.assertNotIn("Local edit", skill.read_text(encoding="utf-8"))

    def test_bad_agent_name_is_rejected_before_install(self) -> None:
        with self.assertRaisesRegex(adapter.InstallError, "Invalid agent name"):
            adapter.install_agent("../bad", self.destination)
        self.assertFalse(self.destination.exists())


if __name__ == "__main__":
    unittest.main()
