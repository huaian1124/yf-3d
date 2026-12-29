"""在独立湖岸工程重开验收后布光、保存和拍摄。"""

import json
import os
from pathlib import Path
import time
import traceback
import unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
phase = os.environ.get("YF_UE_PHASE")
walk = phase in ("views", "surfaces", "plants", "water", "lookout")
record = root / ("views.json" if walk else "capture.json")
if (
    (walk and (str(root) != os.environ.get("YF_WALK_ROOT") or
               not json.loads((root / "walk.json").read_bytes())["success"]))
    or (not walk and (root != Path(__file__).resolve().parent or os.environ.get("YF_UE_PHASE") != "capture"))
    or record.exists()
    or not json.loads((root / "verify.json").read_bytes())["success"]
):
    raise RuntimeError("只在新建并重开验收通过的湖岸工程中拍摄")

levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
if not levels.load_level("/Game/Walk" if walk else "/Game/Shore"):
    raise RuntimeError("无法打开湖岸关卡")
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
folder = root / ("WalkViews" if walk else "Renders")
folder.mkdir()
status = dict(engine=u.SystemLibrary.get_engine_version(), success=False, images=[])
manifest = json.loads((root / "SourceArt/manifest.json").read_bytes())
room = manifest["room"]
if manifest.get("studio"):
    import math
    # 读取导入后的实际厘米边界，包括节点变换，不使用照片估计的尺寸。
    boxes = [a.get_actor_bounds(False) for a in actors.get_all_level_actors()
             if isinstance(a,u.StaticMeshActor) and a.static_mesh_component.static_mesh
             and a.static_mesh_component.static_mesh.get_path_name().startswith("/Game/Assets_Shore/")]
    if not boxes:
        raise RuntimeError("未找到棚拍对象")
    lo = [min(getattr(p,k)-getattr(r,k) for p,r in boxes) for k in "xyz"]
    hi = [max(getattr(p,k)+getattr(r,k) for p,r in boxes) for k in "xyz"]
    x,y,z = [(a+b)/2 for a,b in zip(lo,hi)]
    span = math.dist(lo,hi)
    status["size_cm"] = [round(b-a,4) for a,b in zip(lo,hi)]
    floor = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(x,y,lo[2]-5))
    floor.static_mesh_component.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
    floor.static_mesh_component.set_material(0,u.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
    floor.set_actor_scale3d(u.Vector(span/2,span/2,0.1))
    for light in actors.get_all_level_actors():
        if isinstance(light,u.DirectionalLight):
            light.light_component.set_mobility(u.ComponentMobility.MOVABLE)
            light.set_actor_rotation(u.Rotator(pitch=-46,yaw=-130,roll=0),False)
    fill = actors.spawn_actor_from_class(u.DirectionalLight,u.Vector(0,0,500),u.Rotator(pitch=-34,yaw=48,roll=0))
    fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    fill.light_component.set_intensity(1.9)
    fill.light_component.set_cast_shadows(False)
    floor.set_actor_label("YF_Platform")
    shots=[]
    for label,az,el in (("front",90,25),("angle",58,30),("back",-110,26),("top",90,72)):
        distance=span*1.56
        h=distance*math.cos(math.radians(el))
        pos=(x+h*math.cos(math.radians(az)),y+h*math.sin(math.radians(az)),z+distance*math.sin(math.radians(el)))
        shots.append((label,pos,(-el,az-180),57))
else:
    width, depth, _ = room["size"]
    tx, ty, bx, by = room["bounds"]["table"]
    px = -width * 50
    shots = [
        ("room", (65, depth * 50 - 42, 155), (-5, -98), 84),
        ("inside", (px + 110, 0, 155), (-7, 180), 80),
        ("threshold", (px - 22, 0, 155), (-7, 180), 80),
        ("dock", (px - 165, 51, 152), (-9, -174), 84),
        ("edge", (px - 125, 230, 150), (-12, 136), 78),
        ("opposite", (px - 125, -230, 150), (-12, -136), 78),
        ("column", (px - 80, 275, 150), (-10, 111), 70),
        ("reverse", (px - 460, 0, 155), (-5, 0), 80),
        ("tea", ((tx + bx) * 50 + 51, -(ty + by) * 50 + 105, 110), (-26, -115), 55),
        ("mooring", (px - 461, -16, 103), (-16, -139), 65),
    ]

    if phase == "plants":
        shots = [
            ("orchid", (158, -133, 141), (-16, -44), 52),
            ("petals", (226, -177, 128), (-10, -55), 44),
            ("stand", (198, -92, 106), (-13, -63), 57),
            ("reading", (-77, -15, 155), (-12, -25), 78),
            ("hall", (76, 387, 148), (-17, 115), 72),
            ("reeds", (-19, 423, 98), (-6, 111), 59),
        ]
    if phase == "lookout":
        if not room.get("lookout"):
            raise RuntimeError("需要带观景台的工程")
        shots = [
            ("glasses", (-21,-46,73), (-24,-111), 40),
            ("support", (-38,-48,61), (-5,-77), 46),
            ("bridge", (-1230,0,155), (-6,180), 82),
            ("landing", (-2230,32,155), (-9,180), 87),
            ("seat", (-2670,-245,112), (-4,137), 83),
            ("back", (-3070,-72,155), (-3,0), 68),
            ("scope", (-3145,172,144), (2,-166), 25),
        ]
    if phase == "water":
        # 用同一机位复拍正面、两侧水岸及低角度水线。
        shots = [
            ("column", (px - 80, 275, 150), (-10, 111), 70),
            ("edge", (px - 125, 230, 150), (-12, 136), 78),
            ("opposite", (px - 125, -230, 150), (-12, -136), 78),
            ("dock", (px - 165, 51, 152), (-9, -174), 84),
            ("side", (px - 174, 299, 105), (-10, 91), 70),
            ("low", (px - 414, 92, 90), (-6, -117), 78),
        ]
        status["water"] = next(a.static_mesh_component.get_material(0).get_path_name()
                               for a in actors.get_all_level_actors()
                               if a.get_actor_label().startswith("lake_"))
        status["wet_rocks"] = sum(
            1 for a in actors.get_all_level_actors()
            if isinstance(a, u.StaticMeshActor) and a.get_actor_label().startswith("shore_rock_moss_set_01_")
            and a.static_mesh_component.get_material(0).get_name() == "YF_LakeRock"
        )
    if phase == "surfaces":
        # 标准湖屋使用固定厘米机位，供不同材质版本重复拍摄。
        shots = [
            ("boards", (-492, -19, 79), (-52, 166), 68),
            ("house", (-644, 525, 205), (-5, -32), 74),
            ("post", (-421, 254, 149), (-9, 44), 59),
            ("joint", (-402, 249, 75), (-16, 51), 65),
            ("front", (-420, 59, 149), (-7, 13), 68),
            ("cladding", (-332, 465, 152), (-9, -57), 68),
            ("entry", (63, 223, 152), (-6, 89), 70),
            ("corner", (-531, 330, 143), (-6, -11), 82),
        ]


def light_scene():
    # 针叶和岸坡需要精确保留几何形状，防止回退网格抹平叶片、穿过室内地板。
    for actor in actors.get_all_level_actors():
        if isinstance(actor, u.Light):
            actor.light_component.set_mobility(u.ComponentMobility.MOVABLE)
        if isinstance(actor, u.DirectionalLight):
            sun = actor.light_component
            sun.set_editor_property("atmosphere_sun_light", True)
            sun.set_intensity(6.0)
            sun.set_light_color(u.LinearColor(1, 0.8, 0.62, 1))
        if isinstance(actor, u.SkyLight):
            actors.destroy_actor(actor)
        if not isinstance(actor, u.StaticMeshActor):
            continue
        c = actor.static_mesh_component
        m = c.get_material(0)
        bank = actor.get_actor_label().startswith("bank_")
        if not bank and ("pine_triangles" in status or not m or m.get_name() != "pine_sapling_small_twig"):
            continue
        mesh = c.static_mesh
        ms = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
        opt = ms.get_nanite_settings(mesh)
        if bank:
            status["bank_before"] = mesh.get_num_triangles(0)
            status["bank_nanite"] = opt.get_editor_property("enabled")
        opt.set_editor_property("enabled", False)
        ms.set_nanite_settings(mesh, opt, True)
        if bank:
            status["bank_after"] = mesh.get_num_triangles(0)
            u.log("YF bank " + str(status))
            continue
        status["pine_triangles"] = mesh.get_num_triangles(0)
        for param in m.get_editor_property("texture_parameter_values"):
            if (
                str(param.get_editor_property("parameter_info").get_editor_property("name"))
                == "BaseColorTexture"
            ):
                tex = param.get_editor_property("parameter_value")
                tex.set_editor_property("do_scale_mips_for_alpha_coverage", True)
                tex.set_editor_property("alpha_coverage_thresholds", u.Vector4(0, 0, 0, 0.47))

    task = u.AssetImportTask()
    task.filename = str(root / "SourceArt/Environment.hdr")
    task.destination_path = "/Game/Sky"
    task.destination_name = "YFLake"
    task.automated = True
    task.save = True
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    cube = next((a for a in task.get_objects() if isinstance(a, u.TextureCube)), None)
    if not cube:
        raise RuntimeError("HDR 环境贴图导入失败")
    # 保留全景远山的源分辨率，独立天光仍使用小尺寸光照捕获。
    cube.set_editor_property("max_texture_size", 4096)
    cube.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    if not u.EditorAssetLibrary.save_loaded_asset(cube):
        raise RuntimeError("无法保存湖景贴图设置")
    bp = u.EditorAssetLibrary.load_blueprint_class("/HDRIBackdrop/Blueprints/HDRIBackdrop")
    # 将穹顶自带的地面降到湖面以下，避免挡住栈桥与室内地板。
    sky = actors.spawn_actor_from_class(bp, u.Vector(0, 0, -1800), u.Rotator(pitch=0, yaw=245, roll=0))
    for key, value in [
        ("Cubemap", cube),
        ("Intensity", 0.65),
        ("Size", 340.0),
        ("UseCameraProjection", True),
    ]:
        sky.set_editor_property(key, value)


def setup_cameras():
    cameras = []
    for name, loc, rot, fov in shots:
        cam = actors.spawn_actor_from_class(
            u.CameraActor, u.Vector(*loc), u.Rotator(pitch=rot[0], yaw=rot[1], roll=0)
        )
        cam.set_actor_label(("YF_Review_" if walk else "YF_") + name)
        lens = cam.get_component_by_class(u.CameraComponent)
        lens.set_editor_property("constrain_aspect_ratio", False)
        lens.set_field_of_view(fov)
        cameras.append(cam)
    if not walk and (not levels.save_current_level() or not u.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)):
        raise RuntimeError("灯光和相机存盘失败")
    return cameras


