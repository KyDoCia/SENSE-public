import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from sense_core.audit import audit_project, verify_command
from sense_core.cli import main


class AuditTests(unittest.TestCase):
    def test_map_relevance_redaction_and_exclusions(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            token = "ghp_" + "a" * 36
            (root / "pyproject.toml").write_text("[project]\nname='example'\n")
            (root / "payments.py").write_text("def reconcile():\n    pass\n" + token)
            (root / "test_payments.py").write_text("def test_reconcile(): pass")
            (root / ".env").write_text(token)
            (root / "node_modules").mkdir()
            (root / "node_modules" / "hidden.js").write_text(token)
            with patch("subprocess.run", side_effect=AssertionError("unexpected subprocess")):
                result = audit_project(root, "reconcile")
            self.assertEqual(result["files_scanned"], 3)
            self.assertEqual(result["ecosystems"], ["Python"])
            self.assertEqual(result["test_candidates"], ["test_payments.py"])
            self.assertEqual(result["potential_credential_count"], 1)
            self.assertEqual(result["potential_credential_findings"][0]["line"], 3)
            self.assertEqual(result["relevant_files"][0]["lines"], [1])
            self.assertNotIn(token, json.dumps(result))
            self.assertFalse(result["source_snippets_included"])

    def test_bounded_and_unreadable_input(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for i in range(4):
                (root / f"{i}.txt").write_text("hello")
            (root / "x.txt").write_bytes(b"x" * 131073)
            (root / "y.txt").write_bytes(b"\xff")
            result = audit_project(root, max_files=2)
            self.assertTrue(result["limits_reached"])
            self.assertEqual(result["files_scanned"], 2)
            result = audit_project(root)
            self.assertEqual(result["skipped"]["size_limit"], 1)
            self.assertEqual(result["skipped"]["encoding"], 1)

    def test_symlink_not_followed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "real.txt").write_text("hello")
            try:
                (root / "link.txt").symlink_to(root / "real.txt")
            except OSError:
                self.skipTest("symlinks unavailable")
            result = audit_project(root)
            self.assertEqual(result["skipped"]["symlink"], 1)
            self.assertEqual(result["files_scanned"], 1)

    def test_explicit_verifier(self):
        with tempfile.TemporaryDirectory() as temp:
            self.assertEqual(verify_command(temp, [sys.executable, "-c", "print('private output')"])["status"], "passed")
            self.assertEqual(verify_command(temp, [sys.executable, "-c", "raise SystemExit(7)"])["exit_code"], 7)
            self.assertEqual(verify_command(temp, ["nonexistent-sense-executable"])["status"], "unavailable")
            self.assertEqual(verify_command(temp, [sys.executable, "-c", "import time; time.sleep(4)"], 1)["status"], "timed_out")

    def test_cli_gate_results(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "a.py").write_text("ghp_" + "b" * 36)
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(main(["audit", "--root", temp, "--strict"]), 2)
            self.assertEqual(json.loads(output.getvalue())["potential_credential_count"], 1)
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(main(["audit", "--root", temp, "--verify", sys.executable, "-c", "raise SystemExit(2)"]), 3)
            self.assertEqual(json.loads(output.getvalue())["verification"]["exit_code"], 2)
