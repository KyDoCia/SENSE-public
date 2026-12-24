"""Trusted, fixed Blender worker: import GLB, optionally add a turntable, export."""
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

source, destination, spin = sys.argv[sys.argv.index("--") + 1:]
destination = Path(destination)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=source)
scene = bpy.context.scene
meshes = [o for o in scene.objects if o.type == "MESH" and len(o.data.polygons)]
if not meshes:
    raise RuntimeError("imported asset contains no polygon mesh")
if spin == "yes":
    # Preserve imported hierarchy and world transforms. Rotate only the common pivot.
    bpy.context.view_layer.update()
    corners = [mesh.matrix_world @ Vector(corner) for mesh in meshes for corner in mesh.bound_box]
    center = (Vector(tuple(min(v[i] for v in corners) for i in range(3))) +
              Vector(tuple(max(v[i] for v in corners) for i in range(3)))) / 2
    roots = [o for o in scene.objects if o.parent is None]
    pivot = bpy.data.objects.new("SENSE Turntable", None)
    scene.collection.objects.link(pivot)
    pivot.location = center
    bpy.context.view_layer.update()
    for obj in roots:
        world = obj.matrix_world.copy()
        obj.parent = pivot
        obj.matrix_world = world
    scene.render.fps = 24
    scene.render.fps_base = 1
    scene.frame_start, scene.frame_end = 1, 49
    pivot.rotation_mode = "XYZ"
    for frame, angle in ((1, 0), (25, math.pi), (49, 2 * math.pi)):
        pivot.rotation_euler.z = angle
        pivot.keyframe_insert(data_path="rotation_euler", frame=frame)
    # Constant angular speed; exporter samples rotations into glTF.
    action = pivot.animation_data.action
    if hasattr(action, "fcurves"):
        for curve in action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"
    scene.frame_set(1)
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(destination / "scene.blend"))
bpy.ops.export_scene.gltf(filepath=str(destination / "model.glb"), export_format="GLB",
                          export_animations=True, export_cameras=False, export_lights=False)
