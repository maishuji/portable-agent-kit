"""Canonical hook registry and generated catalog tests."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import hook_registry

sys.modules.setdefault("hook_registry", hook_registry)
from scripts import generate_hook_catalog, validate_repository


class TemporaryRegistryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="hook registry ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.definitions = self.root / "hooks/definitions"
        self.scripts = self.root / "hooks/scripts"
        self.guides = self.root / "docs/hooks"
        self.definitions.mkdir(parents=True)
        self.scripts.mkdir(parents=True)
        self.guides.mkdir(parents=True)

    def definition_data(
        self,
        name: str,
        *,
        hook_id: str | None = None,
        script: str | None = None,
        ai_policy: str = "forbidden",
    ) -> dict:
        return {
            "version": 2,
            "hooks": [
                {
                    "name": name,
                    "id": hook_id or f"project-{name}",
                    "description": f"Run {name}",
                    "scope": "project",
                    "trigger": {"family": "agent", "event": "agent_stop"},
                    "action": {
                        "type": "command",
                        "script": script or f"../scripts/{name}.py",
                        "shared_scripts": [],
                    },
                    "failure_policy": "report",
                    "timeout_seconds": 120,
                    "execution": {
                        "engine": "script",
                        "ai_policy": ai_policy,
                        "network": "forbidden",
                        "mutation": "none",
                    },
                    "documentation": {"guide": f"docs/hooks/{name}.md"},
                    "adapters": {
                        "claude": {
                            "status": "supported",
                            "event": "Stop",
                            "minimum_version": "unverified",
                        }
                    },
                }
            ],
        }

    def put_definition(
        self,
        name: str,
        *,
        data: dict | None = None,
        guide: bool = True,
        script: bool = True,
    ) -> Path:
        document = data or self.definition_data(name)
        hook = document["hooks"][0]
        if script:
            script_name = Path(hook["action"]["script"]).name
            (self.scripts / script_name).write_text("# dispatcher\n", encoding="utf-8")
        if guide:
            hook_id = hook["id"]
            (self.guides / f"{name}.md").write_text(
                f"# {name}\n\nCanonical ID: `{hook_id}`.\n", encoding="utf-8"
            )
        path = self.definitions / f"{name}.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        return path

    def test_discovery_is_sorted_and_metadata_is_normalized(self):
        self.put_definition("zeta")
        self.put_definition("alpha")

        hooks = hook_registry.discover_hooks(self.definitions, root=self.root)

        self.assertEqual(list(hooks), ["alpha", "zeta"])
        metadata = hooks["alpha"].public_metadata(root=self.root)
        self.assertEqual(metadata["id"], "project-alpha")
        self.assertEqual(
            metadata["execution"],
            {
                "engine": "script",
                "ai_policy": "forbidden",
                "network": "forbidden",
                "mutation": "none",
            },
        )
        self.assertEqual(
            metadata["documentation"], {"guide": "docs/hooks/alpha.md"}
        )

    def test_v1_definition_is_migrated_in_memory(self):
        data = {
            "version": 1,
            "hooks": [
                {
                    "id": "project-legacy",
                    "description": "Run legacy checks",
                    "scope": "project",
                    "event": "agent_stop",
                    "action": {"type": "command", "script": "../scripts/legacy.py"},
                    "timeout_seconds": 60,
                }
            ],
        }
        path = self.put_definition("legacy", data=data)

        hook = hook_registry.load_definition(path, root=self.root)

        self.assertEqual(hook.source_version, 1)
        self.assertEqual(hook.trigger_event, "agent_stop")
        self.assertEqual(hook.ai_policy, "forbidden")
        self.assertEqual(hook.adapters["claude"]["event"], "Stop")

    def test_duplicate_ids_are_rejected(self):
        self.put_definition("alpha", data=self.definition_data("alpha", hook_id="same-id"))
        self.put_definition("beta", data=self.definition_data("beta", hook_id="same-id"))

        with self.assertRaisesRegex(hook_registry.HookDefinitionError, "Duplicate hook id"):
            hook_registry.discover_hooks(self.definitions, root=self.root)

    def test_invalid_execution_policy_is_rejected(self):
        path = self.put_definition(
            "invalid", data=self.definition_data("invalid", ai_policy="sometimes")
        )

        with self.assertRaisesRegex(hook_registry.HookDefinitionError, "AI policy"):
            hook_registry.load_definition(path, root=self.root)

    def test_missing_and_mismatched_guides_are_rejected(self):
        missing = self.put_definition("missing", guide=False)
        with self.assertRaisesRegex(hook_registry.HookDefinitionError, "guide does not exist"):
            hook_registry.load_definition(missing, root=self.root)

        mismatched = self.put_definition("mismatched")
        (self.guides / "mismatched.md").write_text(
            "# Wrong guide\n\nCanonical ID: `another-hook`.\n", encoding="utf-8"
        )
        with self.assertRaisesRegex(hook_registry.HookDefinitionError, "canonical id"):
            hook_registry.load_definition(mismatched, root=self.root)

    def test_missing_escaping_and_symlinked_scripts_are_rejected(self):
        missing = self.put_definition("missing-script", script=False)
        with self.assertRaisesRegex(hook_registry.HookDefinitionError, "regular file"):
            hook_registry.load_definition(missing, root=self.root)

        outside = self.root.parent / f"{self.root.name}-outside.py"
        outside.write_text("# outside\n", encoding="utf-8")
        self.addCleanup(outside.unlink)
        escaping_data = self.definition_data(
            "escaping", script=f"../../../{outside.name}"
        )
        escaping = self.put_definition("escaping", data=escaping_data, script=False)
        with self.assertRaisesRegex(hook_registry.HookDefinitionError, "escapes"):
            hook_registry.load_definition(escaping, root=self.root)

        real = self.scripts / "real.py"
        real.write_text("# real\n", encoding="utf-8")
        link = self.scripts / "linked.py"
        try:
            link.symlink_to(real)
        except OSError as exc:
            self.skipTest(f"symlinks unavailable: {exc}")
        linked_data = self.definition_data("linked", script="../scripts/linked.py")
        linked = self.put_definition("linked", data=linked_data, script=False)
        with self.assertRaisesRegex(hook_registry.HookDefinitionError, "symlink"):
            hook_registry.load_definition(linked, root=self.root)


class CatalogTests(unittest.TestCase):
    def test_catalog_rendering_is_stable_and_declares_deterministic_policies(self):
        hooks = hook_registry.discover_hooks()
        first = hook_registry.render_catalog(hooks)
        reversed_hooks = dict(reversed(list(hooks.items())))
        second = hook_registry.render_catalog(reversed_hooks)

        self.assertEqual(first, second)
        self.assertLess(first.index("`lint`"), first.index("`unit-tests`"))
        self.assertIn("| `forbidden` | `forbidden` | `none` |", first)

    def test_repository_validation_reports_a_stale_catalog(self):
        with tempfile.TemporaryDirectory(prefix="validator catalog ") as temp:
            catalog = Path(temp) / "hooks-catalog.md"
            catalog.write_text("stale\n", encoding="utf-8")
            errors: list[str] = []
            with patch.object(validate_repository, "CATALOG_PATH", catalog):
                validate_repository.validate_hooks(errors)

            self.assertEqual(len(errors), 1)
            self.assertIn("stale", errors[0])
            self.assertEqual(catalog.read_text(encoding="utf-8"), "stale\n")

    def test_check_reports_a_stale_catalog_without_rewriting_it(self):
        with tempfile.TemporaryDirectory(prefix="stale catalog ") as temp:
            catalog = Path(temp) / "hooks-catalog.md"
            catalog.write_text("stale\n", encoding="utf-8")
            stderr = io.StringIO()
            with (
                patch.object(generate_hook_catalog, "CATALOG_PATH", catalog),
                contextlib.redirect_stderr(stderr),
            ):
                result = generate_hook_catalog.main(["--check"])

            self.assertEqual(result, 1)
            self.assertEqual(catalog.read_text(encoding="utf-8"), "stale\n")
            self.assertIn("stale", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
