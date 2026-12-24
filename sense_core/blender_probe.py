"""Executed inside explicitly authorized headless Blender, not imported by SENSE."""
import json
from pathlib import Path
import sys

import bpy


def inspect(root):
    scene = bpy.context.scene
    meshes = [obj for obj in scene.objects if obj.type == "MESH"]
    counts = {}
    triangles = 0
    for obj in meshes:
        mesh = obj.data
        key = mesh.as_pointer()
        if key not in counts:
            mesh.calc_loop_triangles()
            counts[key] = len(mesh.loop_triangles)
        triangles += counts[key]
    actions = list(bpy.data.actions)
    spans = []
    for action in actions:
        if getattr(action, "is_empty", False):
            continue
        # curve_frame_range is based on actual stored keys rather than manual action bounds.
        bounds = getattr(action, "curve_frame_range", action.frame_range)
        if bounds[1] > bounds[0]:
            spans.append(float(bounds[1] - bounds[0]))
    missing = unverified = 0
    for image in bpy.data.images:
        if image.source not in {"FILE", "SEQUENCE", "MOVIE", "TILED"}:
            continue
        if image.packed_file or len(image.packed_files):
            continue
        if image.source != "FILE" or not image.filepath:
            unverified += 1
            continue
        try:
            path = Path(bpy.path.abspath(image.filepath, library=image.library)).resolve()
            if not path.is_relative_to(root):
                unverified += 1
            elif not path.is_file():
                missing += 1
        except (OSError, ValueError, RuntimeError):
            unverified += 1
    return {"blender_version": bpy.app.version_string, "scene_objects": len(scene.objects),
            "mesh_objects": len(meshes), "raw_scene_triangles": triangles,
            "stored_actions": len(actions), "actions_with_frame_span": len(spans),
            "longest_action_frame_span": max(spans, default=0.0),
            "missing_images": missing, "unverified_images": unverified}


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    if len(args) != 2:
        raise ValueError("probe expects project root and isolated output path")
    root, output = Path(args[0]).resolve(strict=True), Path(args[1])
    output.write_text(json.dumps(inspect(root)), encoding="utf-8")
