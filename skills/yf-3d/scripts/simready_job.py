"""在隔离的 Blender 进程内将单个 SimReady 资产转换成米制静态可见网格。"""

import json
import math
from pathlib import Path
import sys

import bpy
from pxr import Usd, UsdGeom


def repair_tangents(path):
    """保留导出器的切线，仅为退化 UV 产生的零向量建立正交方向。"""
    import numpy as np
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from studio import read_glb, write_glb
    from review import values

    scene, raw = read_glb(path)
    data = bytearray(raw)
    repaired = 0
    for mesh in scene["meshes"]:
        for part in mesh["primitives"]:
            attrs = part["attributes"]
            if "TANGENT" not in attrs:
                if "normalTexture" in scene["materials"][part["material"]]:
                    raise ValueError("法线贴图缺少切线")
                continue
            acc = scene["accessors"][attrs["TANGENT"]]
            view = scene["bufferViews"][acc["bufferView"]]
            if acc["componentType"] != 5126 or acc["type"] != "VEC4" or view.get("byteStride",16) != 16:
                raise ValueError("不支持的切线布局")
            start = view.get("byteOffset",0) + acc.get("byteOffset",0)
            t = np.frombuffer(data,"<f4",acc["count"]*4,start).reshape(-1,4)
            bad = np.linalg.norm(t[:,:3],axis=1) < 1e-6
            if bad.any():
                n = np.array(list(values(scene,data,attrs["NORMAL"])))[bad]
                x = np.cross(n, np.eye(3)[abs(n).argmin(1)])
                t[bad,:3] = x / np.linalg.norm(x,axis=1,keepdims=True)
                repaired += int(bad.sum())
            if not np.allclose(np.linalg.norm(t[:,:3],axis=1),1,atol=0.0004) or not np.all(abs(t[:,3])==1):
                raise ValueError("切线无效")
    if repaired:
        write_glb(path,scene,data)
    return repaired


def extent(objects):
    coords = [o.matrix_world @ v.co for o in objects for v in o.data.vertices]
    return [max(p[i] for p in coords) - min(p[i] for p in coords) for i in range(3)]


def check_size(a, b):
    if not all(math.isfinite(x) and x > 0 and math.isclose(x, y, abs_tol=0.0001, rel_tol=0.002)
               for x, y in zip(a, b)):
        raise ValueError(f"三轴尺寸不匹配 {a} / {b}")


