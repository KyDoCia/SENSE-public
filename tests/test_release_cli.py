import json
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from unittest.mock import patch

from sense_core.cli import benchmark, demo, install_skills, main, read_context
from sense_core import ContextGateway


class ReleaseCLITests(unittest.TestCase):
    def test_late_match_and_budget(self):
        docs = {"a": "unrelated " * 1000 + "needle evidence"}
        result = ContextGateway.select("needle", docs, max_chars=50)
        self.assertIn("needle evidence", result["a"])
        self.assertLessEqual(len(result["a"]), 50)
        self.assertEqual(ContextGateway.select("needle", docs, max_chars=0), {})

    def test_benchmark_is_repeatable_and_retrieves_all_markers(self):
        result = benchmark()
        self.assertEqual(result, benchmark())
        self.assertEqual(result["hits"], result["total_cases"])
        self.assertLess(result["selected_chars"], result["full_context_chars"])
        self.assertFalse(result["model_tokens_measured"])

    def test_demo_permission_boundary(self):
        result = demo()
        self.assertEqual(result["without_permission"]["status"], "blocked")
        self.assertEqual(result["with_permission"]["status"], "unverified")
        self.assertFalse(result["model_invoked"])

    def test_context_explicit_files_and_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.txt").write_text("needle evidence", encoding="utf-8")
            (root / ".env").write_text("secret", encoding="utf-8")
            (root / "large.txt").write_bytes(b"a" * 131_073)
            (root / "binary.txt").write_bytes(b"\x00")
            self.assertEqual(read_context(root, ["a.txt"]), {"a.txt": "needle evidence"})
            for name in ("../outside", str(root / "a.txt"), ".env", "large.txt", "binary.txt"):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    read_context(root, [name])

    def test_symlinks_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.txt").write_text("inside", encoding="utf-8")
            try:
                (root / "link.txt").symlink_to(root / "a.txt")
            except OSError:
                self.skipTest("symlinks not available")
            with self.assertRaises(ValueError):
                read_context(root, ["link.txt"])
            (root / ".agents").symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                install_skills(root, "codex", True)

    def test_install_preview_apply_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for target, directory in (("claude", ".claude"), ("codex", ".agents")):
                preview = install_skills(root, target)
                self.assertFalse(preview["applied"])
                self.assertFalse((root / directory).exists())
                result = install_skills(root, target, True)
                self.assertTrue(result["applied"])
                self.assertEqual(len(result["skills"]), 6)
                self.assertTrue((root / directory / "skills/context-intelligence/references/CAPSULE.md").is_file())
                with self.assertRaises(FileExistsError):
                    install_skills(root, target, True)

    def test_installer_copies_only_documentation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            origin = root / "source" / "example"
            origin.mkdir(parents=True)
            (origin / "SKILL.md").write_text("---\nname: example\ndescription: Test skill\n---\n", encoding="utf-8")
            (origin / "unknown.py").write_text("raise RuntimeError()", encoding="utf-8")
            with patch("sense_core.cli.skills_root", return_value=origin.parent):
                install_skills(root, "codex", True)
            self.assertTrue((root / ".agents/skills/example/SKILL.md").is_file())
            self.assertFalse((root / ".agents/skills/example/unknown.py").exists())

    def test_cli_doctor_does_not_invoke_network(self):
        with patch("http.client.HTTPConnection", side_effect=AssertionError("network")), redirect_stdout(StringIO()) as stdout:
            self.assertEqual(main(["doctor"]), 0)
        self.assertFalse(json.loads(stdout.getvalue())["network_checked"])

    def test_cli_invalid_budget(self):
        with redirect_stderr(StringIO()):
            self.assertEqual(main(["context", "needle", "--file", "a", "--max-chars", "0"]), 1)
