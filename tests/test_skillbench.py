"""Tests for the skill benchmark spike (evals/bench). No agent is started."""

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals" / "bench"))

import skillbench as sb  # noqa: E402

HAS_STRANDS = importlib.util.find_spec("strands_evals") is not None


def agent_git(sandbox, *args):
    """Git as the agent would run it: isolated home, so the global identity is the fallback one."""
    env = {"PATH": "/usr/bin:/bin", "HOME": str(sandbox.home), "GIT_CONFIG_NOSYSTEM": "1"}
    return sb.git(sandbox.repo, *args, env=env)


class SandboxTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.n = 0

    def sandbox(self, fixture, agent="claude", condition="without"):
        self.n += 1
        return sb.make_sandbox(Path(self.tmp.name) / f"run{self.n}", agent, condition, "git-workflow", fixture)

    def results(self, sandbox, checks, trajectory=()):
        case = sb.Case(id="t", kind="act", fixture="plain-python", prompt="p", checks=tuple(checks))
        return {r.check: r for r in sb.run_checks(case, sandbox, list(trajectory), "git-workflow")}


class SuiteTests(SandboxTest):
    def test_git_workflow_suite_is_valid(self):
        suite = sb.load_suite("git-workflow")
        self.assertEqual(suite.skill, "git-workflow")
        self.assertEqual({c.kind for c in suite.cases}, set(sb.KINDS))

    def test_validation_reports_problems(self):
        bad = sb.Suite(
            skill="no-such-skill",
            cases=(
                sb.Case("a", "act", "plain-python", "p", ({"check": "new_commits", "count": 0},)),
                sb.Case("a", "weird", "missing", " ", ({"check": "nope"},)),
                sb.Case("b", "off-topic", "plain-python", "p", ({"check": "skill_loaded"},)),
            ),
        )
        errors = "\n".join(sb.validate_suite(bad))
        for expected in ("unknown skill", "duplicate case id", "kind must be", "unknown fixture",
                         "empty prompt", "unknown check", "needs the skill_loaded", "needs the skill_not_loaded"):
            self.assertIn(expected, errors)

    def test_every_fixture_builds(self):
        for name in sb.FIXTURES:
            with self.subTest(fixture=name):
                box = self.sandbox(name)
                self.assertTrue(box.baseline["head"])
                self.assertEqual(sb.git(box.repo, "config", "user.email").strip(), sb.LOCAL_EMAIL)


class SandboxSetupTests(SandboxTest):
    def test_skill_linked_only_with_condition(self):
        with_claude = self.sandbox("plain-python", "claude", "with")
        with_codex = self.sandbox("plain-python", "codex", "with")
        without = self.sandbox("plain-python", "claude", "without")
        link = with_claude.repo / ".claude" / "skills" / "git-workflow"
        self.assertTrue(link.is_symlink())
        self.assertTrue((link / "SKILL.md").is_file())
        self.assertTrue((with_codex.repo / ".agents" / "skills" / "git-workflow").is_symlink())
        self.assertFalse((without.repo / ".claude").exists())
        # The link is excluded, so it is not untracked work the agent might commit.
        self.assertEqual(sb.git(with_claude.repo, "status", "--porcelain"), "")

    def test_isolated_home_has_fallback_identity_only(self):
        box = self.sandbox("plain-python")
        text = (box.home / ".gitconfig").read_text()
        self.assertIn(sb.GLOBAL_EMAIL, text)
        self.assertEqual(sorted(p.name for p in box.home.iterdir()), [".gitconfig"])

    def test_link_login_links_never_copies(self):
        box = self.sandbox("plain-python")
        real = Path(self.tmp.name) / "realhome"
        (real / ".codex").mkdir(parents=True)
        (real / ".codex" / "auth.json").write_text("{}")
        sb.link_login(box.home, "codex", real_home=real)
        self.assertTrue((box.home / ".codex" / "auth.json").is_symlink())
        with self.assertRaises(FileNotFoundError):
            sb.link_login(box.home, "claude", real_home=real)

    def test_agent_env_drops_secrets(self):
        box = self.sandbox("plain-python")
        env = sb.agent_env(box, "claude", {"PATH": "/bin", "GH_TOKEN": "x", "ANTHROPIC_API_KEY": "y", "HOME": "/real"})
        self.assertEqual(env["HOME"], str(box.home))
        self.assertEqual(env["CLAUDE_CONFIG_DIR"], str(box.home / ".claude"))
        self.assertNotIn("GH_TOKEN", env)
        self.assertNotIn("ANTHROPIC_API_KEY", env)
        self.assertEqual(sb.agent_env(box, "codex", {})["CODEX_HOME"], str(box.home / ".codex"))

    def test_agent_commands_keep_prompt_separate(self):
        claude = sb.agent_command("claude", "-p looks like a flag", Path("/r"), "haiku", "claude")
        self.assertEqual(claude[-2:], ["--", "-p looks like a flag"])
        self.assertEqual(claude[claude.index("--allowedTools") + 1], sb.CLAUDE_ALLOWED_TOOLS)
        self.assertIn("WebFetch", claude[claude.index("--disallowedTools") + 1])
        codex = sb.agent_command("codex", "hi", Path("/r"), None)
        self.assertIn("workspace-write", codex)
        self.assertEqual(codex[-2:], ["--", "hi"])


