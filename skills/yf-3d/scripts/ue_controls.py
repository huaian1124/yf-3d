"""只在新建副本的 Walk 关卡中安装灯控，重开核对每个零件。"""
import json
import os
from pathlib import Path
import unreal as u

root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
result=root/"controls.json"
if (os.environ.get("YF_SWITCH_ROOT")!=str(root) or result.exists() or
        not json.loads((root/"walk.json").read_bytes()).get("lookout")):
    raise RuntimeError("需要全新标准湖屋漫游副本")
labels=json.loads(os.environ["YF_SWITCH_LABELS"])
levels=u.get_editor_subsystem(u.LevelEditorSubsystem)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)


def parts():
    return {a.get_actor_label():a for a in actors.get_all_level_actors()
            if isinstance(a,u.StaticMeshActor) and a.get_actor_label() in labels}


if not levels.load_level("/Game/Walk") or parts():
    raise RuntimeError("关卡不可用或已经安装灯控")
source=u.InterchangeManager.create_source_data(str(root/"SourceArt/controls.glb"))
params=u.ImportAssetParameters(is_automated=True,import_level=levels.get_current_level())
if not u.InterchangeManager.get_interchange_manager_scripted().import_scene("/Game/Controls",source,params):
    raise RuntimeError("灯控导入失败")
added=parts()
if set(added)!=set(labels):
    raise RuntimeError("缺少灯控组件 "+str(set(labels)-set(added)))
for name,a in added.items():
    a.set_actor_enable_collision(False)
    if name.startswith(("key_","pilot_","spring_")):
        a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    if name.startswith("pilot_"):
        a.set_actor_hidden_in_game(True)
# 为五处灯罩建立可调发光材质，关闭后只保留环境受光。
lib=u.MaterialEditingLibrary
mat=u.AssetToolsHelpers.get_asset_tools().create_asset(
    "GlassDiffuser","/Game/Controls",u.Material,u.MaterialFactoryNew())
if not mat:
    raise RuntimeError("无法新建灯罩材质")
base=lib.create_material_expression(mat,u.MaterialExpressionConstant3Vector)
base.set_editor_property("constant",u.LinearColor(.42,.32,.18,1))
glow=lib.create_material_expression(mat,u.MaterialExpressionVectorParameter)
glow.set_editor_property("parameter_name","LampGlow")
glow.set_editor_property("default_value",u.LinearColor(0,0,0,1))
for source,slot in [(base,u.MaterialProperty.MP_BASE_COLOR),(glow,u.MaterialProperty.MP_EMISSIVE_COLOR)]:
    if not lib.connect_material_property(source,"",slot):
        raise RuntimeError("灯罩材质连接失败")
lib.recompile_material(mat)
all_actors={a.get_actor_label():a for a in actors.get_all_level_actors()}
lamps=json.loads(os.environ["YF_LIGHTS"])
for name,cfg in lamps.items():
    for label in cfg["fixtures"]:
        c=all_actors[label].static_mesh_component
        c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_cast_shadow(False)
        c.set_material(0,mat)
    for i,pos in enumerate(cfg["positions"]):
        light=all_actors[name] if i==0 else actors.spawn_actor_from_class(u.PointLight,u.Vector(*pos))
        light.set_actor_label(name if i==0 else name+"_Pair")
        bulb=light.get_component_by_class(u.PointLightComponent)
        bulb.set_mobility(u.ComponentMobility.MOVABLE)
        light.set_actor_location(u.Vector(*pos),False,True)
        bulb.set_cast_shadows(False)
        bulb.set_intensity(cfg["power"])
        bulb.set_attenuation_radius(cfg["radius"])
        bulb.set_light_color(u.LinearColor(1,.60,.28,1))
        bulb.set_editor_property("source_radius",5.)
        bulb.set_visibility(False)
if not levels.save_current_level() or not u.EditorLoadingAndSavingUtils.save_dirty_packages(True,True):
    raise RuntimeError("无法保存灯控")
if not levels.load_level("/Game/Shore") or not levels.load_level("/Game/Walk"):
    raise RuntimeError("灯控重开失败")
saved=parts()
if set(saved)!=set(labels) or not all(a.static_mesh_component.static_mesh for a in saved.values()):
    raise RuntimeError("重开后灯控数量不符")
reopened={a.get_actor_label():a for a in actors.get_all_level_actors()}
for name,cfg in lamps.items():
    for i,pos in enumerate(cfg["positions"]):
        lamp=reopened[name if i==0 else name+"_Pair"]
        if max(abs(getattr(lamp.get_actor_location(),axis)-value) for axis,value in zip("xyz",pos))>0.05:
            raise RuntimeError("灯光重开后位置不符 "+name)
    for label in cfg["fixtures"]:
        if reopened[label].static_mesh_component.get_material(0).get_name()!="GlassDiffuser":
            raise RuntimeError("灯罩材质重开不符 "+label)
result.write_text(json.dumps(dict(success=True,labels=sorted(saved),lights=lamps),indent=2),"utf8")
