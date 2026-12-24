from pathlib import Path
import io
from contextlib import redirect_stdout, redirect_stderr
import tempfile
import unittest
from unittest.mock import patch
import importlib.util

from sense_core.team import registry, select_role, plan, run, main
from sense_core.ecosystem import ModelTarget
from sense_core.creative import build

DEMO = Path(__file__).resolve().parents[1] / "examples/creative-preflight/build_demo.py"
spec = importlib.util.spec_from_file_location("creative_fixture", DEMO)
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class AgentTests(unittest.TestCase):
    def test_registry(self):
        r = registry()
        self.assertEqual(set(r), {"engineering", "interface", "creative", "review"})
        self.assertEqual(len(set(x for m in r.values() for x in m["integrations"])), 8)

    def test_route(self):
        for task, role in [("Crie um modelo 3D no Blender e Sculta", "creative"),
                           ("Crie um website frontend", "interface"),
                           ("Corrija o backend e API", "engineering"),
                           ("Faça auditoria de segurança", "review"), ("hmm", "engineering")]:
            self.assertEqual(select_role(task), role)
        self.assertEqual(select_role("Blender", "review"), "review")

    def test_plan_offline(self):
        with patch("sense_core.team.chat") as call:
            self.assertEqual(plan("Blender", review=True)["stages"], ["creative", "review"])
            call.assert_not_called()

    def test_two_stages(self):
        target = ModelTarget("ollama", "local-test")
        response = {"text": "unverified proposal", "verified": False}
        with patch("sense_core.team.chat", return_value=response) as call:
            result = run("Build a website", [target], review=True)
        self.assertEqual(call.call_count, 2)
        self.assertIn("untrusted_previous_proposal", call.call_args_list[1].args[1])
        self.assertFalse(result["verified"])
        self.assertFalse(result["tools_executed_from_response"])

    def test_graph_permission_and_gateway(self):
        with redirect_stderr(io.StringIO()), patch("sense_core.team.graph_query") as query, patch("sense_core.team.chat") as chat:
            self.assertEqual(main(["run","Review","--target","ollama:test","--graph-root","."]), 1)
            self.assertEqual(main(["run","Review","--target","omniroute:test"]), 1)
            query.assert_not_called()
            chat.assert_not_called()

    def test_graph_explicit_plan(self):
        with redirect_stdout(io.StringIO()), patch("sense_core.team.graph_query", return_value="reviewed graph") as query:
            self.assertEqual(main(["plan", "backend", "--graph-root", "."]), 0)
            query.assert_called_once()


class CreativeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "fixture"
        fixture.build(self.root)

    def test_output_collision(self):
        existing = self.root / "site"
        with self.assertRaises(ValueError):
            build(self.root, "site/assets/model.glb", "site")
        self.assertTrue(existing.is_dir())

    def test_output_traversal(self):
        with self.assertRaises(ValueError):
            build(self.root, "site/assets/model.glb", "../escape")

    def test_missing_blender_does_not_publish(self):
        with patch("sense_core.creative.shutil.which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "Blender"):
                build(self.root, "site/assets/model.glb", "delivery")
        self.assertFalse((self.root / "delivery").exists())

    def test_invalid_glb_no_blender_execution(self):
        (self.root / "site/assets/model.glb").write_bytes(b"not glb")
        with patch("sense_core.creative.shutil.which", return_value="/fake/blender"), patch("sense_core.creative.subprocess.run") as proc:
            with self.assertRaises(ValueError):
                build(self.root, "site/assets/model.glb", "delivery")
        proc.assert_not_called()
        self.assertFalse((self.root / "delivery").exists())

    def test_sculta_failure_no_delivery(self):
        (self.root / "source.sculta").write_text("shape = box(1,1,1)")
        with patch("sense_core.creative.shutil.which", return_value="/fake/blender"), patch("sense_core.creative.sculta_export", side_effect=RuntimeError("export failed")):
            with self.assertRaises(RuntimeError):
                build(self.root, "source.sculta", "delivery")
        self.assertFalse((self.root / "delivery").exists())


if __name__ == "__main__":
    unittest.main()
