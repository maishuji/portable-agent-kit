"""Tests for the client-neutral skill installer."""

from __future__ import annotations

import importlib.util
import io
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock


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

    def test_repeated_destination_installs_into_each_directory(self) -> None:
        original_root = installer.SKILLS_ROOT
        installer.SKILLS_ROOT = self.source
        self.addCleanup(setattr, installer, "SKILLS_ROOT", original_root)
        agents = self.root / "project" / ".agents" / "skills"
        claude = self.root / "project" / ".claude" / "skills"
        with redirect_stdout(io.StringIO()):
            result = installer.main(
                ["--skill", "sample-skill", "--destination", str(agents),
                 "--destination", str(claude)]
            )
        self.assertEqual(result, 0)
        for destination in (agents, claude):
            self.assertTrue((destination / "sample-skill" / "SKILL.md").is_file())

    def test_failure_in_a_later_destination_reports_completed_ones(self) -> None:
        original_root = installer.SKILLS_ROOT
        installer.SKILLS_ROOT = self.source
        self.addCleanup(setattr, installer, "SKILLS_ROOT", original_root)
        first = self.root / "first"
        second = self.root / "second"
        (second / "sample-skill").mkdir(parents=True)
        (second / "sample-skill" / "SKILL.md").write_text("conflict\n", encoding="utf-8")
        errors = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(errors):
            result = installer.main(
                ["--skill", "sample-skill", "--destination", str(first),
                 "--destination", str(second)]
            )
        self.assertEqual(result, 2)
        self.assertTrue((first / "sample-skill" / "SKILL.md").is_file())
        self.assertIn(f"Destinations already completed (rerunning is safe): {first}", errors.getvalue())

    def test_symlinked_duplicate_destination_is_rejected(self) -> None:
        self.destination.mkdir(parents=True)
        alias = self.root / "alias"
        try:
            alias.symlink_to(self.destination, target_is_directory=True)
        except (NotImplementedError, OSError):
            self.skipTest("Symlink creation is unavailable")
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            installer.main(
                ["--skill", "sample-skill", "--destination", str(self.destination),
                 "--destination", str(alias)]
            )
        self.assertEqual(list(self.destination.iterdir()), [])

    def test_duplicate_destination_is_rejected(self) -> None:
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            installer.main(
                ["--skill", "sample-skill", "--destination", str(self.destination),
                 "--destination", str(self.destination / ".." / "skills")]
            )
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


class GeneratedCacheTests(unittest.TestCase):
    def test_directory_named_like_a_cache_file_is_installed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            skill = make_skill(root / "canonical")
            (skill / "data.pyc").mkdir()
            (skill / "data.pyc" / "notes.md").write_text("Real content.\n", encoding="utf-8")
            destination = root / "skills"

            installer.install_skills(root / "canonical", destination, ["sample-skill"])

            self.assertTrue((destination / "sample-skill" / "data.pyc" / "notes.md").is_file())


class LinkInstallerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "kit" / "skills"
        self.source.mkdir(parents=True)
        self.skill = make_skill(self.source)
        self.destination = self.root / "project" / ".agents" / "skills"
        self.target = self.destination / "sample-skill"
        probe = self.root / "probe"
        try:
            probe.symlink_to(self.source, target_is_directory=True)
        except (NotImplementedError, OSError):
            self.skipTest("Symlink creation is unavailable")
        probe.unlink()

    def test_creates_relative_link_and_is_idempotent(self) -> None:
        results = installer.link_skills(self.source, self.destination, ["sample-skill"])

        self.assertTrue(self.target.is_symlink())
        self.assertFalse(Path(self.target.readlink()).is_absolute())
        self.assertEqual(self.target.resolve(), self.skill.resolve())
        self.assertTrue(results[-1].startswith(f"Linked {self.target}"))
        self.assertEqual(
            installer.link_skills(self.source, self.destination, ["sample-skill"]),
            [f"Already linked: {self.target}"],
        )

    def test_link_reflects_later_canonical_edits(self) -> None:
        installer.link_skills(self.source, self.destination, ["sample-skill"])
        (self.skill / "references" / "guide.md").write_text("Updated.\n", encoding="utf-8")

        self.assertEqual(
            (self.target / "references" / "guide.md").read_text(encoding="utf-8"),
            "Updated.\n",
        )

    def test_dry_run_does_not_create_link(self) -> None:
        results = installer.link_skills(
            self.source, self.destination, ["sample-skill"], dry_run=True
        )
        self.assertIn("Would link", results[-1])
        self.assertFalse(self.destination.exists())

    def test_existing_copy_requires_replace(self) -> None:
        installer.install_skills(self.source, self.destination, ["sample-skill"])

        with self.assertRaisesRegex(installer.InstallError, "--replace"):
            installer.link_skills(self.source, self.destination, ["sample-skill"])
        self.assertFalse(self.target.is_symlink())

    def test_identical_copy_is_replaced_without_backup(self) -> None:
        installer.install_skills(self.source, self.destination, ["sample-skill"])

        results = installer.link_skills(
            self.source, self.destination, ["sample-skill"], replace=True
        )

        self.assertTrue(self.target.is_symlink())
        self.assertNotIn("backup:", results[-1])
        self.assertFalse((self.destination.parent / ".skills-skill-backups").exists())
        self.assertEqual(sorted(p.name for p in self.destination.iterdir()), ["sample-skill"])

    def test_differing_copy_is_backed_up_before_linking(self) -> None:
        installer.install_skills(self.source, self.destination, ["sample-skill"])
        (self.target / "SKILL.md").write_text("Local edits to preserve.\n", encoding="utf-8")

        results = installer.link_skills(
            self.source, self.destination, ["sample-skill"], replace=True
        )

        self.assertIn("backup:", results[-1])
        self.assertTrue(self.target.is_symlink())
        backups = list(self.destination.parent.glob(".skills-skill-backups/*/sample-skill"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(
            (backups[0] / "SKILL.md").read_text(encoding="utf-8"),
            "Local edits to preserve.\n",
        )
        self.assertIn("name: sample-skill", (self.skill / "SKILL.md").read_text(encoding="utf-8"))

    def test_symlink_to_another_location_is_refused(self) -> None:
        elsewhere = make_skill(self.root / "other")
        self.destination.mkdir(parents=True)
        self.target.symlink_to(elsewhere, target_is_directory=True)

        with self.assertRaisesRegex(installer.InstallError, "points elsewhere"):
            installer.link_skills(
                self.source, self.destination, ["sample-skill"], replace=True
            )
        self.assertEqual(self.target.resolve(), elsewhere.resolve())

    def test_copy_mode_still_refuses_a_linked_destination(self) -> None:
        installer.link_skills(self.source, self.destination, ["sample-skill"])

        with self.assertRaisesRegex(installer.InstallError, "--link"):
            installer.install_skills(
                self.source, self.destination, ["sample-skill"], replace=True
            )
        self.assertTrue(self.target.is_symlink())

    def _git(self, *args: str) -> None:
        subprocess.run(
            ["git", "-C", str(self.root / "project"), *args],
            check=True,
            capture_output=True,
        )

    def test_git_tracked_copy_is_never_replaced_by_a_link(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("Git is unavailable")
        installer.install_skills(self.source, self.destination, ["sample-skill"])
        self._git("init", "-q")
        self._git("add", "-f", ".agents/skills/sample-skill/SKILL.md")

        with self.assertRaisesRegex(installer.InstallError, "Git-tracked"):
            installer.link_skills(
                self.source, self.destination, ["sample-skill"], replace=True
            )
        self.assertFalse(self.target.is_symlink())

    def test_unignored_git_destination_produces_a_warning(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("Git is unavailable")
        (self.root / "project").mkdir()
        self._git("init", "-q")
        # Neutralize global excludes so the result does not depend on the machine.
        self._git("config", "core.excludesFile", "/dev/null")

        results = installer.link_skills(self.source, self.destination, ["sample-skill"])

        self.assertTrue(any(r.startswith("Warning:") for r in results))
        self.assertTrue(self.target.is_symlink())

    def _init_repo(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("Git is unavailable")
        (self.root / "project").mkdir(exist_ok=True)
        self._git("init", "-q")
        self._git("config", "core.excludesFile", "/dev/null")

    def test_directory_only_ignore_rule_still_warns_after_linking(self) -> None:
        self._init_repo()
        (self.root / "project" / ".gitignore").write_text(
            ".agents/skills/*/\n", encoding="utf-8"
        )
        installer.install_skills(self.source, self.destination, ["sample-skill"])

        results = installer.link_skills(
            self.source, self.destination, ["sample-skill"], replace=True
        )

        self.assertTrue(self.target.is_symlink())
        self.assertTrue(any(r.startswith("Warning:") for r in results))

    def test_ignored_destination_produces_no_warning(self) -> None:
        self._init_repo()
        (self.root / "project" / ".gitignore").write_text(".agents/\n", encoding="utf-8")

        results = installer.link_skills(self.source, self.destination, ["sample-skill"])

        self.assertFalse(any(r.startswith("Warning:") for r in results))

    def test_missing_git_does_not_block_linking(self) -> None:
        with mock.patch.object(installer.shutil, "which", return_value=None):
            installer.link_skills(self.source, self.destination, ["sample-skill"])
        self.assertTrue(self.target.is_symlink())

    def test_dry_run_conversion_changes_nothing(self) -> None:
        installer.install_skills(self.source, self.destination, ["sample-skill"])
        (self.target / "SKILL.md").write_text("Local edits.\n", encoding="utf-8")

        results = installer.link_skills(
            self.source, self.destination, ["sample-skill"], dry_run=True, replace=True
        )

        self.assertTrue(any("Would back up" in r for r in results))
        self.assertFalse(self.target.is_symlink())
        self.assertEqual((self.target / "SKILL.md").read_text(encoding="utf-8"), "Local edits.\n")
        self.assertFalse((self.destination.parent / ".skills-skill-backups").exists())

    def test_copy_differing_only_in_caches_converts_without_backup(self) -> None:
        installer.install_skills(self.source, self.destination, ["sample-skill"])
        (self.target / "__pycache__").mkdir()
        (self.target / "__pycache__" / "x.cpython-311.pyc").write_bytes(b"cache")

        results = installer.link_skills(
            self.source, self.destination, ["sample-skill"], replace=True
        )

        self.assertNotIn("backup:", results[0])
        self.assertTrue(self.target.is_symlink())

    def _assert_copy_restored_after(self, error: BaseException) -> None:
        installer.install_skills(self.source, self.destination, ["sample-skill"])
        with mock.patch.object(installer.os, "symlink", side_effect=error):
            with self.assertRaises(type(error)):
                installer.link_skills(
                    self.source, self.destination, ["sample-skill"], replace=True
                )
        self.assertFalse(self.target.is_symlink())
        self.assertTrue((self.target / "SKILL.md").is_file())

    def test_failed_symlink_restores_the_copy(self) -> None:
        self._assert_copy_restored_after(installer.InstallError("boom"))

    def test_interrupt_during_conversion_restores_the_copy(self) -> None:
        self._assert_copy_restored_after(KeyboardInterrupt())

    def test_partial_failure_reports_completed_links(self) -> None:
        make_skill(self.source, "second-skill")
        real_symlink = installer.os.symlink
        calls = []

        def fail_second(*args: object, **kwargs: object) -> None:
            calls.append(args)
            if len(calls) == 2:
                raise OSError("simulated failure")
            real_symlink(*args, **kwargs)

        with mock.patch.object(installer.os, "symlink", side_effect=fail_second):
            with self.assertRaisesRegex(installer.InstallError, "already linked in this run: .*sample-skill"):
                installer.link_skills(
                    self.source, self.destination, ["sample-skill", "second-skill"]
                )
        self.assertTrue(self.target.is_symlink())
        self.assertFalse((self.destination / "second-skill").exists())

    def test_failed_restore_keeps_the_previous_copy(self) -> None:
        installer.install_skills(self.source, self.destination, ["sample-skill"])
        real_replace = installer.os.replace
        calls = []

        def fail_restore(src: object, dst: object) -> None:
            calls.append((src, dst))
            if len(calls) == 2:
                raise OSError("restore failed")
            real_replace(src, dst)

        with mock.patch.object(installer.os, "symlink", side_effect=OSError("no link")), \
                mock.patch.object(installer.os, "replace", side_effect=fail_restore):
            with self.assertRaisesRegex(installer.InstallError, "previous copy is kept at"):
                installer.link_skills(
                    self.source, self.destination, ["sample-skill"], replace=True
                )
        kept = Path(calls[0][1])
        self.assertTrue((kept / "SKILL.md").is_file())

    def test_rollback_never_removes_a_link_it_did_not_create(self) -> None:
        elsewhere = make_skill(self.root / "other")
        real_symlink = installer.os.symlink

        def foreign_link(*args: object, **kwargs: object) -> None:
            real_symlink(elsewhere, self.target, target_is_directory=True)
            raise FileExistsError("appeared concurrently")

        with mock.patch.object(installer.os, "symlink", side_effect=foreign_link):
            with self.assertRaises(installer.InstallError):
                installer.link_skills(self.source, self.destination, ["sample-skill"])
        self.assertEqual(self.target.resolve(), elsewhere.resolve())

    def test_tracked_existing_link_produces_a_warning(self) -> None:
        self._init_repo()
        installer.link_skills(self.source, self.destination, ["sample-skill"])
        self._git("add", "-f", ".agents/skills/sample-skill")

        results = installer.link_skills(self.source, self.destination, ["sample-skill"])

        self.assertTrue(any("tracked by Git" in r for r in results))

    def test_broken_repository_is_reported_as_unknown(self) -> None:
        self._init_repo()
        (self.root / "project" / ".git" / "HEAD").write_text("garbage\n", encoding="utf-8")

        results = installer.link_skills(self.source, self.destination, ["sample-skill"])

        self.assertTrue(any("could not check" in r for r in results))

    def test_list_cannot_be_combined_with_link(self) -> None:
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            installer.main(["--list", "--link"])

    def test_cli_link_option_uses_link_mode(self) -> None:
        original_root = installer.SKILLS_ROOT
        installer.SKILLS_ROOT = self.source
        self.addCleanup(setattr, installer, "SKILLS_ROOT", original_root)
        output = io.StringIO()
        with redirect_stdout(output):
            result = installer.main(
                ["--skill", "sample-skill", "--destination", str(self.destination), "--link"]
            )

        self.assertEqual(result, 0)
        self.assertTrue(self.target.is_symlink())


if __name__ == "__main__":
    unittest.main()
