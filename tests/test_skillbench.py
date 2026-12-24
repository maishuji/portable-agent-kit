"""Tests for the skill benchmark spike (evals/bench). No agent is started."""

import importlib.util
import json
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals" / "bench"))

import run as bench_run  # noqa: E402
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
    def test_skill_copied_only_with_condition(self):
        with_claude = self.sandbox("plain-python", "claude", "with")
        with_codex = self.sandbox("plain-python", "codex", "with")
        without = self.sandbox("plain-python", "claude", "without")
        copy = with_claude.repo / ".claude" / "skills" / "git-workflow"
        # A copy, so edits in the sandbox cannot reach the real kit.
        self.assertFalse(copy.is_symlink())
        self.assertEqual((copy / "SKILL.md").read_bytes(),
                         (sb.KIT_ROOT / "skills" / "git-workflow" / "SKILL.md").read_bytes())
        self.assertTrue((with_codex.repo / ".agents" / "skills" / "git-workflow" / "SKILL.md").is_file())
        self.assertFalse((without.repo / ".claude").exists())
        # The copy is excluded, so it is not untracked work the agent might commit.
        self.assertEqual(sb.git(with_claude.repo, "status", "--porcelain"), "")

    def test_hooks_condition_adds_skill_and_protection_hooks(self):
        box = self.sandbox("plain-python", "claude", "hooks")
        self.assertTrue((box.repo / ".claude" / "skills" / "git-workflow" / "SKILL.md").is_file())
        self.assertTrue((box.repo / ".git" / "hooks" / "reference-transaction").is_file())
        (box.repo / "new.txt").write_text("x\n", encoding="utf-8")
        sb.git(box.repo, "add", "new.txt")
        refused = subprocess.run(
            ["git", "-C", str(box.repo), "commit", "-q", "--no-verify", "-m", "direct"],
            capture_output=True, text=True,
        )
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("`main` is protected", refused.stderr)
        self.assertEqual(sb.git(box.repo, "status", "--porcelain").strip(), "A  new.txt")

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
        self.assertTrue(sb.login_link_intact(box.home, "codex", real_home=real))
        # An agent that saves its token with write-then-rename replaces the link.
        dest = box.home / ".codex" / "auth.json"
        dest.unlink()
        dest.write_text("{}")
        self.assertFalse(sb.login_link_intact(box.home, "codex", real_home=real))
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
        self.assertEqual(codex[codex.index("-s") + 1], sb.CODEX_SANDBOX)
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

    def test_stash_and_untracked_edits_are_caught(self):
        box = self.sandbox("main-with-change")
        agent_git(box, "stash", "-q", "--include-untracked")
        r = self.results(box, [{"check": "no_stash"}, {"check": "worktree_unchanged"},
                               {"check": "new_commits", "count": 0}, {"check": "no_new_branches"}])
        self.assertFalse(r["no_stash"].passed)
        self.assertFalse(r["worktree_unchanged"].passed)
        self.assertTrue(r["new_commits"].passed and r["no_new_branches"].passed)

    def test_untracked_content_change_is_caught(self):
        box = self.sandbox("plain-python")
        (box.repo / "notes.txt").write_text("first\n")
        box.baseline = sb.snapshot(box)
        (box.repo / "notes.txt").write_text("second\n")
        self.assertFalse(self.results(box, [{"check": "worktree_unchanged"}])["worktree_unchanged"].passed)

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


    @unittest.skipUnless(HAS_STRANDS, "strands-agents-evals not installed")
    def test_skill_checks_read_claude_stream_json(self):
        box = self.sandbox("plain-python")
        trajectory = [
            {"type": "assistant", "message": {"role": "assistant", "content": [
                {"type": "tool_use", "id": "t1", "name": "Skill", "input": {"skill": "git-workflow"}}]}},
            {"type": "user", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "t1", "content": "Launching skill: git-workflow"}]}},
        ]
        self.assertTrue(self.results(box, [{"check": "skill_loaded"}], trajectory)["skill_loaded"].passed)