def start_view():
    global started, task, frames
    cam = cameras[len(status["images"])]
    u.get_editor_subsystem(u.UnrealEditorSubsystem).set_level_viewport_camera_info(
        cam.get_actor_location(), cam.get_actor_rotation()
    )
    started = time.monotonic()
    task = None
    frames = 0


def finish():
    u.unregister_slate_post_tick_callback(handle)
    u.EditorPythonScripting.set_keep_python_script_alive(False)
    record.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf8")


def tick(dt):
    global task, frames
    try:
        frames += 1
        elapsed = time.monotonic() - started
        if elapsed > 300:
            raise TimeoutError("等待截图超时")
        if frames < 80 or elapsed < 5:
            return
        index = len(status["images"])
        file = folder / (shots[index][0] + ".png")
        if task is None:
            task = u.AutomationLibrary.take_high_res_screenshot(
                1920, 1080, str(file), cameras[index], delay=1.0
            )
        elif task.is_task_done() and file.is_file() and file.stat().st_size > 0:
            status["images"].append(file.name)
            if len(status["images"]) == len(shots):
                status["success"] = True
                finish()
            else:
                start_view()
    except Exception:
        status["error"] = traceback.format_exc()
        finish()


if not walk and not manifest.get("studio"):
    light_scene()
# 默认漫游角色的球体会遮住靠近出生点的编辑器镜头，只在本次拍摄中隐藏。
if walk:
    for actor in actors.get_all_level_actors():
        if isinstance(actor, u.DefaultPawn) and actor.get_actor_label() == "YF_Walker":
            actor.set_is_temporarily_hidden_in_editor(True)
            actor.set_actor_hidden_in_game(True)
cameras = setup_cameras()
u.SystemLibrary.execute_console_command(world, "r.ExposureOffset 1.15" if manifest.get("studio") else "r.ExposureOffset -0.75")
start_view()
u.EditorPythonScripting.set_keep_python_script_alive(True)
handle = u.register_slate_post_tick_callback(tick)
