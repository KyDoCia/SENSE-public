"""Explicit Blender example: create an animated cube and export a web GLB."""
import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_demo import write_web

root = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
root.mkdir(parents=True, exist_ok=False)
write_web(root, "cube.glb")
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_cube_add(size=1)
cube = bpy.context.object
cube.name = "SENSE demo cube"
scene = bpy.context.scene
scene.render.fps = 24
scene.frame_start = 1
scene.frame_end = 49
for frame, location in [(1, (0, 0, 0)), (25, (0, 0, 1)), (49, (0, 0, 0))]:
    cube.location = location
    cube.keyframe_insert(data_path="location", frame=frame)
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(root / "scene.blend"))
bpy.ops.export_scene.gltf(filepath=str(root / "site/assets/cube.glb"), export_format="GLB",
                          export_animations=True, export_cameras=False, export_lights=False)
manifest = {"version": 1, "checks": [
    {"type": "web", "path": "site/index.html", "web_root": "site", "max_total_bytes": 1_000_000},
    {"type": "blend", "path": "scene.blend", "max_triangles": 100, "require_animation": True},
    {"type": "gltf", "path": "site/assets/cube.glb", "max_triangles": 100, "require_animation": True}
]}
(root / "sense.preflight.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
