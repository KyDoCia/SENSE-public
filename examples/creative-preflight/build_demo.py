"""Generate an original small animated triangle and a website that links it."""
import argparse
import json
from pathlib import Path
import struct


def write_web(root, model_name="model.glb"):
    site = root / "site"
    (site / "assets").mkdir(parents=True)
    (site / "index.html").write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>Asset handoff</title>'
        '<link rel="stylesheet" href="style.css"><main><h1>Animated asset</h1>'
        f'<a href="assets/{model_name}">Download the animated GLB</a></main></html>',
        encoding="utf-8")
    (site / "style.css").write_text("body { color: #222; background: #fff; font: 18px system-ui; }",
                                   encoding="utf-8")


def animated_triangle(times=(0.0, 1.0)):
    raw = struct.pack("<17f", 0, 0, 0, 1, 0, 0, 0, 1, 0, *times, 0, 0, 0, 0, 1, 0)
    doc = {
        "asset": {"version": "2.0", "generator": "SENSE original fixture"}, "scene": 0,
        "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
        "buffers": [{"byteLength": len(raw)}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 36},
                        {"buffer": 0, "byteOffset": 36, "byteLength": 8},
                        {"buffer": 0, "byteOffset": 44, "byteLength": 24}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3", "min": [0, 0, 0], "max": [1, 1, 0]},
            {"bufferView": 1, "componentType": 5126, "count": 2, "type": "SCALAR", "min": list(times[:1]), "max": list(times[1:])},
            {"bufferView": 2, "componentType": 5126, "count": 2, "type": "VEC3"}
        ],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
        "animations": [{"samplers": [{"input": 1, "output": 2, "interpolation": "LINEAR"}],
                        "channels": [{"sampler": 0, "target": {"node": 0, "path": "translation"}}]}]
    }
    return doc, raw


def glb_bytes(doc, raw):
    encoded = json.dumps(doc, separators=(",", ":")).encode()
    encoded += b" " * (-len(encoded) % 4)
    raw += b"\x00" * (-len(raw) % 4)
    return (struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(encoded) + 8 + len(raw))
            + struct.pack("<I4s", len(encoded), b"JSON") + encoded
            + struct.pack("<I4s", len(raw), b"BIN\x00") + raw)


def build(root):
    root.mkdir(parents=True, exist_ok=False)
    write_web(root)
    doc, raw = animated_triangle()
    (root / "site/assets/model.glb").write_bytes(glb_bytes(doc, raw))
    manifest = {"version": 1, "checks": [
        {"type": "web", "path": "site/index.html", "web_root": "site", "max_total_bytes": 20_000, "require_alt": True},
        {"type": "gltf", "path": "site/assets/model.glb", "max_triangles": 100, "require_animation": True}
    ]}
    (root / "sense.preflight.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    build(parser.parse_args().out.resolve())
