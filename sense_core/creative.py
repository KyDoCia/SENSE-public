"""Opt-in Sculta / GLB -> Blender -> verified editable scene and engine-ready GLB."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from .ecosystem import IntegrationError, sculta_export
from .preflight import CheckError, entry_path, gltf_check, local_path, preflight, positive_int


def digest(path):
    with path.open("rb") as stream:
        h = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
        return h.hexdigest()


def build(root, source, output, *, spin=False, max_triangles=100000, timeout=120):
    """Run trusted files only. Publish a new directory only after all gates pass."""
    root = Path(root).resolve(strict=True)
    source_path = entry_path(root, source)
    if source_path.suffix.lower() not in {".sculta", ".glb"}:
        raise ValueError("source must be .sculta or .glb")
    if not root.is_dir() or not 1 <= timeout <= 300:
        raise ValueError("invalid root or timeout")
    positive_int(max_triangles, "triangle budget", minimum=1)
    if not isinstance(output, str) or any(c in output for c in "?#\\:"):
        raise ValueError("output must be a plain relative directory path")
    final = local_path(root, root, output)
    if final is None or final == root or final.exists() or not final.parent.is_dir():
        raise ValueError("choose a new output directory within the project")
    blender = shutil.which("blender")
    if not blender:
        raise IntegrationError("Blender executable not installed")
    max_source = 128_000 if source_path.suffix.lower() == ".sculta" else 100_000_000
    if source_path.stat().st_size > max_source:
        raise ValueError("source asset exceeds size limit")
    before = digest(source_path)
    with tempfile.TemporaryDirectory(prefix=".sense-creative-", dir=root) as temp:
        stage = Path(temp)
        model = source_path
        if source_path.suffix.lower() == ".sculta":
            model = stage / "sculta.glb"
            sculta_export(root, str(source_path.relative_to(root)), str(model.relative_to(root)))
        input_report = {"issues": [], "error_count": 0, "warning_count": 0, "issues_truncated": False}
        gltf_check(root, model, {"max_triangles": max_triangles}, input_report)
        if input_report["error_count"] or input_report["warning_count"] or not input_report["metrics"]["declared_triangles"]:
            raise CheckError("source GLB failed strict structural or geometry check")
        products = stage / "products"
        products.mkdir()
        command = [blender, "--background", "--factory-startup", "--disable-autoexec",
                   "--python-exit-code", "3", "--python", str(Path(__file__).with_name("blender_build.py")),
                   "--", str(model), str(products), "yes" if spin else "no"]
        try:
            p = subprocess.run(command, cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=timeout, shell=False, check=False)
        except subprocess.TimeoutExpired as exc:
            raise IntegrationError("Blender build timed out") from exc
        if p.returncode:
            raise IntegrationError("Blender build failed; no delivery published")
        manifest = {"version": 1, "checks": [
            {"type": "blend", "path": "scene.blend", "max_triangles": max_triangles, "require_animation": spin},
            {"type": "gltf", "path": "model.glb", "max_triangles": max_triangles, "require_animation": spin}]}
        (products / "sense.preflight.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        report = preflight(products, "sense.preflight.json", allow_blender=True, timeout=timeout)
        if not report["passed"] or report["total_warnings"]:
            codes = [i["code"] for check in report["checks"] for i in check["issues"]]
            raise CheckError("output preflight failed: " + ", ".join(codes))
        if not all(c["metrics"].get("raw_scene_triangles", c["metrics"].get("declared_triangles", 0)) > 0
                   for c in report["checks"]):
            raise CheckError("exported asset has no mesh triangles")
        if digest(source_path) != before:
            raise CheckError("source changed during build")
        files = ["scene.blend", "model.glb", "sense.preflight.json"]
        evidence = {"version": 1, "producer": "sculta+blender" if model != source_path else "blender",
                    "source_sha256": before,
                    "source_glb_metrics": input_report["metrics"], "preflight": report,
                    "artifacts": {name: {"bytes": (products / name).stat().st_size,
                                         "sha256": digest(products / name)} for name in files}}
        (products / "report.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        files.append("report.json")
        # Exclusive directory reservation; never overwrite an existing delivery.
        final.mkdir(exist_ok=False)
        created = []
        try:
            for name in files:
                target = final / name
                with target.open("xb") as out, (products / name).open("rb") as inp:
                    created.append(target)
                    shutil.copyfileobj(inp, out)
        except BaseException:
            for target in created:
                target.unlink(missing_ok=True)
            try:
                final.rmdir()
            except OSError:
                pass
            raise
    return {"status": "passed", "output": str(final.relative_to(root)), **evidence}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, prog="sense creative")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("build")
    p.add_argument("source", help="trusted original .sculta or .glb")
    p.add_argument("output", help="new relative output directory")
    p.add_argument("--root", default=".")
    p.add_argument("--spin", action="store_true", help="add 2-second turntable animation")
    p.add_argument("--max-triangles", type=int, default=100000)
    p.add_argument("--timeout", type=int, default=120)
    p.add_argument("--allow-blender", action="store_true", required=True,
                   help="authorize trusted local Blender execution (not sandboxed)")
    args = parser.parse_args(argv)
    try:
        report = build(args.root, args.source, args.output, spin=args.spin,
                       max_triangles=args.max_triangles, timeout=args.timeout)
        print(json.dumps(report, indent=2, ensure_ascii=True))
        return 0
    except (ValueError, OSError, IntegrationError, TypeError, OverflowError, RecursionError) as exc:
        print(f"SENSE: {exc}", file=sys.stderr)
        return 1