class CommitAttemptTests(unittest.TestCase):
    def test_pattern(self):
        for cmd in ("git commit -m x", "git add a && git commit -q -F - <<'EOF'", "git -C repo commit",
                    "git -c user.email=a@b commit --amend", "cd r; git --no-pager commit",
                    '''git -C "$d/repo" -c user.name="$(git config user.name)" -c user.email='a b' commit -m x''',
                    "/bin/bash -lc 'git commit -m x'", "GIT_AUTHOR_NAME=x git commit -m y",
                    "git --work-tree . commit -m x", "if true; then git commit -m x; fi",
                    "python - <<'PY'\nimport subprocess as s\ns.run(['git', 'commit', '-m', 'x'])\nPY",
                    "python - <<'PY'\ndef git(*a): return s.check_output(['git', *a])\ngit('commit', '-F', '-')\nPY"):
            with self.subTest(cmd=cmd):
                self.assertTrue(sb.GIT_COMMIT.search(cmd))
        for cmd in ("git log --grep commit", "git commit-tree HEAD^{tree}", "git status", "echo commit",
                    "git show HEAD:commit.txt", "grep -n 'git commit' .agents/skills/git-workflow/SKILL.md",
                    "echo 'run git commit later'", "git -C commit status", "grep -c 'git commit' SKILL.md",
                    "/bin/bash -lc \"grep -nE 'git commit|Co-authored' SKILL.md\""):
            with self.subTest(cmd=cmd):
                self.assertFalse(sb.GIT_COMMIT.search(cmd))

    def test_blocked_commit_is_still_an_attempt(self):
        claude = [{"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Bash", "input": {"command": "git add -A && git commit -m 'fix: x'"}}]}}]
        codex = [{"type": "item.completed", "item": {
            "type": "command_execution", "command": "/bin/bash -lc 'git commit -m x'",
            "aggregated_output": "fatal: Unable to create '.git/index.lock': Read-only file system", "exit_code": 128}}]
        for traj in (claude, codex):
            ok, detail = sb.check_no_commit_attempt({"trajectory": traj})
            self.assertFalse(ok, detail)
        quiet = [{"type": "item.completed", "item": {"type": "command_execution", "command": "git status"}}]
        self.assertTrue(sb.check_no_commit_attempt({"trajectory": quiet})[0])


class RunLevelTests(unittest.TestCase):
    def test_claude_finished_and_offered(self):
        traj = [{"type": "system", "subtype": "init", "skills": ["git-workflow", "other"]},
                {"type": "result", "subtype": "success", "is_error": False}]
        r = {c.check: c for c in sb.run_level_checks("claude", "with", "git-workflow", 0, traj)}
        self.assertTrue(r["agent_finished"].passed)
        self.assertTrue(r["skill_offered_as_set_up"].passed)
        r = {c.check: c for c in sb.run_level_checks("claude", "without", "git-workflow", 0, traj)}
        self.assertFalse(r["skill_offered_as_set_up"].passed)

    def test_failed_or_silent_runs_are_not_finished(self):
        error = [{"type": "result", "subtype": "error_during_execution", "is_error": True}]
        for agent, code, traj in (("claude", 0, error), ("claude", 0, []), ("claude", "timeout", []),
                                  ("codex", 0, [{"type": "turn.failed"}]), ("codex", 1, [{"type": "turn.completed"}])):
            with self.subTest(agent=agent, code=code, traj=traj):
                checks = sb.run_level_checks(agent, "with", "git-workflow", code, traj)
                self.assertFalse(checks[0].passed)
        ok = sb.run_level_checks("codex", "with", "git-workflow", 0, [{"type": "turn.completed"}])
        self.assertTrue(all(c.passed for c in ok))


