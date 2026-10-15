"""Lint selection, execution safety and native hook lifecycle tests."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


dispatcher = load("lint_dispatcher", ROOT / "hooks/scripts/lint_dispatcher.py")
unit_dispatcher = load("unit_test_dispatcher", ROOT / "hooks/scripts/unit_test_dispatcher.py")
installer = load("install_hooks", ROOT / "scripts/install_hooks.py")


class LintTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="lint project ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def put(self, name, text):
        path = self.root / name
        path.write_text(text, encoding="utf-8")

    def test_override_precedes_tasks_and_scripts(self):
        self.put(".ai-hooks.json", json.dumps({"lint": {"command": ["echo", "hello world"], "timeout": 15}}))
        self.put("Makefile", "lint:\n\ttrue\n")
        self.assertEqual(dispatcher.select_command(self.root)[:2], (["echo", "hello world"], 15))

    def test_malformed_override_is_error(self):
        self.put(".ai-hooks.json", '{"lint":{"command":"make lint"}}')
        with self.assertRaises(dispatcher.LintConfigError):
            dispatcher.select_command(self.root)

    def test_top_level_task_precedes_package(self):
        self.put("Makefile", "other:\n\ttrue\nlint: # yes\n\ttrue\n")
        self.put("package.json", '{"scripts":{"lint":"eslint ."}}')
        self.assertEqual(dispatcher.select_command(self.root)[0], ["make", "lint"])

    def test_multiple_task_runners_have_deterministic_precedence(self):
        self.put("Makefile", "lint:\n\ttrue\n")
        self.put("Taskfile.yml", "version: '3'\ntasks:\n  lint:\n    cmds: [true]\n")
        self.put("justfile", "lint:\n    echo ok\n")
        self.assertEqual(dispatcher.select_command(self.root)[0], ["just", "lint"])
        (self.root / "justfile").unlink()
        self.assertEqual(dispatcher.select_command(self.root)[0], ["task", "lint"])

    def test_unit_tests_use_explicit_test_configuration(self):
        self.put("package.json", '{"scripts":{"test":"pytest -q"}}')
        self.assertEqual(unit_dispatcher.project_dispatcher.select_command(self.root, "unit_tests")[0], ["npm", "run", "test"])
        (self.root / "package.json").unlink()
        self.put("pyproject.toml", "[tool.pytest.ini_options]\ntestpaths = ['tests']\n")
        with patch.object(unit_dispatcher.project_dispatcher.shutil, "which", return_value="/usr/bin/uv"):
            self.put("uv.lock", "lock-version = '1'\n")
            self.assertEqual(unit_dispatcher.project_dispatcher.select_command(self.root, "unit_tests")[0], ["uv", "run", "--no-sync", "pytest"])

    def test_unit_tests_do_not_infer_from_bare_python_manifest(self):
        self.put("pyproject.toml", "[project]\nname='example'\n")
        self.assertIsNone(unit_dispatcher.project_dispatcher.select_command(self.root, "unit_tests"))

    def test_no_false_positive_or_config(self):
        self.put("Makefile", "other:\n\ttrue\n")
        self.put("package.json", '{"scripts":{"test":"true"}}')
        self.put("pyproject.toml", "[project]\nname='example'\n")
        self.assertIsNone(dispatcher.select_command(self.root))
        self.assertEqual(dispatcher.main(["--project-root", str(self.root)]), 0)

    def test_package_manager_and_ruff(self):
        self.put("package.json", '{"packageManager":"pnpm@9.0.0","scripts":{"lint":"eslint ."}}')
        self.assertEqual(dispatcher.select_command(self.root)[0], ["pnpm", "run", "lint"])
        (self.root / "package.json").unlink()
        self.put("ruff.toml", "line-length = 100\n")
        with patch.object(dispatcher.shutil, "which", return_value="/usr/bin/ruff"):
            self.assertEqual(dispatcher.select_command(self.root)[0], ["ruff", "check", "."])

    def test_dry_run_and_trust_do_not_execute(self):
        self.put("Makefile", "lint:\n\ttrue\n")
        with patch.object(dispatcher.subprocess, "run") as run:
            self.assertEqual(dispatcher.main(["--project-root", str(self.root), "--dry-run"]), 0)
            self.assertEqual(dispatcher.main(["--project-root", str(self.root)]), 2)
            run.assert_not_called()

    def test_run_exit_missing_and_timeout(self):
        self.put("Makefile", "lint:\n\ttrue\n")
        args = ["--project-root", str(self.root), "--allow-project-commands"]
        with patch.object(dispatcher.subprocess, "run") as run:
            run.return_value.returncode = 3
            self.assertEqual(dispatcher.main(args), 3)
            self.assertEqual(run.call_args.kwargs["cwd"], self.root)
            self.assertIs(run.call_args.kwargs["shell"], False)
            run.side_effect = FileNotFoundError("make")
            self.assertEqual(dispatcher.main(args), 2)
            run.side_effect = dispatcher.subprocess.TimeoutExpired(["make", "lint"], 120)
            self.assertEqual(dispatcher.main(args), 2)


class InstallerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="hook project ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / ".claude").mkdir()
        self.settings = self.root / ".claude/settings.json"
        self.original = {"permissions": {"allow": ["Read"]}, "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "echo user"}]}]}}
        self.settings.write_text(json.dumps(self.original), encoding="utf-8")

    def test_install_repeat_uninstall_preserves_user_settings(self):
        self.assertIn("Would install", installer.install(self.root, provider="claude", dry_run=True)[0])
        self.assertFalse((self.root / ".claude/hooks").exists())
        with self.assertRaises(installer.HookError):
            installer.install(self.root, provider="claude")
        installer.install(self.root, provider="claude", trust=True)
        self.assertIn("Already installed", installer.install(self.root, provider="claude", trust=True)[0])
        settings = json.loads(self.settings.read_text())
        self.assertEqual(len(settings["hooks"]["Stop"]), 2)
        command = settings["hooks"]["Stop"][-1]["hooks"][0]["command"]
        self.assertIn("'", command)  # Space-containing project paths are shell-quoted.
        self.assertIn(str(self.root), command)
        self.assertIn("|| printf", command)
        self.assertEqual(settings["permissions"], self.original["permissions"])
        installer.install(self.root, provider="claude", uninstall=True)
        self.assertEqual(json.loads(self.settings.read_text()), self.original)

    def test_symlinked_hooks_parent_is_refused(self):
        outside = self.root / "outside"
        outside.mkdir()
        (self.root / ".claude/hooks").symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(installer.HookError, "symlinked"):
            installer.install(self.root, provider="claude", trust=True)
        self.assertEqual(list(outside.iterdir()), [])

    def test_install_all_and_remove_only_unit_tests(self):
        installer.install(self.root, provider="claude", hooks=["all"], trust=True)
        settings = json.loads(self.settings.read_text())
        self.assertEqual(len(settings["hooks"]["Stop"]), 3)
        managed = self.root / ".claude/hooks/portable-agent-kit"
        self.assertTrue((managed / "lint_dispatcher.py").is_file())
        self.assertTrue((managed / "unit_test_dispatcher.py").is_file())
        installer.install(self.root, provider="claude", hooks=["unit-tests"], uninstall=True)
        settings = json.loads(self.settings.read_text())
        self.assertEqual(len(settings["hooks"]["Stop"]), 2)
        self.assertTrue((managed / "lint_dispatcher.py").is_file())
        self.assertFalse((managed / "unit_test_dispatcher.py").exists())
        self.assertTrue((managed / "project_dispatcher.py").is_file())

    def test_list_and_describe_are_definition_driven_and_do_not_install(self):
        stdout = io.StringIO()
        with patch.object(installer, "install") as install:
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(installer.main(["--list-hooks", "--format", "json"]), 0)
            install.assert_not_called()
        listed = json.loads(stdout.getvalue())
        self.assertEqual(
            [item["name"] for item in listed], list(installer.discover_hooks())
        )
        self.assertTrue(all(item["execution"]["ai_policy"] == "forbidden" for item in listed))

        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(installer.main(["--describe", "project-lint"]), 0)
        self.assertIn("Canonical ID: project-lint", stdout.getvalue())
        self.assertIn("AI policy: forbidden", stdout.getvalue())

    def test_conflicting_managed_hook_refused_and_unsupported_provider(self):
        with self.assertRaisesRegex(installer.HookError, "does not support"):
            installer.install(self.root, provider="zed", trust=True)
        installer.install(self.root, provider="claude", trust=True)
        data = json.loads(self.settings.read_text())
        data["hooks"]["Stop"][-1]["hooks"][0]["command"] = "echo changed"
        self.settings.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(installer.HookError, "modified"):
            installer.install(self.root, provider="claude", uninstall=True)


if __name__ == "__main__":
    unittest.main()
