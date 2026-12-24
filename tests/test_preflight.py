import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from sense_core.preflight import CheckError, preflight

DEMO_PATH = Path(__file__).resolve().parents[1] / "examples/creative-preflight/build_demo.py"
spec = importlib.util.spec_from_file_location("creative_fixture", DEMO_PATH)
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)


class CreativePreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "demo"
        demo.build(self.root)
        self.manifest = self.root / "sense.preflight.json"
        self.model = self.root / "site/assets/model.glb"
        self.html = self.root / "site/index.html"

    def check(self):
        return preflight(self.root, self.manifest.name)

    def edit_manifest(self, update):
        doc = json.loads(self.manifest.read_text())
        update(doc["checks"])
        self.manifest.write_text(json.dumps(doc))

    def codes(self, index):
        return {i["code"] for i in self.check()["checks"][index]["issues"]}

    def test_native_demo_and_no_source_changes(self):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        r = self.check()
        self.assertTrue(r["passed"])
        self.assertEqual(r["summary"], {"passed": 2, "failed": 0, "skipped": 0})
        m = r["checks"][1]["metrics"]
        self.assertEqual(m["declared_triangles"], 1)
        self.assertEqual(m["keyframe_times_checked"], 2)
        self.assertEqual(m["max_verified_channel_duration_seconds"], 1.0)
        self.assertEqual(before, {p: p.read_bytes() for p in before})

    def test_missing_nested_stylesheet_dependency(self):
        (self.root / "site/style.css").write_text('@import "nested.css";')
        (self.root / "site/nested.css").write_text('body { background: url("missing.png"); }')
        self.assertIn("WEB_MISSING_ASSET", self.codes(0))
        self.assertFalse(self.check()["passed"])

    def test_unsafe_paths_and_external_not_fetched(self):
        self.html.write_text('<img alt="" src="../../secret"><img alt="" src="https://example.invalid/p.png">')
        r = self.check()["checks"][0]
        self.assertIn("WEB_UNSAFE_REFERENCE", {i["code"] for i in r["issues"]})
        self.assertEqual(r["metrics"]["external_references_not_fetched"], 1)

    def test_symlink(self):
        try:
            (self.root / "site/link.css").symlink_to(self.root / "site/style.css")
        except OSError:
            self.skipTest("symlink creation unavailable")
        self.html.write_text('<link rel="stylesheet" href="link.css">')
        self.assertIn("WEB_UNSAFE_REFERENCE", self.codes(0))

    def test_alt_and_byte_budget(self):
        self.html.write_text('<img src="style.css">')
        self.edit_manifest(lambda c: c[0].update(max_asset_bytes=1, max_total_bytes=1))
        self.assertTrue({"WEB_IMAGE_ALT", "WEB_ASSET_BUDGET", "WEB_TOTAL_BUDGET"} <= self.codes(0))

    def test_gltf_keyframe_order_nan_negative(self):
        for times in ((1., 0.), (0., float("nan")), (-1., 0.), (1., 1.)):
            with self.subTest(times=times):
                self.model.write_bytes(demo.glb_bytes(*demo.animated_triangle(times)))
                r = self.check()["checks"][1]
                self.assertEqual(r["status"], "failed")
                self.assertIn("timestamps", r["issues"][0]["detail"])

    def test_glb_truncation(self):
        self.model.write_bytes(self.model.read_bytes()[:-4])
        self.assertIn("CHECK_INCOMPLETE", self.codes(1))

    def test_buffer_view_and_output_count(self):
        for field, index, key, val in (("bufferViews", 0, "byteLength", 1000), ("accessors", 2, "count", 1)):
            with self.subTest(field=field):
                doc, data = demo.animated_triangle()
                doc[field][index][key] = val
                self.model.write_bytes(demo.glb_bytes(doc, data))
                self.assertEqual(self.check()["checks"][1]["status"], "failed")

    def test_triangle_and_animation_budget(self):
        doc, data = demo.animated_triangle()
        doc["meshes"][0]["primitives"] *= 2
        doc["animations"] = []
        self.model.write_bytes(demo.glb_bytes(doc, data))
        self.edit_manifest(lambda c: c[1].update(max_triangles=1, max_total_bytes=1))
        self.assertTrue({"GLTF_TRIANGLE_BUDGET", "GLTF_ANIMATION_REQUIRED", "GLTF_TOTAL_BUDGET"} <= self.codes(1))

    def test_external_gltf_buffer(self):
        doc, data = demo.animated_triangle()
        doc["buffers"][0]["uri"] = "model.bin"
        gltf = self.model.with_suffix(".gltf")
        gltf.write_text(json.dumps(doc))
        bin_file = gltf.with_suffix(".bin")
        bin_file.write_bytes(data)
        self.edit_manifest(lambda c: c[1].update(path="site/assets/model.gltf"))
        self.assertTrue(self.check()["passed"])
        bin_file.unlink()
        self.assertEqual(self.check()["checks"][1]["status"], "failed")

    def test_blender_opt_in_required(self):
        (self.root / "scene.blend").write_bytes(b"not a scene")
        self.edit_manifest(lambda c: c.append({"type": "blend", "path": "scene.blend"}))
        with patch("sense_core.preflight.subprocess.run") as run:
            report = self.check()
            run.assert_not_called()
        self.assertFalse(report["passed"])
        self.assertEqual(report["summary"]["skipped"], 1)

    def test_invalid_manifest(self):
        self.edit_manifest(lambda c: c[1].update(require_animation="yes"))
        with self.assertRaises(CheckError):
            self.check()

    def test_cli_status(self):
        args = [sys.executable, "-m", "sense_core.cli", "preflight", "--root", str(self.root)]
        self.assertEqual(subprocess.run(args, capture_output=True).returncode, 0)
        self.model.unlink()
        self.assertEqual(subprocess.run(args, capture_output=True).returncode, 2)
        self.manifest.write_text("{}")
        self.assertEqual(subprocess.run(args, capture_output=True).returncode, 1)


if __name__ == "__main__":
    unittest.main()
