"""Tests for the client-neutral skill installer."""

from __future__ import annotations

import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "install_skills", ROOT / "scripts" / "install_skills.py"
)
assert SPEC is not None and SPEC.loader is not None
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)


VALIDATOR_SPEC = importlib.util.spec_from_file_location(
    "validate_repository", ROOT / "scripts" / "validate_repository.py"
)
assert VALIDATOR_SPEC is not None and VALIDATOR_SPEC.loader is not None
validator = importlib.util.module_from_spec(VALIDATOR_SPEC)
VALIDATOR_SPEC.loader.exec_module(validator)


def make_skill(root: Path, name: str = "sample-skill") -> Path:
    skill = root / name
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: Sample installer skill.\n---\n\n"
        "# Sample\n",
        encoding="utf-8",
    )
    (skill / "references").mkdir()
    (skill / "references" / "guide.md").write_text(
        "Nested content is part of the installation.\n", encoding="utf-8"
    )
    return skill


class InstallerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "canonical"
        self.source.mkdir()
        self.skill = make_skill(self.source)
        self.destination = self.root / "arbitrary-client" / "skills"

    def test_installs_complete_skill_to_arbitrary_destination(self) -> None:
        results = installer.install_skills(
            self.source, self.destination, ["sample-skill"]
        )
        self.assertEqual(results, [f"Installed {self.destination / 'sample-skill'}"])
        self.assertEqual(
            (self.destination / "sample-skill" / "SKILL.md").read_bytes(),
            (self.skill / "SKILL.md").read_bytes(),
        )
        self.assertEqual(
            (self.destination / "sample-skill" / "references" / "guide.md").read_text(
                encoding="utf-8"
            ),
            "Nested content is part of the installation.\n",
        )

    def test_dry_run_does_not_create_destination(self) -> None:
        results = installer.install_skills(
            self.source, self.destination, ["sample-skill"], dry_run=True
        )
        self.assertIn("Would install", results[0])
        self.assertFalse(self.destination.exists())

    def test_repeat_install_is_idempotent(self) -> None:
        installer.install_skills(self.source, self.destination, ["sample-skill"])
        target = self.destination / "sample-skill"
        before = (target / "SKILL.md").stat().st_mtime_ns

        results = installer.install_skills(
            self.source, self.destination, ["sample-skill"]
        )

        self.assertEqual(results, [f"Already current: {target}"])
        self.assertEqual((target / "SKILL.md").stat().st_mtime_ns, before)

    def test_modified_destination_is_refused_without_replacement(self) -> None:
        target = self.destination / "sample-skill"
        target.parent.mkdir(parents=True)
        make_skill(target.parent)
        original = (target / "SKILL.md").read_text(encoding="utf-8")
        (target / "SKILL.md").write_text(original + "Local edit.\n", encoding="utf-8")

        with self.assertRaisesRegex(installer.InstallError, "different content"):
            installer.install_skills(self.source, self.destination, ["sample-skill"])

        self.assertIn("Local edit", (target / "SKILL.md").read_text(encoding="utf-8"))

    def test_dry_run_replace_previews_backup_without_writing(self) -> None:
        target = self.destination / "sample-skill"
        target.parent.mkdir(parents=True)
        make_skill(target.parent)
        (target / "SKILL.md").write_text("Local edits to preserve.\n", encoding="utf-8")

        results = installer.install_skills(
            self.source,
            self.destination,
            ["sample-skill"],
            dry_run=True,
            replace=True,
        )

        self.assertTrue(any("Would back up" in result for result in results))
        self.assertIn(
            "Local edits to preserve.",
            (target / "SKILL.md").read_text(encoding="utf-8"),
        )
        self.assertNotEqual(
            (target / "SKILL.md").read_bytes(), (self.skill / "SKILL.md").read_bytes()
        )
        self.assertFalse((self.destination.parent / ".skills-skill-backups").exists())

    def test_replace_backs_up_existing_copy(self) -> None:
        target = self.destination / "sample-skill"
        target.parent.mkdir(parents=True)
        make_skill(target.parent)
        (target / "SKILL.md").write_text("Local edits to preserve.\n", encoding="utf-8")

        results = installer.install_skills(
            self.source, self.destination, ["sample-skill"], replace=True
        )

        self.assertIn("backup:", results[0])
        self.assertEqual(
            (target / "SKILL.md").read_bytes(), (self.skill / "SKILL.md").read_bytes()
        )
        backups = list(self.destination.parent.glob(".skills-skill-backups/*/sample-skill"))
        self.assertEqual(len(backups), 1)
        self.assertIn(
            "Local edits to preserve.",
            (backups[0] / "SKILL.md").read_text(encoding="utf-8"),
        )

    def test_all_conflicts_are_found_before_installing_any_skill(self) -> None:
        second = make_skill(self.source, "second-skill")
        target = self.destination / "sample-skill"
        target.parent.mkdir(parents=True)
        make_skill(target.parent)
        (target / "SKILL.md").write_text("Existing local version.\n", encoding="utf-8")

        with self.assertRaises(installer.InstallError):
            installer.install_skills(
                self.source,
                self.destination,
                ["second-skill", "sample-skill"],
            )

        self.assertTrue(second.is_dir())
        self.assertFalse((self.destination / "second-skill").exists())

    def test_unknown_skill_does_not_create_destination(self) -> None:
        with self.assertRaisesRegex(installer.InstallError, "Unknown skill"):
            installer.install_skills(self.source, self.destination, ["missing"])
        self.assertFalse(self.destination.exists())

    def test_validator_rejects_unquoted_colon_followed_by_space(self) -> None:
        metadata_file = self.root / "malformed.md"
        metadata_file.write_text(
            "---\nname: sample-skill\ndescription: changes: establish a baseline\n---\n",
            encoding="utf-8",
        )

        with self.assertRaisesRegex(ValueError, "invalid unquoted YAML scalar"):
            validator.frontmatter(metadata_file)

    def test_installer_rejects_unquoted_colon_followed_by_space(self) -> None:
        (self.skill / "SKILL.md").write_text(
            "---\nname: sample-skill\ndescription: changes: establish a baseline\n---\n",
            encoding="utf-8",
        )

        with self.assertRaisesRegex(
            installer.InstallError, "invalid unquoted YAML scalar"
        ):
            installer.install_skills(self.source, self.destination, ["sample-skill"])
        self.assertFalse(self.destination.exists())

    def test_mismatched_frontmatter_name_is_rejected(self) -> None:
        (self.skill / "SKILL.md").write_text(
            "---\nname: another-name\ndescription: Mismatched.\n---\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(installer.InstallError, "does not match"):
            installer.install_skills(self.source, self.destination, ["sample-skill"])
        self.assertFalse(self.destination.exists())

    def test_symlink_in_source_is_rejected(self) -> None:
        external = self.root / "private.txt"
        external.write_text("Do not copy me.\n", encoding="utf-8")
        try:
            (self.skill / "private.txt").symlink_to(external)
        except (NotImplementedError, OSError):
            self.skipTest("Symlink creation is unavailable")

        with self.assertRaisesRegex(installer.InstallError, "symlink"):
            installer.install_skills(self.source, self.destination, ["sample-skill"])
        self.assertFalse(self.destination.exists())

    def test_symlink_in_existing_copy_is_never_followed_or_replaced(self) -> None:
        target = self.destination / "sample-skill"
        target.parent.mkdir(parents=True)
        make_skill(target.parent)
        external = self.root / "private.txt"
        external.write_text("Do not copy me.\n", encoding="utf-8")
        try:
            (target / "references" / "private.txt").symlink_to(external)
        except (NotImplementedError, OSError):
            self.skipTest("Symlink creation is unavailable")

        with self.assertRaisesRegex(installer.InstallError, "symlink"):
            installer.install_skills(
                self.source, self.destination, ["sample-skill"], replace=True
            )

        self.assertTrue((target / "references" / "private.txt").is_symlink())
        self.assertEqual(external.read_text(encoding="utf-8"), "Do not copy me.\n")

    def test_list_command_uses_canonical_skills_without_client_paths(self) -> None:
        original_root = installer.SKILLS_ROOT
        installer.SKILLS_ROOT = self.source
        self.addCleanup(setattr, installer, "SKILLS_ROOT", original_root)
        output = io.StringIO()
        with redirect_stdout(output):
            result = installer.main(["--list"])

        self.assertEqual(result, 0)
        self.assertIn("sample-skill\tSample installer skill.", output.getvalue())
        self.assertFalse(self.destination.exists())

    def test_destination_inside_canonical_skills_is_rejected(self) -> None:
        nested = self.source / "installed"
        with self.assertRaisesRegex(installer.InstallError, "nested inside"):
            installer.install_skills(self.source, nested, ["sample-skill"])
        self.assertFalse(nested.exists())

    def test_generated_python_caches_are_neither_copied_nor_compared(self) -> None:
        cache = self.skill / "scripts" / "__pycache__"
        cache.mkdir(parents=True)
        (cache / "tool.cpython-311.pyc").write_bytes(b"source cache")

        installer.install_skills(self.source, self.destination, ["sample-skill"])
        target = self.destination / "sample-skill"
        self.assertFalse((target / "scripts" / "__pycache__").exists())

        (target / "scripts" / "__pycache__").mkdir()
        (target / "scripts" / "__pycache__" / "tool.cpython-311.pyc").write_bytes(
            b"different local cache"
        )
        results = installer.install_skills(
            self.source, self.destination, ["sample-skill"]
        )
        self.assertEqual(results, [f"Already current: {target}"])


if __name__ == "__main__":
    unittest.main()