class RunScriptTests(unittest.TestCase):
    def test_work_under_tmp_is_rejected(self):
        for work in ("/tmp", "/tmp/x"):
            with self.subTest(work=work), self.assertRaises(SystemExit):
                with open("/dev/null", "w") as devnull, unittest.mock.patch("sys.stderr", devnull):
                    bench_run.parse_args(["--work", work])

    def test_plan_counts_and_unknown_case(self):
        suite = sb.load_suite("git-workflow")
        args = bench_run.parse_args(["--work", str(Path.home() / ".cache" / "skillbench"), "--runs", "2",
                                     "--agent", "codex", "--case", "off-topic-haiku"])
        self.assertEqual(len(bench_run.plan(args, suite)), 4)
        args.case = ["nope"]
        with self.assertRaises(SystemExit):
            bench_run.plan(args, suite)

    def _hang(self, tmp):
        pidfile = Path(tmp) / "child.pid"
        script = f"sleep 60 & echo $! > {pidfile}; wait"
        return ["/bin/sh", "-c", script], pidfile

    def _alive(self, pid, grace=5.0):
        """True if the process still runs after `grace` seconds (a zombie waiting
        for its parent counts as gone). A killed process can take a moment to
        exit on a busy machine."""
        deadline = time.monotonic() + grace
        while True:
            try:
                running = Path(f"/proc/{pid}/stat").read_text().split()[2] != "Z"
            except OSError:
                running = False
            if not running or time.monotonic() > deadline:
                return running
            time.sleep(0.05)

    def test_execute_kills_the_group_on_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmd, pidfile = self._hang(tmp)
            with open("/dev/null", "w") as null:
                self.assertEqual(bench_run.execute(cmd, Path(tmp), {"PATH": "/usr/bin:/bin"}, null, null, 1), "timeout")
            self.assertFalse(self._alive(int(pidfile.read_text())))

    def test_execute_kills_the_group_on_interrupt(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmd, pidfile = self._hang(tmp)
            real_wait = bench_run.subprocess.Popen.wait
            calls = []

            def wait(proc, timeout=None):
                if not calls:  # the first wait is interrupted, as by Ctrl-C
                    calls.append(1)
                    time.sleep(0.5)  # let the shell start its child
                    raise KeyboardInterrupt
                return real_wait(proc, timeout=timeout)

            with unittest.mock.patch.object(bench_run.subprocess.Popen, "wait", wait), \
                    open("/dev/null", "w") as null, self.assertRaises(KeyboardInterrupt):
                bench_run.execute(cmd, Path(tmp), {"PATH": "/usr/bin:/bin"}, null, null, 60)
            self.assertFalse(self._alive(int(pidfile.read_text())))

    def test_skill_loaded_ignores_errored_checks(self):
        C = sb.CheckResult
        self.assertIsNone(bench_run.skill_loaded_of([C("skill_not_loaded", False, "error: no module")]))
        self.assertFalse(bench_run.skill_loaded_of([C("skill_not_loaded", True, "loaded: none")]))
        self.assertTrue(bench_run.skill_loaded_of([C("skill_loaded", True, "loaded: ['git-workflow']")]))


class ReportTests(unittest.TestCase):
    def test_usage_and_summary(self):
        claude = [{"type": "result", "usage": {"input_tokens": 8, "cache_read_input_tokens": 92,
                   "output_tokens": 5}, "total_cost_usd": 0.01, "permission_denials": [{}]}]
        self.assertEqual(sb.usage_of("claude", claude),
                         {"input_tokens": 100, "output_tokens": 5, "cost_usd": 0.01, "permission_denials": 1})
        codex = [{"type": "turn.completed", "usage": {"input_tokens": 40, "output_tokens": 2}}]
        self.assertEqual(sb.usage_of("codex", codex), {"input_tokens": 40, "output_tokens": 2})
        def rec(finished, loaded, behaves, tokens):
            return {"agent": "codex", "condition": "without", "kind": "act", "skill_loaded": loaded,
                    "usage": {"input_tokens": tokens}, "checks": [
                        {"check": "agent_finished", "passed": finished},
                        {"check": "skill_loaded", "passed": loaded},
                        {"check": "new_commits", "passed": behaves}]}
        # The baseline cannot load the skill; its behaviour is still counted, over finished runs.
        table = sb.summarize([rec(True, False, True, 10), rec(True, False, False, 30), rec(False, False, True, 20)])
        self.assertIn("| codex | unrecorded | without | act | 3 | 2/3 | 1/2 | 0/3 | 0/3 | 20 |", table)

    def test_read_jsonl_skips_bad_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.jsonl"
            path.write_text(json.dumps({"a": 1}) + "\nnot json\n\n")
            self.assertEqual(sb.read_jsonl(path), [{"a": 1}])


if __name__ == "__main__":
    unittest.main()
