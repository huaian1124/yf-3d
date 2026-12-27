"""仅在新建的 YFShore 工程中执行。由 ue_stage.py 分别启动导入与重开验收。"""

import json
import os
from pathlib import Path
import traceback
import unreal

root = Path(__file__).resolve().parent
mode = os.environ.get("YF_UE_PHASE")
if (
    mode not in ("import", "verify")
    or Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).resolve() != root
):
    raise RuntimeError("请通过 ue_stage.py 在独立工程中执行")
result = root / (mode + ".json")
if result.exists():
    raise RuntimeError("验收记录已存在")
levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
manifest = json.loads((root / "SourceArt/manifest.json").read_bytes())


def load(name):
    level = "/Game/" + name
    if mode == "verify":
        if not levels.load_level(level):
            raise RuntimeError("重开关卡失败 " + level)
    else:
        if not levels.new_level(level):
            raise RuntimeError("无法创建关卡 " + level)
        manager = unreal.InterchangeManager.get_interchange_manager_scripted()
        source = unreal.InterchangeManager.create_source_data(str(root / "SourceArt" / (name + ".glb")))
        params = unreal.ImportAssetParameters(is_automated=True, import_level=levels.get_current_level())
        if not manager.import_scene("/Game/Assets_" + name, source, params):
            raise RuntimeError("Interchange 导入失败 " + name)
        if name == "Shore":
            lights = actors.get_all_level_actors()
            if not any(isinstance(a, unreal.DirectionalLight) for a in lights):
                sun = actors.spawn_actor_from_class(
                    unreal.DirectionalLight,
                    unreal.Vector(0, 0, 600),
                    unreal.Rotator(pitch=-35, yaw=40, roll=0),
                )
                sun.get_component_by_class(unreal.DirectionalLightComponent).set_intensity(4.0)
            if not any(isinstance(a, unreal.SkyAtmosphere) for a in lights):
                actors.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0))
            if not any(isinstance(a, unreal.SkyLight) for a in lights):
                sky = actors.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 400))
                sky.get_component_by_class(unreal.SkyLightComponent).recapture_sky()
        if not levels.save_current_level() or not unreal.EditorLoadingAndSavingUtils.save_dirty_packages(
            True, True
        ):
            raise RuntimeError("保存关卡或资源失败 " + name)
    meshes = []
    instances = 0
    for actor in actors.get_all_level_actors():
        for comp in actor.get_components_by_class(unreal.StaticMeshComponent):
            mesh = comp.get_editor_property("static_mesh")
            if mesh and mesh.get_path_name().startswith("/Game/"):
                meshes.append(mesh)
                instances += (
                    comp.get_instance_count()
                    if isinstance(comp, unreal.InstancedStaticMeshComponent)
                    else 1
                )
    if not meshes:
        raise RuntimeError("未发现导入的静态网格")
    return meshes, instances


def check_uv(meshes):
    """逐项回读标记网格的 LOD0 设置，避免仅在编辑器会话中生效。"""
    wanted = set(manifest.get("full_precision_uv", []))
    found = {}
    editor = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    for mesh in meshes:
        key = mesh.get_name()
        if key not in wanted or key in found:
            continue
        settings = editor.get_lod_build_settings(mesh, 0)
        if mode == "import" and not settings.get_editor_property("bUseFullPrecisionUVs"):
            settings.set_editor_property("bUseFullPrecisionUVs", True)
            editor.set_lod_build_settings(mesh, 0, settings)
            if not unreal.EditorAssetLibrary.save_loaded_asset(mesh, False):
                raise RuntimeError("无法保存全精度 UV " + key)
        found[key] = editor.get_lod_build_settings(mesh, 0).get_editor_property("bUseFullPrecisionUVs")
    if set(found) != wanted or not all(found.values()):
        raise RuntimeError("全精度 UV 回读异常 " + str((wanted, found)))
    return sorted(found)


status = {"phase": mode, "success": False, "engine": unreal.SystemLibrary.get_engine_version()}
try:
    if mode == "import" and any(p.suffix in (".umap", ".uasset") for p in (root / "Content").rglob("*")):
        raise RuntimeError("只允许向空工程首次导入")
    probe, count = load("Scale")
    extent = probe[0].get_bounds().box_extent
    size = sorted([extent.x * 2, extent.y * 2, extent.z * 2])
    status["scale_cm"] = size
    if count != 1 or max(abs(a - b) for a, b in zip(size, manifest["scale_cm"])) > 0.1:
        raise RuntimeError("标尺尺寸异常，停止批量导入")
    meshes, count = load("Shore")
    status.update(instances=count, unique_meshes=len(set(m.get_path_name() for m in meshes)))
    if count != manifest["instances"]:
        raise RuntimeError("导入实例数量与 GLB 不符，请核对合并及缺失对象")
    status["full_precision_uv"] = check_uv(meshes)
    status["success"] = True
except Exception:
    status["error"] = traceback.format_exc()
    raise
finally:
    result.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf8")
