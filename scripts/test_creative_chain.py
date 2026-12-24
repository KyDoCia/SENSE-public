"""Live integration: use real Sculta + Blender, no mock or implicit installation."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parents[1]


def main():
    for tool in ("sculta", "blender"):
        if not shutil.which(tool):
            raise SystemExit(f"{tool} must be installed on PATH")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        source = root / "box.sculta"
        shutil.copyfile(REPO / "examples/sculta/box.sculta", source)
        before = source.read_bytes()
        args = [sys.executable, "-m", "sense_core.cli", "creative", "build",
                "box.sculta", "delivery", "--root", temp, "--spin", "--allow-blender"]
        done = subprocess.run(args, cwd=REPO, capture_output=True, text=True, timeout=300)
        assert done.returncode == 0, done.stderr
        report = json.loads(done.stdout)
        assert report["producer"] == "sculta+blender"
        assert report["preflight"]["summary"] == {"passed": 2, "failed": 0, "skipped": 0}
        assert source.read_bytes() == before
        assert report["source_sha256"] == hashlib.sha256(before).hexdigest()
        metrics = report["preflight"]["checks"][1]["metrics"]
        assert metrics["declared_triangles"] == 12
        assert metrics["max_verified_channel_duration_seconds"] == 2.0
        assert metrics["keyframe_times_checked"] >= 3
        assert (root / "delivery/scene.blend").is_file()
        assert (root / "delivery/model.glb").is_file()
        # Collision and impossible budget fail without replacing prior output.
        prior = (root / "delivery/model.glb").read_bytes()
        assert subprocess.run(args, cwd=REPO, capture_output=True, timeout=300).returncode != 0
        assert (root / "delivery/model.glb").read_bytes() == prior
        args[6] = "rejected"
        args.extend(["--max-triangles", "1"])
        assert subprocess.run(args, cwd=REPO, capture_output=True, timeout=300).returncode != 0
        assert not (root / "rejected").exists()
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
