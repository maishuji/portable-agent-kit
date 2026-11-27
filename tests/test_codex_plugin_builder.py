"""Codex plugin builds bundle complete canonical skill trees safely."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "adapters/codex/build_plugin.py"
SPEC = importlib.util.spec_from_file_location("codex_plugin_builder", SCRIPT)
assert SPEC and SPEC.loader
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)


class PluginBuilderTests(unittest.TestCase):
    def test_manifest_semver_and_reject_invalid_versions(self):
        self.assertEqual(builder.manifest("0.3.0")['version'], "0.3.0")
        for version in ("latest", "01.2.3", "1.2", "1.2.3-"):
            with self.subTest(version=version), self.assertRaises(builder.BuildError):
                builder.manifest(version)

    def test_build_contains_full_selected_skill_and_manifest(self):
        with tempfile.TemporaryDirectory(prefix="plugin with spaces ") as directory:
            target = Path(directory) / "output"
            result = builder.build_plugin(
                ROOT / "skills", target, "0.3.0", ["activity-journal"]
            )
            self.assertTrue(result[0].startswith("Built "))
            self.assertTrue((target / "skills/activity-journal/SKILL.md").is_file())
            self.assertTrue((target / "skills/activity-journal/scripts/prepend_entry.py").is_file())
            manifest = json.loads((target / "plugin.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["name"], "portable-agent-kit")
            self.assertEqual(manifest["version"], "0.3.0")
            self.assertFalse((target / "hooks").exists())

    def test_dry_run_is_read_only_and_destination_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "new"
            output = builder.build_plugin(ROOT / "skills", target, "0.3.0", dry_run=True)
            self.assertIn("No hooks or MCP servers", output[2])
            self.assertFalse(target.exists())
            target.mkdir()
            sentinel = target / "keep.txt"
            sentinel.write_text("owner data", encoding="utf-8")
            with self.assertRaises(builder.BuildError):
                builder.build_plugin(ROOT / "skills", target, "0.3.0")
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "owner data")

    def test_rejects_symlinks_inside_canonical_skill_trees(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            skills = root / "skills"
            skill = skills / "sample"
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text(
                "---\nname: sample\ndescription: Sample skill.\n---\n", encoding="utf-8"
            )
            outside = root / "outside.txt"
            outside.write_text("must not be packaged", encoding="utf-8")
            (skill / "outside.txt").symlink_to(outside)
            with self.assertRaises(builder.BuildError):
                builder.selected_skills(skills, None)

    def test_rejects_unknown_duplicate_and_source_nested_destinations(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(builder.BuildError):
                builder.selected_skills(ROOT / "skills", ["missing"])
            with self.assertRaises(builder.BuildError):
                builder.selected_skills(ROOT / "skills", ["git-workflow", "git-workflow"])
            with self.assertRaises(builder.BuildError):
                builder.build_plugin(ROOT / "skills", ROOT / "skills/output", "0.3.0")


if __name__ == "__main__":
    unittest.main()
