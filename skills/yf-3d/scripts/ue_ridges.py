"""把两层远山装入新的 Walk 副本，重开检查世界坐标和网格。"""
import json
import os
from pathlib import Path
import unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
record = root/"ridges.json"
if os.environ.get("YF_RIDGE_ROOT") != str(root) or record.exists():
    raise RuntimeError("需要全新湖岸副本")
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)


def ridges():
    return [a for a in actors.get_all_level_actors() if isinstance(a,u.StaticMeshActor)
            and a.get_actor_label() in ("ridge_0","ridge_1")]


if not levels.load_level("/Game/Walk") or ridges():
    raise RuntimeError("关卡不可用或已存在远山")
source = u.InterchangeManager.create_source_data(str(root/"SourceArt/ridges.glb"))
params = u.ImportAssetParameters(is_automated=True, import_level=levels.get_current_level())
if not u.InterchangeManager.get_interchange_manager_scripted().import_scene("/Game/Ridges",source,params):
    raise RuntimeError("远山导入失败")
if len(ridges()) != 2:
    raise RuntimeError("远山导入数量不符")
cape = next(a for a in actors.get_all_level_actors() if a.get_actor_label()=="cape_110")
surface = cape.static_mesh_component.get_material(0)
if not surface or surface.get_name()!="YF_Ridge":
    raise RuntimeError("无法复用原岬角的扫描地表")
editor = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
for actor in ridges():
    # 两座山的 UV 都跨多个平铺周期，沿用湖岸导入器的全精度设置。
    mesh = actor.static_mesh_component.static_mesh
    settings = editor.get_lod_build_settings(mesh,0)
    if not settings.get_editor_property("bUseFullPrecisionUVs"):
        settings.set_editor_property("bUseFullPrecisionUVs",True)
        editor.set_lod_build_settings(mesh,0,settings)
        if not u.EditorAssetLibrary.save_loaded_asset(mesh,False):
            raise RuntimeError("山坡纹理坐标精度保存失败")
    actor.static_mesh_component.set_material(0,surface)
    actor.set_actor_enable_collision(False)
    actor.static_mesh_component.set_cast_shadow(False)
if not levels.save_current_level() or not u.EditorLoadingAndSavingUtils.save_dirty_packages(True,True):
    raise RuntimeError("远山保存失败")
if not levels.load_level("/Game/Shore") or not levels.load_level("/Game/Walk"):
    raise RuntimeError("重开失败")
bounds = {}
for actor in ridges():
    name = actor.get_actor_label()
    mesh = actor.static_mesh_component.static_mesh
    if not mesh or not editor.get_lod_build_settings(mesh,0).get_editor_property("bUseFullPrecisionUVs"):
        raise RuntimeError("重开后山坡 UV 精度不符")
    p,r = actor.get_actor_bounds(False)
    expected = -10400 if name=="ridge_0" else -13900
    if not (actor.static_mesh_component.get_material(0).get_name()=="YF_Ridge"
            and abs(p.x-expected)<300 and abs(p.y)<5
            and abs(r.y-8000)<5 and p.z-r.z < -82 < p.z+r.z):
        raise RuntimeError("山体位置或尺度异常 "+name+str((p,r)))
    bounds[name] = [round(x,2) for x in (p.x,p.y,p.z,r.x,r.y,r.z)]
if len(bounds)!=2:
    raise RuntimeError("重开后缺少山体")
record.write_text(json.dumps(dict(success=True,bounds_cm=bounds,full_precision_uv=sorted(bounds)),indent=2),"utf8")
