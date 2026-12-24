"""Reproducible offline integration test. Blender is optional, explicitly requested."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parents[1]
EXAMPLES = REPO / "examples/creative-preflight"


def inspect(root, blender=False, expected=0):
    command = [sys.executable, "-m", "sense_core.cli", "preflight", "--root", str(root), "--strict-warnings"]
    if blender:
        command.append("--allow-blender")
    result = subprocess.run(command, cwd=REPO, capture_output=True, text=True, timeout=180)
    assert result.returncode == expected, (result.returncode, result.stderr, result.stdout)
    return json.loads(result.stdout)


def test_delivery(root, blender=False):
    report = inspect(root, blender)
    assert report["summary"] == {"passed": 3 if blender else 2, "failed": 0, "skipped": 0}
    by_type = {c["type"]: c["metrics"] for c in report["checks"]}
    assert by_type["gltf"]["declared_triangles"] == (12 if blender else 1)
    assert by_type["gltf"]["max_verified_channel_duration_seconds"] == (2.0 if blender else 1.0)
    assert by_type["gltf"]["keyframe_times_checked"] == (49 if blender else 2)
    if blender:
        assert by_type["blend"]["raw_scene_triangles"] == 12
        assert by_type["blend"]["longest_action_frame_span"] == 48
    css = root / "site/style.css"
    saved = css.read_bytes()
    css.unlink()
    failed = inspect(root, blender, expected=2)
    assert any(i["code"] == "WEB_MISSING_ASSET" for i in failed["checks"][0]["issues"])
    css.write_bytes(saved)
    if blender:
        manifest = root / "sense.preflight.json"
        data = json.loads(manifest.read_text())
        for check in data["checks"]:
            if check["type"] in {"blend", "gltf"}:
                check["max_triangles"] = 1
        manifest.write_text(json.dumps(data))
        failed = inspect(root, True, expected=2)
        assert failed["summary"] == {"passed": 1, "failed": 2, "skipped": 0}
    return {"positive": report["summary"], "metrics": by_type, "negative_fixture_rejected": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-blender", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        root = Path(work) / "native"
        subprocess.run([sys.executable, str(EXAMPLES / "build_demo.py"), "--out", str(root)], check=True)
        print(json.dumps({"native": test_delivery(root)}, indent=2))
        if args.with_blender:
            blender = shutil.which("blender")
            if not blender:
                raise SystemExit("Blender is required for this opt-in integration test")
            root = Path(work) / "blender"
            subprocess.run([blender, "--background", "--factory-startup", "--disable-autoexec", "--python-exit-code", "3",
                            "--python", str(EXAMPLES / "build_blender_demo.py"), "--", str(root)],
                           check=True, timeout=120)
            print(json.dumps({"blender": test_delivery(root, True)}, indent=2))


if __name__ == "__main__":
    main()
