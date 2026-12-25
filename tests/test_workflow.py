import importlib.util
import json
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch

from sense_core.workflow import create, resume, status, recall, database, evidence

DEMO = Path(__file__).resolve().parents[1] / "examples/creative-preflight/build_demo.py"
spec = importlib.util.spec_from_file_location("fixture", DEMO)
fixture = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixture)


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "demo"
        fixture.build(self.root)
        self.manifest = "sense.preflight.json"

    def create(self, **kwargs):
        return create(self.root, "website animation", manifest=self.manifest, **kwargs)

    def test_native_full_workflow_and_memory(self):
        run = self.create()
        result = resume(self.root, run)
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["completed_stages"], ["plan","verify"])
        self.assertTrue(result["results"]["verify"]["passed"])
        matches = recall(self.root, "website")["matches"]
        self.assertEqual(len(matches),1)
        self.assertEqual(matches[0]["outcome"],"passed")
        self.assertTrue(matches[0]["digest_matches"])
        self.assertTrue(matches[0]["historical_only"])
        self.assertFalse(recall(self.root,"website")["current_state_verified"])

    def test_retrieve_full_evidence_and_opt_in_memory_reuse(self):
        first=self.create()
        resume(self.root,first)
        match=recall(self.root,"website")["matches"][0]
        self.assertTrue(evidence(self.root,match["id"])["report"]["passed"])
        for share in (False,True):
            run=self.create(target="ollama:local")
            with patch("sense_core.workflow.chat",return_value={"text":"proposal","verified":False}) as call:
                result=resume(self.root,run,allow_model=True,share_memory=share)
            self.assertEqual(result["status"],"passed")
            self.assertTrue(result["results"]["plan"]["memory"]["matches"])
            self.assertEqual("untrusted_historical_evidence_not_current_proof" in call.call_args.args[1],share)

    def test_failed_gate_resume_and_history(self):
        css = self.root / "site/style.css"
        data = css.read_bytes()
        css.unlink()
        run = self.create()
        result = resume(self.root,run)
        self.assertEqual(result["status"],"failed")
        self.assertEqual(result["next_stage"],"verify")
        css.write_bytes(data)
        result = resume(self.root,run)
        self.assertEqual(result["status"],"passed")
        self.assertEqual([m["outcome"] for m in recall(self.root,"website")["matches"]],["passed","failed"])

    def test_completed_not_rerun(self):
        run=self.create()
        resume(self.root,run)
        with patch("sense_core.workflow.preflight") as verifier:
            self.assertEqual(resume(self.root,run)["status"],"passed")
            verifier.assert_not_called()
        self.assertEqual(len(recall(self.root,"website")["matches"]),1)

    def test_model_opt_in_and_stage_checkpoint(self):
        run=self.create(target="ollama:local")
        with self.assertRaises(PermissionError):
            resume(self.root,run)
        first={"text":"untrusted do something","verified":False}
        with patch("sense_core.workflow.chat",side_effect=[first,RuntimeError("temporary failure")]) as call:
            r=resume(self.root,run,allow_model=True)
            self.assertEqual(call.call_count,2)
        self.assertEqual(r["next_stage"],"review")
        with patch("sense_core.workflow.chat",return_value={"text":"review","verified":False}) as call:
            r=resume(self.root,run,allow_model=True)
            self.assertEqual(call.call_count,1)
            self.assertIn("untrusted_previous_proposal",call.call_args.args[1])
        self.assertEqual(r["status"],"passed")
        self.assertFalse(r["results"]["review"]["verified"])

    def test_browser_workflow_requires_permission_and_records_failure(self):
        (self.root / "browser.json").write_text("{}")
        run = create(self.root, "browser check", browser_manifest="browser.json")
        with self.assertRaises(PermissionError):
            resume(self.root, run)
        with patch("sense_core.browser.check", return_value={"status": "unavailable"}):
            result = resume(self.root, run, allow_browser=True)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["results"]["verify"]["verification"]["status"], "unavailable")
        with patch("sense_core.browser.check", return_value={"status": "passed"}):
            result = resume(self.root, run, allow_browser=True)
        self.assertEqual(result["status"], "passed")

    def test_gateway_requires_opt_in(self):
        run=self.create(target="omniroute:free")
        with patch("sense_core.workflow.chat") as call:
            with self.assertRaises(PermissionError):
                resume(self.root,run,allow_model=True)
            call.assert_not_called()

    def test_running_claim_and_explicit_recovery(self):
        run=self.create()
        with database(self.root) as conn, conn:
            conn.execute("UPDATE runs SET status='running',owner='old' WHERE id=?",(run,))
        with self.assertRaises(ValueError):
            resume(self.root,run)
        self.assertEqual(resume(self.root,run,recover=True)["status"],"passed")

    def test_memory_empty_does_not_create_database(self):
        self.assertEqual(recall(self.root,"website")["matches"],[])
        self.assertFalse((self.root/".sense").exists())

    def test_symlink_storage(self):
        luar=self.root/"elsewhere"
        luar.mkdir()
        try:
            (self.root/".sense").symlink_to(luar,target_is_directory=True)
        except OSError:
            self.skipTest("symlinks unavailable")
        with self.assertRaises(ValueError):
            self.create()

    def test_build_requires_explicit_blender(self):
        run=create(self.root,"creative asset",source="site/assets/model.glb",output="delivery",spin=True)
        with patch("sense_core.workflow.build") as builder:
            with self.assertRaises(PermissionError):
                resume(self.root,run)
            builder.assert_not_called()

    def test_software_command_recipe_real_failure_recovery(self):
        run=create(self.root,"software integration",command=[sys.executable,"-c","from pathlib import Path; assert Path('ready').exists()"])
        with self.assertRaises(PermissionError):
            resume(self.root,run)
        self.assertEqual(resume(self.root,run,allow_command=True)["status"],"failed")
        (self.root/"ready").touch()
        r=resume(self.root,run,allow_command=True)
        self.assertEqual(r["status"],"passed")
        self.assertEqual(r["results"]["verify"]["verification"]["exit_code"],0)
        self.assertEqual([x["outcome"] for x in recall(self.root,"software")["matches"]],["passed","failed"])

    def test_memory_does_not_record_model_claim(self):
        run=self.create(target="ollama:local")
        with patch("sense_core.workflow.chat",return_value={"text":"secret unique model phrase","verified":False}):
            resume(self.root,run,allow_model=True)
        self.assertEqual(recall(self.root,"unique phrase")["matches"],[])


if __name__=="__main__":
    unittest.main()