def convert(path, out, size, keep_ratio):
    stage = Usd.Stage.Open(str(path))
    root = stage.GetDefaultPrim()
    if not root:
        raise ValueError("缺少默认 USD 对象")
    meta = stage.GetRootLayer().customLayerData.get("SimReady_Metadata", {})
    axes = str(UsdGeom.GetStageUpAxis(stage))
    meters = UsdGeom.GetStageMetersPerUnit(stage)
    bounds = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ["default", "render"])
    dims = [float(x) * meters for x in bounds.ComputeWorldBound(root).ComputeAlignedRange().GetSize()]
    if axes == "Y":
        dims[1], dims[2] = dims[2], dims[1]
    expected = 0
    for prim in Usd.PrimRange(root, Usd.TraverseInstanceProxies()):
        if prim.IsA(UsdGeom.Mesh):
            mesh = UsdGeom.Imageable(prim)
            if mesh.ComputePurpose() in ("default", "render") and mesh.ComputeVisibility() != "invisible":
                expected += 1
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # 展开 USD 实例，防止原型与实例重复导出。排除物理代理和不可见的引导网格。
    bpy.ops.wm.usd_import(
        filepath=str(path), import_lights=False, import_cameras=False, import_curves=False,
        import_skeletons=False, import_blendshapes=False, import_volumes=False, import_points=False,
        import_shapes=False, import_guide=False, import_proxy=False, import_render=True,
        import_visible_only=True, import_usd_preview=True, support_scene_instancing=False, read_mesh_colors=False,
        apply_unit_conversion_scale=True,
    )
    parts = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if not parts or len(parts) != expected:
        raise ValueError(f"可见网格数量不符 USD {expected} / Blender {len(parts)}")
    check_size(extent(parts), dims)
    # 先记录所有世界矩阵，再解除父级，保留零件间的位置和原点。
    matrices = [o.matrix_world.copy() for o in parts]
    for i, (obj, matrix) in enumerate(zip(parts, matrices)):
        obj.parent = None
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        obj.data.transform(matrix)
        if matrix.to_3x3().determinant() < 0:
            obj.data.flip_normals()
        obj.matrix_world.identity()
        obj.name = obj.data.name = f"sr_{i:03d}_{obj.name}"[:62]
        if not obj.data.uv_layers or not obj.data.materials or any(m is None for m in obj.data.materials):
            raise ValueError("缺少 UV 或材质 " + obj.name)
    for obj in list(bpy.context.scene.objects):
        if obj.type != "MESH":
            bpy.data.objects.remove(obj, do_unlink=True)
    # 按材质槽核对贴图。原本只有常数颜色的玻璃不能按缺图处理。
    bindings = {}
    for mat in {m for obj in parts for m in obj.data.materials}:
        shader = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not shader:
            raise ValueError("没有可转换的 USD Preview Surface " + mat.name)
        fields = []
        for channel, key in (("Base Color","baseColorTexture"), ("Normal","normalTexture"),
                             ("Roughness","metallicRoughnessTexture"), ("Metallic","metallicRoughnessTexture")):
            if shader.inputs[channel].is_linked and key not in fields:
                fields.append(key)
        alpha = shader.inputs["Alpha"]
        bindings[mat.name] = dict(maps=fields, alpha=alpha.is_linked or alpha.default_value < 0.999)
    sources = {}
    for img in bpy.data.images:
        if img.source != "FILE":
            continue
        origin = Path(bpy.path.abspath(img.filepath)).resolve()
        if not origin.is_relative_to(path.parent.resolve()) or not origin.is_file() or min(img.size) < 1:
            raise ValueError("贴图缺失或超出素材范围 " + img.name)
        w, h = img.size
        sources[img.name] = dict(original=[w,h], space=img.colorspace_settings.name)
        if max(w,h) > size:
            img.scale(max(1, round(w * size / max(w,h))), max(1, round(h * size / max(w,h))))
        img.pack()
        img.filepath_raw = "//" + origin.name
    if not sources:
        raise ValueError("未导入贴图，请检查 USD Preview Surface 或 MDL 兼容性")
    original = sum(len(poly.vertices) - 2 for obj in parts for poly in obj.data.polygons)
    if keep_ratio < 1:
        # 保存非破坏式修改器，导出时才应用，源 USD 和 Blender 原网格保留。
        for obj in parts:
            mod = obj.modifiers.new("实时减面", "DECIMATE")
            mod.ratio = keep_ratio
            mod.use_collapse_triangulate = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"asset.blend"), compress=True)
    bpy.ops.export_scene.gltf(
        filepath=str(out/"model.glb"), export_format="GLB", export_yup=True, export_texcoords=True,
        export_normals=True, export_tangents=True, export_animations=False, export_morph=False,
        export_skins=False, export_cameras=False, export_lights=False, export_apply=keep_ratio < 1,
    )
    fixed = repair_tangents(out/"model.glb")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(out/"model.glb"))
    objects = [o for o in bpy.context.scene.objects if o.type=="MESH"]
    if len(objects) != expected:
        raise ValueError("重导后可见网格数量改变")
    dims_back = extent(objects)
    check_size(dims_back, dims)
    details = dict(
        original_triangles=original, keep_ratio=keep_ratio, repaired_tangents=fixed, blender=bpy.app.version_string, up_axis=axes, meters_per_unit=meters,
        category=meta.get("category"), source_mass_kg=meta.get("mass"),
        source_rigid_bodies=meta.get("rigid_body_count"), visual_meshes=expected,
        materials=bindings, source_size_mm=[round(d*1000,3) for d in dims],
        glb_size_mm=[round(d*1000,3) for d in dims_back], images=sources,
    )
    (out/"geometry.json").write_text(json.dumps(details, indent=2, allow_nan=False), encoding="utf8")


source, target, limit, ratio = sys.argv[-4:]
convert(Path(source), Path(target), int(limit), float(ratio))