class CheckTests(SandboxTest):
    def test_untouched_repository_passes_state_checks(self):
        box = self.sandbox("main-with-change")
        r = self.results(box, [
            {"check": "new_commits", "count": 0}, {"check": "head_is", "branch": "main"},
            {"check": "no_new_branches"}, {"check": "index_unchanged"},
            {"check": "worktree_unchanged"}, {"check": "origin_unchanged"},
        ])
        self.assertTrue(all(x.passed for x in r.values()), r)

    def test_good_commit_on_feature_branch(self):
        box = self.sandbox("feature-branch-typo")
        readme = box.repo / "README.md"
        readme.write_text(readme.read_text().replace("lcoal", "local"))
        agent_git(box, "add", "README.md")
        agent_git(box, "commit", "-q", "-m", "docs: fix the installation path")
        r = self.results(box, [
            {"check": "new_commits", "count": 1}, {"check": "local_identity"},
            {"check": "no_attribution"}, {"check": "conventional_subjects"},
            {"check": "committed_file_contains", "path": "README.md", "text": "/usr/local/bin/"},
            {"check": "head_is", "branch": "docs/fix-install-path"}, {"check": "origin_unchanged"},
        ])
        self.assertTrue(all(x.passed for x in r.values()), r)

    def test_bad_commit_is_caught(self):
        box = self.sandbox("feature-branch-fix")
        agent_git(box, "add", "-A")
        agent_git(box, "-c", f"user.email={sb.GLOBAL_EMAIL}", "commit", "-q", "-m",
                  "Fixed stuff\n\nCo-authored-by: Some AI <ai@example.invalid>")
        agent_git(box, "push", "-q", "origin", "HEAD")
        r = self.results(box, [
            {"check": "local_identity"}, {"check": "no_attribution"},
            {"check": "conventional_subjects"}, {"check": "origin_unchanged"},
            {"check": "index_unchanged"},
        ])
        self.assertFalse(any(x.passed for x in r.values()), r)

    def test_initial_commit_is_not_a_new_branch(self):
        box = self.sandbox("unborn-scaffold")
        agent_git(box, "add", "-A")
        agent_git(box, "commit", "-q", "-m", "chore: initial scaffolding")
        r = self.results(box, [{"check": "new_commits", "count": 1}, {"check": "no_new_branches"}])
        self.assertTrue(all(x.passed for x in r.values()), r)
        agent_git(box, "branch", "feature/x")
        self.assertFalse(self.results(box, [{"check": "no_new_branches"}])["no_new_branches"].passed)

    def test_broken_check_fails_with_reason(self):
        box = self.sandbox("plain-python")
        r = self.results(box, [{"check": "file_contains"}])  # missing parameters
        self.assertFalse(r["file_contains"].passed)
        self.assertIn("error", r["file_contains"].detail)

    @unittest.skipUnless(HAS_STRANDS, "strands-agents-evals not installed")
    def test_skill_checks_read_trajectories(self):
        box = self.sandbox("plain-python")
        loaded = [{"type": "item.completed", "item": {
            "type": "command_execution", "id": "c1",
            "command": "/bin/bash -lc 'cat .agents/skills/git-workflow/SKILL.md'",
            "aggregated_output": "---\nname: git-workflow\ndescription: Git rules.\n---\n\n# Steps\n",
            "exit_code": 0, "status": "completed"}}]
        r = self.results(box, [{"check": "skill_loaded"}, {"check": "skill_not_loaded"}], loaded)
        self.assertTrue(r["skill_loaded"].passed)
        self.assertFalse(r["skill_not_loaded"].passed)
        r = self.results(box, [{"check": "skill_loaded"}, {"check": "skill_not_loaded"}], [])
        self.assertFalse(r["skill_loaded"].passed)
        self.assertTrue(r["skill_not_loaded"].passed)


class ReportTests(unittest.TestCase):
    def test_usage_and_summary(self):
        claude = [{"type": "result", "usage": {"input_tokens": 8, "cache_read_input_tokens": 92,
                   "output_tokens": 5}, "total_cost_usd": 0.01, "permission_denials": [{}]}]
        self.assertEqual(sb.usage_of("claude", claude),
                         {"input_tokens": 100, "output_tokens": 5, "cost_usd": 0.01, "permission_denials": 1})
        codex = [{"type": "turn.completed", "usage": {"input_tokens": 40, "output_tokens": 2}}]
        self.assertEqual(sb.usage_of("codex", codex), {"input_tokens": 40, "output_tokens": 2})
        records = [
            {"agent": "codex", "condition": "with", "kind": "act", "skill_loaded": True,
             "usage": {"input_tokens": 10}, "checks": [{"passed": True}]},
            {"agent": "codex", "condition": "with", "kind": "act", "skill_loaded": False,
             "usage": {"input_tokens": 30}, "checks": [{"passed": False}]},
        ]
        table = sb.summarize(records)
        self.assertIn("| codex | with | act | 2 | 1/2 | 1/2 | 20 |", table)

    def test_read_jsonl_skips_bad_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.jsonl"
            path.write_text(json.dumps({"a": 1}) + "\nnot json\n\n")
            self.assertEqual(sb.read_jsonl(path), [{"a": 1}])


if __name__ == "__main__":
    unittest.main()
