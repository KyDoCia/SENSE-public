import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from sense_core import changes
from sense_core.browser import asset, manifest_check


class ChangesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        (self.root / "a.txt").write_bytes(b"old\r\n")
        (self.root / "b.txt").write_bytes(b"original")
        self.manifest = {"version": 1, "files": [
            {"path": "a.txt", "before_sha256": changes.digest(b"old\r\n"), "content": "new\n"},
            {"path": "b.txt", "before_sha256": changes.digest(b"original"), "content": "other"},
            {"path": "c.txt", "before_sha256": None, "content": "created"}]}

    def test_preview_apply_and_rollback(self):
        changes.plan(self.root, self.manifest)
        self.assertFalse((self.root / ".sense").exists())
        result = changes.apply(self.root, self.manifest)
        self.assertEqual(result["status"], "applied")
        self.assertEqual((self.root / "a.txt").read_bytes(), b"new\n")
        self.assertEqual((self.root / "c.txt").read_text(), "created")
        for _ in range(2):
            self.assertEqual(changes.rollback(self.root, result["id"])["status"], "rolled_back")
        self.assertEqual((self.root / "a.txt").read_bytes(), b"old\r\n")
        self.assertFalse((self.root / "c.txt").exists())

    def test_partial_write_recovery(self):
        original = changes.write_file
        def injected(path, *args):
            if path.name == "b.txt":
                raise OSError("injected failure")
            original(path, *args)
        with patch.object(changes, "write_file", side_effect=injected):
            result = changes.apply(self.root, self.manifest)
        self.assertEqual(result["status"], "recovery_required")
        self.assertEqual((self.root / "a.txt").read_bytes(), b"new\n")
        with self.assertRaises(ValueError):
            changes.apply(self.root, {"version": 1, "files": [{"path": "z.txt", "before_sha256": None, "content": "new"}]})
        self.assertEqual(changes.rollback(self.root, result["id"])["status"], "rolled_back")
        self.assertEqual((self.root / "a.txt").read_bytes(), b"old\r\n")

    def test_process_exit_after_first_write_recovers(self):
        import json, subprocess, sys
        code = """import json, os, sys
from pathlib import Path
from sense_core import changes
original = changes.write_file
def kill_after_write(*args):
    original(*args)
    os._exit(77)
changes.write_file = kill_after_write
changes.apply(Path(sys.argv[1]), json.loads(sys.argv[2]))
"""
        result = subprocess.run([sys.executable, "-c", code, str(self.root), json.dumps(self.manifest)], check=False)
        self.assertEqual(result.returncode, 77)
        with changes.journal(self.root) as db:
            identifier, status = db.execute("SELECT id,status FROM changes").fetchone()
        self.assertEqual(status, "prepared")
        self.assertEqual((self.root / "a.txt").read_bytes(), b"new\n")
        self.assertEqual(changes.rollback(self.root, identifier)["status"], "rolled_back")
        self.assertEqual((self.root / "a.txt").read_bytes(), b"old\r\n")

    def test_conflict_does_not_rollback_other_files(self):
        result = changes.apply(self.root, self.manifest)
        (self.root / "b.txt").write_text("human edit")
        self.assertEqual(changes.rollback(self.root, result["id"])["status"], "conflict")
        self.assertEqual((self.root / "a.txt").read_bytes(), b"new\n")
        self.assertEqual((self.root / "b.txt").read_text(), "human edit")

    def test_drift_rejected_before_any_write(self):
        (self.root / "b.txt").write_text("new")
        with self.assertRaises(ValueError):
            changes.apply(self.root, self.manifest)
        self.assertEqual((self.root / "a.txt").read_bytes(), b"old\r\n")
        self.assertFalse((self.root / ".sense").exists())

    def test_unsafe_and_duplicate_paths(self):
        for name in ("../a.txt", "/a.txt", ".env", "nested/.git/config", "credentials.json", "a.key", "a\\b", "a.txt:stream"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                changes.path_for(self.root, name)
        self.manifest["files"].append(self.manifest["files"][0])
        with self.assertRaises(ValueError):
            changes.plan(self.root, self.manifest)

    def test_symlink_hardlink_and_journal(self):
        (self.root / "alias.txt").symlink_to(self.root / "a.txt")
        with self.assertRaises(ValueError):
            changes.path_for(self.root, "alias.txt")
        import os
        os.link(self.root / "a.txt", self.root / "hard.txt")
        with self.assertRaises(ValueError):
            changes.path_for(self.root, "a.txt")
        (self.root / ".sense").symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            with changes.journal(self.root):
                pass

    def test_browser_asset_policy(self):
        (self.root / "index.html").write_text("<h1>OK</h1>")
        self.assertEqual(asset(self.root, "http://sense.test/index.html")[0], b"<h1>OK</h1>")
        for url in ("https://example.com", "http://sense.test:99/index.html", "http://sense.test/%2e%2e/a.txt", "http://sense.test/.env", "http://sense.test/a.txt"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                asset(self.root, url)

    def test_browser_manifest(self):
        m = {"version": 1, "entry": "index.html", "viewports": [{"width": 375, "height": 800}], "steps": [{"action": "click", "selector": "button"}]}
        manifest_check(m)
        m["steps"][0]["action"] = "evaluate"
        with self.assertRaises(ValueError):
            manifest_check(m)
