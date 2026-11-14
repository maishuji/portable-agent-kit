"""Activity capture preserves history and never requires shell execution."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/activity-journal/scripts/prepend_entry.py"
SPEC = importlib.util.spec_from_file_location("journal", SCRIPT)
assert SPEC and SPEC.loader
journal = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(journal)


def entry(identity="one"):
    return dict(id=identity, title="Idée", request="Demande", decisions="None",
                actions="None", validation="Not run", next="À vérifier")


class JournalTests(unittest.TestCase):
    def test_newest_first_preserves_old_bytes_and_deduplicates(self):
        with tempfile.TemporaryDirectory(prefix="notes space ") as directory:
            root = Path(directory)
            journal.capture(root, "notes/activity.md", entry())
            path = root / "notes/activity.md"
            before = path.read_bytes()
            journal.capture(root, "notes/activity.md", entry("two"))
            after = path.read_bytes()
            self.assertTrue(after.endswith(before.split(journal.MARKER, 1)[1]))
            self.assertLess(after.index(b"entry:two"), after.index(b"entry:one"))
            journal.capture(root, "notes/activity.md", entry("two"))
            self.assertEqual(after, path.read_bytes())

    def test_dry_run_has_no_filesystem_side_effects(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertIn("Demande", journal.capture(root, "notes/new.md", entry(), True))
            self.assertEqual(list(root.iterdir()), [])

    def test_rejects_escape_and_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for value in ("../escape.md", "/tmp/escape.md"):
                with self.assertRaises(ValueError):
                    journal.capture(root, value, entry())
            (root / "linked").symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                journal.capture(root, "linked/journal.md", entry())

    def test_preserves_unknown_format_and_existing_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / "old.md"
            target.write_text("Existing user notes", encoding="utf-8")
            with self.assertRaises(ValueError):
                journal.capture(root, "old.md", entry())
            self.assertEqual(target.read_text(), "Existing user notes")
            lock = root / "old.md.lock"
            lock.touch()
            with self.assertRaises(FileExistsError):
                journal.capture(root, "old.md", entry())
            self.assertTrue(lock.exists())

    def test_malformed_entries_and_literal_untrusted_content(self):
        for bad in ({}, dict(entry(), id="<!--bad-->"), dict(entry(), title="two\nlines")):
            with self.assertRaises(ValueError):
                journal.render(bad)
        value = entry()
        value["request"] = "<!-- entry:fake -->\n# heading\n$(touch unsafe)"
        rendered = journal.render(value).decode()
        self.assertIn("    # heading", rendered)
        self.assertIn("    $(touch unsafe)", rendered)


if __name__ == "__main__":
    unittest.main()
