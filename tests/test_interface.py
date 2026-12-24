"""Executable contracts for four SENSE Interface P0 capabilities."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from sense_interface import (
    analyze_image, build_interface, compare_images, contrast_ratio,
    plan_layout, validate_spec
)

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "interface" / "studs-simulator.json"
try:
    from PIL import Image
except ImportError:
    Image = None


def basic_spec():
    return {
        "name": "Test HUD",
        "theme": {"surface": "#101828", "text": "#ffffff", "accent": "#38bdf8"},
        "protected_areas": [{"x": .4, "y": .3, "width": .2, "height": .3}],
        "components": [
            {"id": "counter", "kind": "stat", "label": "Coins: 100",
             "region": "top-left", "width": 140, "height": 50, "priority": 10},
            {"id": "open", "kind": "button", "label": "Open", "region": "top-right",
             "width": 90, "height": 54,
             "action": {"type": "toggle", "target": "panel"}},
            {"id": "panel", "kind": "panel", "label": "Shop", "region": "center",
             "layer": "overlay", "width": 220, "height": 160,
             "compact_width": 210, "initially_visible": False},
            {"id": "walk", "kind": "button", "label": "Walk",
             "region": "bottom-center", "width": 120, "height": 60},
            {"id": "progress", "kind": "progress", "label": "40%",
             "value": .4, "region": "bottom-left", "width": 150, "height": 34}
        ]
    }


def overlap(a, b):
    return (a["x"] < b["x"]+b["width"] and b["x"] < a["x"]+a["width"]
            and a["y"] < b["y"]+b["height"] and b["y"] < a["y"]+a["height"])


class InterfaceSpecTests(unittest.TestCase):
    def test_valid_specs(self):
        validate_spec(basic_spec())
        validate_spec(json.loads(EXAMPLE.read_text(encoding="utf-8")))

    def test_duplicate_ids_rejected(self):
        spec = basic_spec()
        spec["components"].append(dict(spec["components"][0]))
        with self.assertRaises(ValueError):
            validate_spec(spec)

    def test_invalid_target_rejected(self):
        spec = basic_spec()
        spec["components"][1]["action"]["target"] = "does-not-exist"
        with self.assertRaises(ValueError):
            validate_spec(spec)

    def test_invalid_color_rejected(self):
        spec = basic_spec()
        spec["theme"]["surface"] = "#xyz"
        with self.assertRaises(ValueError):
            validate_spec(spec)

    def test_protected_center_and_nonoverlap(self):
        result = plan_layout(basic_spec(), 960, 540)
        self.assertTrue(result["valid"], result["required_unplaced"])
        hud = [a for a in result["components"] if a["layer"] == "hud"]
        for i, a in enumerate(hud):
            for b in hud[i+1:]:
                self.assertFalse(overlap(a, b), (a["id"], b["id"]))
            for protected in result["protected_areas"]:
                self.assertFalse(overlap(a, protected), a["id"])

    def test_unplaceable_required_is_reported(self):
        spec = basic_spec()
        spec["components"][0]["width"] = 600
        result = plan_layout(spec, 320, 500)
        self.assertFalse(result["valid"])
        self.assertIn("counter", result["required_unplaced"])

    def test_hidden_modals_share_position(self):
        spec = basic_spec()
        spec["components"].append({"id": "other-panel", "kind": "panel",
            "label": "Pets", "region": "center", "layer": "overlay", "width": 220,
            "height": 160, "initially_visible": False})
        result = plan_layout(spec, 420, 780)
        self.assertTrue(result["valid"], result["unplaced"])
        items = {a["id"]: a for a in result["components"]}
        self.assertEqual((items["panel"]["x"] + items["panel"]["width"]/2,
                          items["panel"]["y"] + items["panel"]["height"]/2),
                         (items["other-panel"]["x"] + items["other-panel"]["width"]/2,
                          items["other-panel"]["y"] + items["other-panel"]["height"]/2))


class ComponentEngineeringTests(unittest.TestCase):
    def test_outputs_are_real_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest = build_interface(basic_spec(), directory, (960,540), (390,844))
            self.assertEqual(manifest["artifacts"],
                             ["index.html", "SENSE_UI.rbxmx", "layout.json"])
            html = (Path(directory) / "index.html").read_text(encoding="utf-8")
            self.assertIn('data-action="toggle"', html)
            self.assertIn("aria-valuenow", html)
            self.assertIn("disabled", html)
            self.assertIn("sense-compact", html)
            xml = (Path(directory) / "SENSE_UI.rbxmx").read_text(encoding="utf-8")
            parsed = ET.fromstring(xml)
            classes = [item.attrib["class"] for item in parsed.iter("Item")]
            self.assertIn("ScreenGui", classes)
            self.assertIn("TextButton", classes)
            self.assertIn("UICorner", classes)
            self.assertIn("LocalScript", classes)
            self.assertNotIn("Instance.new", xml)
            self.assertIn("Activated:Connect", xml)
            self.assertTrue(any("walk" in warning for warning in manifest["warnings"]))

    def test_html_escaping(self):
        spec = basic_spec()
        spec["components"][0]["label"] = '<script>alert("x")</script>'
        with tempfile.TemporaryDirectory() as directory:
            build_interface(spec, directory, (960,540), (390,844))
            html = (Path(directory) / "index.html").read_text(encoding="utf-8")
            self.assertIn("&lt;script&gt;", html)
            self.assertNotIn('<script>alert("x")</script>', html)

    def test_progress_rejects_invalid_values(self):
        spec = basic_spec()
        spec["components"][-1]["value"] = 5
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                build_interface(spec, directory)

    def test_complete_example_builds_without_required_overflow(self):
        spec = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            manifest = build_interface(spec, directory)
            self.assertTrue((Path(directory) / "SENSE_UI.rbxmx").is_file())
            self.assertEqual(json.loads((Path(directory) / "layout.json").read_text())
                             ["desktop"]["required_unplaced"], [])
            self.assertEqual(manifest["unplaced"]["compact"][0]["optional"], True)

    def test_cli_build_and_doctor(self):
        with tempfile.TemporaryDirectory() as directory:
            process = subprocess.run(
                [sys.executable, "-m", "sense_interface", "build",
                 str(EXAMPLE), "--out", directory],
                cwd=ROOT, capture_output=True, text=True, timeout=30)
            self.assertEqual(process.returncode, 0, process.stderr)
            check = subprocess.run([sys.executable, "-m", "sense_interface", "doctor"],
                                   cwd=ROOT, capture_output=True, text=True, timeout=10)
            self.assertEqual(check.returncode, 0, check.stderr)
            self.assertIn("layout_and_generation", check.stdout)


class VisualTests(unittest.TestCase):
    def test_token_contrast(self):
        self.assertEqual(contrast_ratio("#ffffff", "#000000"), 21.0)
        self.assertEqual(contrast_ratio("#123456", "#123456"), 1.0)
        with self.assertRaises(ValueError):
            contrast_ratio("#xyz", "#FFFFFF")

    @unittest.skipUnless(Image, "Pillow optional dependency not installed")
    def test_screenshot_analysis(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "reference.png"
            image = Image.new("RGB", (32,32), "#111111")
            for y in range(16):
                for x in range(16): image.putpixel((x,y),(255,0,0))
            image.save(path)
            result = analyze_image(str(path))
            self.assertEqual(result["width"], 32)
            self.assertEqual(len(result["zones"]), 9)
            self.assertTrue(result["dominant_colors_approx"])

    @unittest.skipUnless(Image, "Pillow optional dependency not installed")
    def test_visual_regression_and_ignored_region(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ref = Image.new("RGB", (10,10), "white")
            actual = ref.copy()
            actual.putpixel((0,0), (0,0,0))
            ref.save(root / "ref.png")
            actual.save(root / "actual.png")
            results = compare_images(str(root / "ref.png"), str(root / "actual.png"),
                                     str(root / "diff.png"))
            self.assertEqual(results["changed_pixels"], 1)
            self.assertEqual(results["changed_fraction"], .01)
            self.assertTrue((root / "diff.png").is_file())
            ignored = compare_images(str(root / "ref.png"), str(root / "actual.png"),
                                     ignore_regions=[[0,0,2,2]])
            self.assertEqual(ignored["changed_pixels"], 0)

    @unittest.skipUnless(Image, "Pillow optional dependency not installed")
    def test_dimensions_cannot_be_silently_resized(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)
            Image.new("RGB", (8,8)).save(p / "a.png")
            Image.new("RGB", (9,8)).save(p / "b.png")
            with self.assertRaises(ValueError):
                compare_images(str(p / "a.png"), str(p / "b.png"))


if __name__ == "__main__":
    unittest.main()
