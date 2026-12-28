"""在独立 Blender 进程中仅处理清单里的静态网格。"""

import json
import math
from pathlib import Path
import sys

import bpy
import bmesh
from mathutils.kdtree import KDTree


def fabric(obj, seams):
    """保留包边，按到缝线的距离收紧靠枕；将毯面抬离座垫。"""
    mesh = obj.data
    if mesh.has_custom_normals:
        bpy.context.view_layer.objects.active = obj
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-6)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    if obj.name.startswith("pillow_"):
        tree = KDTree(sum(len(s.data.vertices) for s in seams))
        for seam in seams:
            for v in seam.data.vertices:
                tree.insert(v.co, v.index)
        tree.balance()
        normals = [v.normal.copy() for v in mesh.vertices]
        for v in mesh.vertices:
            x, y, z = v.co
            _, _, dist = tree.find(v.co)
            # 缝线附近和中部都不加褶，避免包边脱落和布面均匀起波。
            weight = min(1, max(0, (dist - 0.008) / 0.035)) * math.exp(-((dist - 0.075) / 0.065)**2)
            phase = 69 * x + 48 * z + 2.1 * math.sin(13 * x - 9 * z) + 16 * y
            v.co += normals[v.index] * (weight * (0.004 * math.sin(phase) - 0.007 * math.exp(-((dist - 0.04) / 0.018)**2)))
    else:
        for v in mesh.vertices:
            # 保持六毫米双层布面的折边与封口共面。
            v.co.z += 0.0098
            v.co.y = v.co.y * 0.98 + 0.008
        for loop in mesh.loops:
            x, y, z = mesh.vertices[loop.vertex_index].co
            mesh.uv_layers.active.data[loop.index].uv = ((x - 0.25) / 0.59, (y + z - 2) / 0.59)
    mesh.update()
    for f in mesh.polygons:
        f.use_smooth = True


folder = Path(sys.argv[-1])
plan = json.loads((folder / "handoff.json").read_bytes())
work = folder / "detail.blend"
if not work.exists():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(folder / "selection.glb"), merge_vertices=True)
    seams = [obj for obj in bpy.context.scene.objects if obj.name.startswith("cord_")]
    if plan["fabric"]:
        for name in plan["objects"]:
            fabric(bpy.data.objects[name], seams)
    bpy.context.scene["yf_source"] = plan["source"]
    bpy.ops.file.pack_all()
    for image in bpy.data.images:
        if image.packed_file:
            image.filepath_raw = "//" + Path(image.filepath).name
    bpy.ops.wm.save_as_mainfile(filepath=str(work), compress=True)

bpy.ops.wm.open_mainfile(filepath=str(work), load_ui=False, use_scripts=False)
if bpy.context.scene.get("yf_source") != plan["source"]:
    raise RuntimeError("源模型与精修工程不匹配")
bpy.ops.object.select_all(action="DESELECT")
for name in plan["objects"]:
    obj = bpy.context.scene.objects[name]
    if obj.type != "MESH" or obj.parent or obj.animation_data or len(obj.material_slots) != 1:
        raise RuntimeError("仅支持独立、单材质、无动画的静态零件 " + name)
    obj.select_set(True)
bpy.ops.export_scene.gltf(
    filepath=str(folder / "detail.glb"), export_format="GLB", use_selection=True, export_yup=True,
    export_apply=True, export_texcoords=True, export_normals=True, export_tangents=False,
    export_animations=False, export_morph=False, export_materials="NONE",
)
print("YF Blender", bpy.app.version_string, list(plan["objects"]))
