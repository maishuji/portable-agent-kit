import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "worktree_inventory.py"


@unittest.skipUnless(shutil.which("git"), "Git is required for worktree fixtures")
class WorktreeInventoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.repo = self.root / "main repo"
        self.linked = self.root / "linked repo"
        self.git("init", "-q", str(self.repo), cwd=self.root)
        self.git("config", "user.name", "Worktree Test")
        self.git("config", "user.email", "worktree-test@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.hooksPath", str(self.root / "no-hooks"))
        (self.repo / "tracked").write_text("original")
        (self.repo / ".gitignore").write_text("ignored-output\n")
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        self.git("worktree", "add", "-qb", "feature", str(self.linked))

    def git(self, *args, cwd=None):
        return subprocess.run(
            ["git", *args], cwd=cwd or self.repo, capture_output=True,
            check=True, timeout=10,
        ).stdout

    def inventory(self, path):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--repo", str(path)],
            capture_output=True, timeout=30,
        )

    def test_inventory_leaves_worktree_and_index_unchanged(self):
        self.git("worktree", "lock", str(self.linked))
        (self.linked / "tracked").write_text("modified")
        (self.linked / "new file").write_text("untracked")
        (self.linked / "ignored-output").write_text("keep me")
        index = self.linked / self.git("rev-parse", "--git-path", "index", cwd=self.linked).decode().strip()
        before = (index.read_bytes(), index.stat().st_mtime_ns)
        records = json.loads(self.inventory(self.repo).stdout)["worktrees"]
        self.assertEqual([x["kind"] for x in records], ["main", "linked"])
        linked = records[1]
        self.assertEqual(linked["path"], str(self.linked))
        self.assertEqual(linked["branch"], "feature")
        self.assertTrue(linked["locked"])
        self.assertEqual(linked["status"], {"state": "known", "tracked": 1, "untracked": 1})
        self.assertEqual((index.read_bytes(), index.stat().st_mtime_ns), before)
        self.assertEqual((self.linked / "ignored-output").read_text(), "keep me")
        self.assertEqual((self.linked / "tracked").read_text(), "modified")

    def test_missing_worktree_is_unknown_and_not_pruned(self):
        self.linked.rename(self.root / "moved checkout")
        for _ in range(2):
            linked = json.loads(self.inventory(self.repo).stdout)["worktrees"][1]
            self.assertTrue(linked["prunable"])
            self.assertEqual(linked["status"], {"state": "unknown"})
        self.assertTrue((self.root / "moved checkout").is_dir())

    def test_bare_repository_has_no_primary_checkout(self):
        bare = self.root / "bare.git"
        linked = self.root / "bare linked"
        self.git("clone", "--bare", str(self.repo), str(bare))
        self.git("worktree", "add", "--detach", str(linked), "HEAD", cwd=bare)
        records = json.loads(self.inventory(linked).stdout)["worktrees"]
        self.assertEqual([x["kind"] for x in records], ["bare", "linked"])
        self.assertEqual(records[0]["status"], {"state": "not_applicable"})
        self.assertEqual(records[1]["branch"], "detached")

    def test_invalid_repo_does_not_report_empty_success(self):
        result = self.inventory(self.root / "does not exist")
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"unable to list worktrees", result.stderr)
