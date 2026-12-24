"""Protected-branch and attribution hooks, exercised through real Git commands."""

from __future__ import annotations

import importlib.util
import os
import subprocess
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


installer = load("install_hooks_vcs", ROOT / "scripts/install_hooks.py")
guard = load("vcs_guard", ROOT / "hooks/scripts/vcs_guard.py")

ALL_VCS = ["all"]
AI_TRAILER = "Co-authored-by: Claude <noreply@anthropic.com>"


class GitCase(unittest.TestCase):
    """A temporary home and repositories with an isolated Git configuration."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="vcs hooks ")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        home = self.base / "home"
        home.mkdir()
        env = {
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "Test Person",
            "GIT_AUTHOR_EMAIL": "person@example.org",
            "GIT_COMMITTER_NAME": "Test Person",
            "GIT_COMMITTER_EMAIL": "person@example.org",
            "GIT_TERMINAL_PROMPT": "0",
        }
        patcher = patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            os.environ.pop(key, None)

    def git(self, repo: Path, *args: str, ok: bool = True, stdin: str | None = None):
        result = subprocess.run(
            ["git", "-C", str(repo), *args], capture_output=True, text=True, input=stdin
        )
        if ok and result.returncode != 0:
            self.fail(f"git {' '.join(args)} failed: {result.stderr}")
        if ok is False and result.returncode == 0:
            self.fail(f"git {' '.join(args)} unexpectedly succeeded")
        return result

    def new_repo(self, name: str = "repo", install: bool = True) -> Path:
        repo = self.base / name
        self.git(self.base, "init", "-q", "-b", "main", str(repo))
        if install:
            installer.install_git(repo, hooks=ALL_VCS)
        return repo

    def commit(self, repo: Path, name: str, message: str = "change", ok: bool = True, *extra):
        (repo / name).write_text(name + "\n", encoding="utf-8")
        self.git(repo, "add", name)
        return self.git(repo, "commit", "-q", *extra, "-m", message, ok=ok)

    def head(self, repo: Path, ref: str = "HEAD") -> str:
        return self.git(repo, "rev-parse", ref).stdout.strip()

    def with_origin(self) -> tuple[Path, Path]:
        """A bare origin with one main commit, and a protected clone of it."""
        seed = self.new_repo("seed", install=False)
        self.commit(seed, "a.txt", "initial")
        origin = self.base / "origin.git"
        self.git(self.base, "clone", "-q", "--bare", str(seed), str(origin))
        clone = self.base / "clone"
        self.git(self.base, "clone", "-q", str(origin), str(clone))
        installer.install_git(clone, hooks=ALL_VCS)
        return origin, clone


class ProtectedBranchTests(GitCase):
    def test_initial_commit_on_main_is_allowed_then_refused(self):
        repo = self.new_repo()
        self.commit(repo, "a.txt", "initial")
        before = self.head(repo)
        result = self.commit(repo, "b.txt", "second", ok=False)
        self.assertIn("`main` is protected", result.stderr)
        self.assertIn("git switch -c", result.stderr)
        self.assertEqual(self.head(repo), before)
        self.assertIn("b.txt", self.git(repo, "diff", "--cached", "--name-only").stdout)

    def test_sha256_repository(self):
        repo = self.base / "sha256"
        result = self.git(self.base, "init", "-q", "-b", "main", "--object-format=sha256", str(repo), ok=None)
        if result.returncode != 0:
            self.skipTest("Git without SHA-256 support")
        installer.install_git(repo, hooks=ALL_VCS)
        self.commit(repo, "a.txt", "initial")
        self.commit(repo, "b.txt", "second", False, "--no-verify")
        self.git(repo, "switch", "-q", "-c", "feat/x")
        self.commit(repo, "c.txt", "feat: c")
        self.git(repo, "pack-refs", "--all")
        self.git(repo, "branch", "-D", "main")
        self.commit(repo, "d.txt", f"feat: d\n\n{AI_TRAILER}", False, "--no-verify")

    def test_no_verify_commit_is_still_refused(self):
        repo = self.new_repo()
        self.commit(repo, "a.txt", "initial")
        before = self.head(repo)
        result = self.commit(repo, "b.txt", "second", False, "--no-verify")
        self.assertIn("vcs-protected-branch-guard", result.stderr)
        self.assertEqual(self.head(repo), before)

    def test_dev_and_master_are_protected_feature_is_not(self):
        repo = self.new_repo(install=False)
        self.commit(repo, "a.txt", "initial")
        self.git(repo, "branch", "dev")
        self.git(repo, "branch", "master")
        installer.install_git(repo, hooks=ALL_VCS)
        for branch in ("dev", "master"):
            self.git(repo, "switch", "-q", branch)
            self.commit(repo, f"{branch}.txt", ok=False)
            self.git(repo, "reset", "-q")
        self.git(repo, "switch", "-q", "-c", "feat/x")
        self.commit(repo, "feat.txt", "feat: work")

    def test_creating_a_protected_branch_at_existing_commit_is_refused(self):
        repo = self.new_repo()
        self.commit(repo, "a.txt", "initial")
        self.git(repo, "switch", "-q", "-c", "feat/x")
        self.commit(repo, "b.txt", "feat: b")
        self.git(repo, "branch", "dev", ok=False)

    def test_cherry_pick_merge_and_reset_onto_main_are_refused(self):
        repo = self.new_repo()
        self.commit(repo, "a.txt", "initial")
        main = self.head(repo)
        self.git(repo, "switch", "-q", "-c", "feat/x")
        self.commit(repo, "b.txt", "feat: b")
        feature = self.head(repo)
        self.git(repo, "switch", "-q", "main")
        self.git(repo, "cherry-pick", feature, ok=False)
        self.git(repo, "cherry-pick", "--abort", ok=None)
        self.git(repo, "merge", "--ff-only", "feat/x", ok=False)
        self.git(repo, "reset", "--hard", feature, ok=False)
        self.git(repo, "update-ref", "refs/heads/main", feature, ok=False)
        self.git(repo, "switch", "-q", "feat/x")
        self.git(repo, "branch", "-f", "main", feature, ok=False)
        self.assertEqual(self.head(repo, "refs/heads/main"), main)

    def test_deletion_mixed_with_a_protected_update_is_refused(self):
        repo = self.new_repo()
        self.commit(repo, "a.txt", "initial")
        main = self.head(repo)
        self.git(repo, "switch", "-q", "-c", "feat/x")
        self.commit(repo, "b.txt", "feat: b")
        feature = self.head(repo)
        self.git(repo, "branch", "old")
        self.git(repo, "switch", "-q", "--detach")
        for lines in (
            f"delete refs/heads/old\nupdate refs/heads/main {feature}\n",
            f"update refs/heads/main {feature}\ndelete refs/heads/old\n",
        ):
            with self.subTest(lines=lines):
                self.git(repo, "update-ref", "--stdin", stdin=lines, ok=False)
                self.assertEqual(self.head(repo, "refs/heads/main"), main)

    def test_deletion_gc_and_pack_refs_are_allowed(self):
        repo = self.new_repo(install=False)
        self.commit(repo, "a.txt", "initial")
        self.git(repo, "branch", "dev")
        installer.install_git(repo, hooks=ALL_VCS)
        self.git(repo, "switch", "-q", "-c", "feat/x")
        self.git(repo, "pack-refs", "--all")
        self.git(repo, "gc", "-q")
        self.git(repo, "branch", "-D", "dev")

    def test_pull_ff_only_to_upstream_tip_is_allowed(self):
        origin, clone = self.with_origin()
        other = self.base / "other"
        self.git(self.base, "clone", "-q", str(origin), str(other))
        self.commit(other, "merged.txt", "feat: merged elsewhere")
        self.git(other, "push", "-q", "origin", "main")
        self.git(clone, "pull", "-q", "--ff-only")
        self.assertEqual(self.head(clone), self.head(other))

    def test_first_checkout_of_a_remote_protected_branch_is_allowed(self):
        _origin, clone = self.with_origin()
        self.git(clone, "push", "-q", "origin", "main:dev")
        self.git(clone, "fetch", "-q")
        self.git(clone, "switch", "-q", "dev")
        self.git(clone, "switch", "-q", "main")
        self.git(clone, "branch", "-q", "-D", "dev")
        self.git(clone, "switch", "-q", "--track", "origin/dev")
        self.git(clone, "switch", "-q", "-c", "feat/x")
        self.commit(clone, "b.txt", "feat: b")
        self.git(clone, "branch", "-q", "-D", "dev")
        self.git(clone, "branch", "dev", "feat/x", ok=False)

    def test_tags_named_like_refs_do_not_satisfy_the_rules(self):
        _origin, clone = self.with_origin()
        self.git(clone, "switch", "-q", "-c", "feat/x")
        self.commit(clone, "b.txt", "feat: b")
        feature = self.head(clone)
        main = self.head(clone, "refs/heads/main")
        self.git(clone, "tag", "refs/heads/dev", feature)
        self.git(clone, "branch", "dev", feature, ok=False)
        self.git(clone, "remote", "add", "zz", str(self.base / "nonexistent"))
        self.git(clone, "tag", "refs/remotes/zz/main", feature)
        self.git(clone, "tag", "refs/remotes/origin/main", feature)
        self.git(clone, "update-ref", "refs/heads/main", feature, ok=False)
        self.assertEqual(self.head(clone, "refs/heads/main"), main)

    def test_update_without_old_value_is_not_a_creation(self):
        origin, clone = self.with_origin()
        self.git(clone, "remote", "add", "upstream", str(origin))
        self.git(clone, "switch", "-q", "-c", "feat/x")
        self.commit(clone, "b.txt", "feat: b")
        self.git(clone, "push", "-q", "upstream", "feat/x:main", ok=False)
        other = self.base / "other"
        self.git(self.base, "clone", "-q", str(origin), str(other))
        self.commit(other, "c.txt", "feat: c")
        self.git(other, "push", "-q", "origin", "HEAD:main", ok=None)
        self.git(clone, "fetch", "-q", "upstream")
        main = self.head(clone, "refs/heads/main")
        self.git(clone, "update-ref", "refs/heads/main", "refs/remotes/upstream/main", ok=False)
        self.assertEqual(self.head(clone, "refs/heads/main"), main)

    def test_reset_hard_to_upstream_on_main_is_allowed(self):
        origin, clone = self.with_origin()
        other = self.base / "other"
        self.git(self.base, "clone", "-q", str(origin), str(other))
        self.commit(other, "merged.txt", "feat: merged")
        self.git(other, "push", "-q", "origin", "main")
        self.git(clone, "fetch", "-q")
        self.git(clone, "reset", "-q", "--hard", "origin/main")
        self.assertEqual(self.head(clone), self.head(other))

    def test_upstream_rule_needs_a_same_named_remote_branch(self):
        _origin, clone = self.with_origin()
        self.git(clone, "switch", "-q", "-c", "feat/x")
        self.commit(clone, "b.txt", "feat: b")
        self.git(clone, "push", "-q", "-u", "origin", "feat/x")
        feature = self.head(clone)
        self.git(clone, "switch", "-q", "main")
        self.git(clone, "branch", "-q", "--set-upstream-to", "origin/feat/x")
        self.git(clone, "merge", "--ff-only", "origin/feat/x", ok=False)
        self.git(clone, "config", "branch.main.remote", ".")
        self.git(clone, "config", "branch.main.merge", "refs/heads/main")
        self.git(clone, "merge", "--ff-only", feature, ok=False)

    def test_symbolic_protected_ref_is_refused_before_commit(self):
        repo = self.new_repo()
        self.commit(repo, "a.txt", "initial")
        self.git(repo, "switch", "-q", "-c", "feat/x")
        made = self.git(repo, "symbolic-ref", "refs/heads/dev", "refs/heads/feat/x", ok=None)
        if made.returncode != 0:
            # Newer Git sends symbolic-ref updates through reference-transaction,
            # where the guard already refuses creating `dev`.
            self.assertIn("`dev` is protected", made.stderr)
            self.assertNotIn("dev", self.git(repo, "branch", "--list", "dev").stdout)
            return
        result = self.commit(repo, "b.txt", "feat: b", ok=False)
        self.assertIn("symbolic ref", result.stderr)


class AttributionTests(GitCase):
    def feature_repo(self) -> Path:
        repo = self.new_repo()
        self.commit(repo, "a.txt", "initial")
        self.git(repo, "switch", "-q", "-c", "feat/x")
        return repo

    def test_ai_trailers_and_credit_lines_are_refused(self):
        repo = self.feature_repo()
        for message in (
            f"feat: x\n\n{AI_TRAILER}",
            "feat: x\n\nCo-authored-by: Codex <codex@openai.com>",
            "feat: x\n\nCo-Authored-By: GitHub Copilot <x@example.org>",
            "feat: x\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)",
            "feat: x\n\nCo-authored-by: dependabot[bot] <support@github.com>",
        ):
            with self.subTest(message=message):
                result = self.commit(repo, "b.txt", message, ok=False)
                self.assertIn("vcs-no-ai-attribution", result.stderr)

    def test_real_person_and_comments_are_allowed(self):
        repo = self.feature_repo()
        self.commit(repo, "b.txt", "feat: x\n\nCo-authored-by: Claude Monet <claude@example.org>")
        self.commit(repo, "c.txt", "feat: y\n\nCo-authored-by: Ada Lovelace <ada@example.org>")
        message = repo / "msg.txt"
        message.write_text(f"feat: z\n# {AI_TRAILER}\n", encoding="utf-8")
        (repo / "d.txt").write_text("d\n", encoding="utf-8")
        self.git(repo, "add", "d.txt")
        self.git(repo, "commit", "-q", "--cleanup=strip", "-F", str(message))

    def test_no_verify_ai_commit_is_refused_by_the_ref_guard(self):
        repo = self.feature_repo()
        before = self.head(repo)
        result = self.commit(repo, "b.txt", f"feat: x\n\n{AI_TRAILER}", False, "--no-verify")
        self.assertIn("noreply@anthropic.com", result.stderr)
        self.assertEqual(self.head(repo), before)

    def test_message_layouts_cannot_hide_a_trailer_from_the_ref_guard(self):
        repo = self.feature_repo()
        before = self.head(repo)
        for index, message in enumerate((
            f"feat: x\n\nbody \x01 here\n\n{AI_TRAILER}\n",
            f"feat: x\n\n{AI_TRAILER}\n\n# trailing comment\n",
        )):
            with self.subTest(index=index):
                path = repo / "msg.txt"
                path.write_bytes(message.encode("utf-8"))
                (repo / "b.txt").write_text(f"{index}\n", encoding="utf-8")
                self.git(repo, "add", "b.txt")
                self.git(repo, "commit", "-q", "--no-verify", "--cleanup=verbatim", "-F",
                         str(path), ok=False)
                self.assertEqual(self.head(repo), before)

    def test_transaction_with_many_refs_is_checked(self):
        repo = self.feature_repo()
        self.commit(repo, "b.txt", "feat: b")
        head = self.head(repo)
        lines = "".join(f"create refs/heads/bulk/{index} {head}\n" for index in range(60000))
        self.git(repo, "update-ref", "--stdin", stdin=lines)

    def test_commit_tree_and_update_ref_is_scanned(self):
        repo = self.feature_repo()
        tree = self.git(repo, "write-tree").stdout.strip()
        commit = self.git(repo, "commit-tree", tree, "-p", "HEAD", "-m",
                          f"feat: x\n\n{AI_TRAILER}").stdout.strip()
        self.git(repo, "update-ref", "refs/heads/feat/x", commit, ok=False)

    def test_existing_ai_history_does_not_block_unrelated_ref_work(self):
        repo = self.new_repo(install=False)
        self.commit(repo, "a.txt", "initial")
        self.git(repo, "switch", "-q", "-c", "old")
        self.commit(repo, "b.txt", f"feat: old\n\n{AI_TRAILER}")
        installer.install_git(repo, hooks=ALL_VCS)
        self.git(repo, "branch", "copy-of-old", "old")
        self.git(repo, "gc", "-q")
        self.git(repo, "switch", "-q", "-c", "feat/new", "main")
        self.commit(repo, "c.txt", "feat: new")


class PushTests(GitCase):
    def test_push_to_main_is_refused_feature_push_allowed(self):
        origin, clone = self.with_origin()
        remote_main = self.git(origin, "rev-parse", "main").stdout
        self.git(clone, "switch", "-q", "-c", "feat/x")
        self.commit(clone, "b.txt", "feat: b")
        self.git(clone, "push", "-q", "origin", "feat/x")
        result = self.git(clone, "push", "-q", "origin", "feat/x:main", ok=False)
        self.assertIn("vcs-push-guard", result.stderr)
        self.git(clone, "push", "-q", "origin", ":main", ok=False)
        self.assertEqual(self.git(origin, "rev-parse", "main").stdout, remote_main)

    def test_initial_push_of_new_repository_is_allowed(self):
        repo = self.new_repo()
        self.commit(repo, "a.txt", "initial")
        origin = self.base / "new-origin.git"
        self.git(self.base, "init", "-q", "--bare", str(origin))
        self.git(repo, "remote", "add", "origin", str(origin))
        self.git(repo, "push", "-q", "-u", "origin", "main")

    def test_push_of_ai_commit_is_refused(self):
        _origin, clone = self.with_origin()
        self.git(clone, "switch", "-q", "-c", "feat/x")
        # Simulate a commit made before installing: remove, commit, reinstall.
        installer.install_git(clone, hooks=ALL_VCS, uninstall=True)
        self.commit(clone, "b.txt", f"feat: b\n\n{AI_TRAILER}")
        installer.install_git(clone, hooks=ALL_VCS)
        result = self.git(clone, "push", "-q", "origin", "feat/x", ok=False)
        self.assertIn("noreply@anthropic.com", result.stderr)


class GitInstallerTests(GitCase):
    def hooks_dir(self, repo: Path) -> Path:
        return repo / ".git" / "hooks"

    def test_install_writes_wrappers_and_is_idempotent(self):
        repo = self.new_repo(install=False)
        results = installer.install_git(repo, hooks=ALL_VCS)
        self.assertEqual(len(results), 4)
        for event in ("reference-transaction", "pre-commit", "commit-msg", "pre-push"):
            wrapper = self.hooks_dir(repo) / event
            self.assertTrue(os.access(wrapper, os.X_OK))
            self.assertIn(installer.WRAPPER_MARK, wrapper.read_text(encoding="utf-8"))
        again = installer.install_git(repo, hooks=ALL_VCS)
        self.assertTrue(all(line.startswith("Already installed") for line in again))

    def test_dry_run_writes_nothing(self):
        repo = self.new_repo(install=False)
        before = sorted(p.name for p in self.hooks_dir(repo).iterdir())
        results = installer.install_git(repo, hooks=ALL_VCS, dry_run=True)
        self.assertTrue(all(line.startswith("Would install") for line in results))
        self.assertEqual(sorted(p.name for p in self.hooks_dir(repo).iterdir()), before)
        self.assertFalse((repo / ".git" / "portable-agent-kit").exists())

    def test_uninstall_removes_everything(self):
        repo = self.new_repo(install=False)
        before = sorted(p.name for p in self.hooks_dir(repo).iterdir())
        installer.install_git(repo, hooks=ALL_VCS)
        installer.install_git(repo, hooks=ALL_VCS, uninstall=True)
        self.assertEqual(sorted(p.name for p in self.hooks_dir(repo).iterdir()), before)
        self.assertFalse((repo / ".git" / "portable-agent-kit").exists())

    def test_partial_uninstall_keeps_the_shared_guard(self):
        repo = self.new_repo(install=False)
        installer.install_git(repo, hooks=ALL_VCS)
        installer.install_git(repo, hooks=["push-guard"], uninstall=True)
        self.assertFalse((self.hooks_dir(repo) / "pre-push").exists())
        self.commit(repo, "a.txt", "initial")
        self.commit(repo, "b.txt", "second", ok=False)

    def test_existing_unmanaged_hook_is_kept(self):
        repo = self.new_repo(install=False)
        own = self.hooks_dir(repo) / "pre-commit"
        own.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        with self.assertRaisesRegex(installer.HookError, "not managed"):
            installer.install_git(repo, hooks=ALL_VCS)
        self.assertEqual(own.read_text(encoding="utf-8"), "#!/bin/sh\nexit 0\n")
        self.assertFalse((self.hooks_dir(repo) / "reference-transaction").exists())

    def test_modified_managed_file_blocks_changes(self):
        repo = self.new_repo(install=False)
        installer.install_git(repo, hooks=ALL_VCS)
        wrapper = self.hooks_dir(repo) / "pre-push"
        wrapper.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        with self.assertRaisesRegex(installer.HookError, "modified"):
            installer.install_git(repo, hooks=ALL_VCS, uninstall=True)
        self.assertTrue(wrapper.exists())

    def test_hooks_path_outside_git_dir_is_refused(self):
        repo = self.new_repo(install=False)
        self.git(repo, "config", "core.hooksPath", ".githooks")
        with self.assertRaisesRegex(installer.HookError, "outside the Git directory"):
            installer.install_git(repo, hooks=ALL_VCS)
        self.assertFalse((repo / ".githooks").exists())

    def test_hook_manager_is_refused(self):
        repo = self.new_repo(install=False)
        (repo / ".pre-commit-config.yaml").write_text("repos: []\n", encoding="utf-8")
        with self.assertRaisesRegex(installer.HookError, "hook manager"):
            installer.install_git(repo, hooks=ALL_VCS)

    def test_old_git_is_refused(self):
        repo = self.new_repo(install=False)
        with patch.object(installer, "git_version", return_value=(2, 27)):
            with self.assertRaisesRegex(installer.HookError, "older than 2.28"):
                installer.install_git(repo, hooks=ALL_VCS)

    def test_worktree_shares_the_common_hooks(self):
        repo = self.new_repo()
        self.commit(repo, "a.txt", "initial")
        tree = self.base / "tree"
        self.git(repo, "worktree", "add", "-q", "-b", "feat/x", str(tree))
        again = installer.install_git(tree, hooks=ALL_VCS)
        self.assertTrue(all(line.startswith("Already installed") for line in again))
        self.commit(tree, "c.txt", "feat: c")
        self.git(repo, "switch", "-q", "--detach")
        self.git(tree, "branch", "-f", "main", "feat/x", ok=False)
        self.git(tree, "switch", "-q", "--detach")
        self.commit(tree, "b.txt", f"x\n\n{AI_TRAILER}", ok=False)

    def test_dangling_symlink_is_refused_before_any_write(self):
        repo = self.new_repo(install=False)
        target = self.base / "escaped"
        (self.hooks_dir(repo) / "pre-push").symlink_to(target)
        with self.assertRaisesRegex(installer.HookError, "symlink"):
            installer.install_git(repo, hooks=ALL_VCS)
        self.assertFalse(os.path.lexists(target))
        self.assertFalse((self.hooks_dir(repo) / "pre-commit").exists())
        self.assertFalse((repo / ".git" / "portable-agent-kit").exists())

    def test_failed_write_rolls_back(self):
        repo = self.new_repo(install=False)
        real = installer.os.replace
        calls = []

        def flaky(src, dst):
            calls.append(dst)
            if len(calls) == 3:
                raise OSError("disk full")
            return real(src, dst)

        with patch.object(installer.os, "replace", flaky):
            with self.assertRaises(OSError):
                installer.install_git(repo, hooks=ALL_VCS)
        self.assertFalse((repo / ".git" / "portable-agent-kit").exists())
        for event in ("reference-transaction", "pre-commit", "commit-msg", "pre-push"):
            self.assertFalse((self.hooks_dir(repo) / event).exists(), event)
        installer.install_git(repo, hooks=ALL_VCS)

    def test_tampered_shared_guard_is_not_overwritten_by_another_install(self):
        repo = self.new_repo(install=False)
        installer.install_git(repo, hooks=["no-ai-attribution"])
        guard_path = repo / ".git" / "portable-agent-kit" / "vcs_guard.py"
        with open(guard_path, "a", encoding="utf-8") as handle:
            handle.write("# tampered\n")
        with self.assertRaisesRegex(installer.HookError, "modified"):
            installer.install_git(repo, hooks=["push-guard"])
        self.assertTrue(guard_path.read_text(encoding="utf-8").endswith("# tampered\n"))
        self.assertFalse((self.hooks_dir(repo) / "pre-push").exists())

    def test_manifest_cannot_name_other_git_files(self):
        import hashlib, json
        repo = self.new_repo(install=False)
        installer.install_git(repo, hooks=ALL_VCS)
        manifest = repo / ".git" / "portable-agent-kit" / "hooks-manifest.json"
        data = json.loads(manifest.read_text(encoding="utf-8"))
        config = repo / ".git" / "config"
        data["hooks"]["vcs-push-guard"]["files"]["config"] = hashlib.sha256(config.read_bytes()).hexdigest()
        manifest.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(installer.HookError, "Unexpected path"):
            installer.install_git(repo, hooks=["push-guard"], uninstall=True)
        self.assertTrue(config.exists())

    def test_leftover_temporary_file_is_refused(self):
        repo = self.new_repo(install=False)
        (self.hooks_dir(repo) / "pre-push.pak-tmp").symlink_to(self.base / "elsewhere")
        with self.assertRaisesRegex(installer.HookError, "temporary"):
            installer.install_git(repo, hooks=ALL_VCS)
        self.assertFalse(os.path.lexists(self.base / "elsewhere"))
        self.assertFalse((self.hooks_dir(repo) / "pre-commit").exists())

    def test_relative_hooks_path_inside_git_dir_is_refused(self):
        repo = self.new_repo(install=False)
        self.git(repo, "config", "core.hooksPath", ".git/custom-hooks")
        with self.assertRaisesRegex(installer.HookError, "relative"):
            installer.install_git(repo, hooks=ALL_VCS)

    def test_hook_manager_in_any_worktree_is_refused(self):
        repo = self.new_repo(install=False)
        self.commit(repo, "a.txt", "initial")
        (repo / "sub").mkdir()
        (repo / ".husky").mkdir()
        with self.assertRaisesRegex(installer.HookError, "hook manager"):
            installer.install_git(repo / "sub", hooks=ALL_VCS)

    def test_one_modified_hook_does_not_block_removing_another(self):
        repo = self.new_repo(install=False)
        installer.install_git(repo, hooks=ALL_VCS)
        with open(self.hooks_dir(repo) / "pre-push", "a", encoding="utf-8") as handle:
            handle.write("# x\n")
        installer.install_git(repo, hooks=["no-ai-attribution"], uninstall=True)
        self.assertFalse((self.hooks_dir(repo) / "commit-msg").exists())

    def test_moved_repository_keeps_working(self):
        repo = self.new_repo()
        self.commit(repo, "a.txt", "initial")
        moved = self.base / "moved repo"
        repo.rename(moved)
        self.commit(moved, "b.txt", "second", ok=False)
        again = installer.install_git(moved, hooks=ALL_VCS)
        self.assertTrue(all(line.startswith("Already installed") for line in again))
        installer.install_git(moved, hooks=ALL_VCS, uninstall=True)

    def test_unmodified_older_install_is_updated_in_place(self):
        repo = self.new_repo(install=False)
        installer.install_git(repo, hooks=ALL_VCS)
        guard_path = repo / ".git" / "portable-agent-kit" / "vcs_guard.py"
        newer = guard_path.read_text(encoding="utf-8") + "# newer\n"
        with patch.object(Path, "read_text", lambda self, *a, **k: newer
                          if self.name == "vcs_guard.py" and "hooks/scripts" in str(self)
                          else Path.read_bytes(self).decode("utf-8")):
            results = installer.install_git(repo, hooks=ALL_VCS)
        self.assertTrue(all(line.startswith("Updated") for line in results), results)
        self.assertTrue(guard_path.read_text(encoding="utf-8").endswith("# newer\n"))

    def test_unknown_provider_with_all_is_an_error(self):
        with self.assertRaisesRegex(installer.HookError, "No hook supports"):
            installer._selected(["all"], installer.discover_hooks(), "codex")

    def test_claude_all_selection_skips_git_hooks(self):
        available = installer.discover_hooks()
        names = {hook.hook_id for hook in installer._selected(["all"], available, "claude")}
        self.assertFalse(any(name.startswith("vcs-") for name in names))
        git_names = {hook.hook_id for hook in installer._selected(["all"], available, "git")}
        self.assertEqual(len(git_names), 4)


class GuardUnitTests(unittest.TestCase):
    def test_identity_matching(self):
        for value in ("Claude <noreply@anthropic.com>", "Codex", "ChatGPT <x@openai.com>",
                      "someone+Copilot@users.noreply.github.com", "renovate[bot] <a@b.c>"):
            self.assertTrue(guard.is_ai_identity(value), value)
        for value in ("Claude Opus 5.5 <claude@anthropic.com>", "Codex Agent <codex@openai.com>",
                      "Gemini Code Assist <gemini-code-assist@google.com>", "Claude Sonnet 5.6"):
            self.assertTrue(guard.is_ai_identity(value), value)
        for value in ("Claude Monet <claude@example.org>", "Ada <ada@example.org>",
                      "Claude <claude@example.org>",
                      "Claude Dupont <12345+cdupont@users.noreply.github.com>",
                      "Claude <1+claude@users.noreply.github.com>",
                      "Devin Smith <devin@google.com>", "Cursor Jones <cj@github.com>"):
            self.assertFalse(guard.is_ai_identity(value), value)

    def test_mentions_of_products_and_people_are_not_attribution(self):
        for message in (
            "docs: x\n\nRefs: Claude Code hook schema v2",
            "docs: x\n\nAdd install steps.\nSupported: Claude Code, Codex",
            "docs: x\n\nWritten by Claude Shannon in 1948, the paper ...",
            "docs: x\n\nCo-authored-by: Claude Monet <claude@example.org>",
            "docs: x\n\nQuote the old template:\n\n    Co-authored-by: Claude <noreply@anthropic.com>",
        ):
            self.assertEqual(guard.attribution_problems(message), [], message)
        for message in (
            "feat: x\n\nbody\nCo-authored-by: Claude <noreply@anthropic.com>\n\nmore",
            "feat: x\n\nAssisted-by: GPT-6 via ChatGPT",
            "feat: x\n\nMade with Cursor",
            "feat: x\n\nGenerated using Claude Code",
        ):
            self.assertTrue(guard.attribution_problems(message), message)

    def test_git_errors_refuse(self):
        with patch.object(guard, "git", side_effect=RuntimeError("boom")):
            with patch("sys.stdin") as stdin:
                stdin.read.return_value = f"{'0' * 40} {'1' * 40} refs/heads/feat\n"
                self.assertEqual(guard.main(["reference-transaction", "prepared"]), 1)

    def test_unknown_event_is_a_usage_error(self):
        self.assertEqual(guard.main([]), 2)
        self.assertEqual(guard.main(["post-checkout"]), 2)


if __name__ == "__main__":
    unittest.main()
