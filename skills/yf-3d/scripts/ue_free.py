"""用 UE 默认飞行 Pawn 和隐藏碰撞体限定人眼高度与步行范围。"""

import json
import sys
from pathlib import Path
import unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
room = json.loads((root / "SourceArt/manifest.json").read_bytes())["room"]
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
if not (root / "verify.json").is_file() or u.EditorAssetLibrary.does_asset_exist("/Game/Walk"):
    raise RuntimeError("请使用尚未生成 Walk 的湖岸工程副本")
if not levels.load_level("/Game/Route"):
    raise RuntimeError("请先生成 Route")
w, d, h = [v * 100 for v in room["size"]]
x, y = w / 2, d / 2
gap = room["shore"]["opening"] * 100
for a in actors.get_all_level_actors():
    if isinstance(a, u.LevelSequenceActor):
        actors.destroy_actor(a)
    elif a.get_actor_label().startswith(("sash_", "slider_")):
        p = a.get_actor_location()
        a.set_actor_location(u.Vector(p.x, p.y + gap, p.z), False, True)
    elif a.get_actor_label().startswith(("entry_", "doorstrip_")):
        a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
        p = a.get_actor_location()
        a.set_actor_location(u.Vector(p.x + 132, p.y, p.z), False, True)

cube = u.load_asset("/Engine/BasicShapes/Cube")
count = 0


def block(label, l, f, r, b, z=150, height=300):
    global count
    if r <= l or b <= f:
        raise RuntimeError(label)
    a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector((l + r) / 2, (f + b) / 2, z))
    a.set_actor_label("Guard_" + label)
    c = a.static_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(cube)
    a.set_actor_scale3d(u.Vector((r - l) / 100, (b - f) / 100, height / 100))
    c.set_cast_shadow(False)
    c.set_visibility(False)
    c.set_collision_profile_name("BlockAll")
    a.set_actor_hidden_in_game(True)
    count += 1


for name, (l, f, r, t) in room["bounds"].items():
    block(name, l * 100, -t * 100, r * 100, -f * 100)
block("back", -x - 10, -y - 10, x + 10, -y)
block("east", x, -y, x + 10, y + 280)
block("hall_left", -x, y, 2, y + 13)
block("hall_right", 128, y, x, y + 13)
block("hall_end", -x, y + 277, x, y + 287)
block("bench", -108, y + 218, 108, y + 277)
block("west", -x - 10, y, -x, y + 277)
block("window_left", -x - 18, -y, -x, -gap / 2)
block("window_right", -x - 18, gap / 2, -x, y)
block("south", -x - 380, y - 10, -x, y + 10)
block("north", -x - 380, -y - 10, -x, -y + 10)
block("pier_left", -x - 1060, -y, -x - 270, -82)
block("pier_right", -x - 1060, 82, -x - 270, y)
if room.get("lookout"):
    # 端部的两条回栏封闭台肩，左右侧栏与原来的中心通道在接缝处重叠。
    for sign, name in ((-1,"left"),(1,"right")):
        block("neck_"+name,-2180,min(sign*82,sign*320),-1380,max(sign*82,sign*320))
        block("edge_"+name,-3180,sign*313-6,-2170,sign*313+6)
        block("seat_"+name,-2784,sign*257-34,-2556,sign*257+34)
    block("scope",-3128,153,-3050,191)
    block("end",-3180,-320,-3155,320)
    # 开门时门禁停在固定窗后，运行中随活动扇同步移动。
    block("gate",-349,gap/2,-340,1.5*gap)
    for label,loc,pitch,yaw,fov in (
        ("Read",(-21,-46,73),-24,-111,40),
        ("SeatA",(-2670,-245,112),-4,137,83),
        ("SeatB",(-2670,245,112),-4,-137,83),
        ("Scope",(-3145,172,144),2,-166,25),
    ):
        cam = actors.spawn_actor_from_class(u.CameraActor, u.Vector(*loc),u.Rotator(pitch=pitch,yaw=yaw,roll=0))
        cam.set_actor_label("View_"+label)
        cam.camera_component.set_field_of_view(fov)
        cam.camera_component.set_editor_property("constrain_aspect_ratio",False)
    for label,loc,intensity,radius in (
        ("ReadLamp",(196,-215,150),950,305),("DeckLamp",(-386,-30,232),1450,620),
        ("WestLamp",(-2730,0,230),2000,610),
    ):
        light=actors.spawn_actor_from_class(u.PointLight,u.Vector(*loc))
        light.set_actor_label(label)
        bulb=light.get_component_by_class(u.PointLightComponent)
        bulb.set_mobility(u.ComponentMobility.MOVABLE)
        bulb.set_cast_shadows(False)
        bulb.set_intensity(intensity)
        bulb.set_light_color(u.LinearColor(1,.60,.28,1))
        bulb.set_attenuation_radius(radius)
        bulb.set_visibility(False)
    left=-3195
else:
    block("end", -x - 1070, -82, -x - 1038, 82)
    left=-x-1090
# 默认 Pawn 碰撞球半径为 35 cm，限制上下漂移。
block("lower", left, -y - 20, x + 20, y + 310, 109, 20)
block("upper", left, -y - 20, x + 20, y + 310, 201, 20)
start = u.Vector(65, y - 42, 155)
direction = u.Rotator(pitch=-5, yaw=-98, roll=0)
pawn = actors.spawn_actor_from_class(u.DefaultPawn, start, direction)
pawn.set_editor_property("auto_possess_player", u.AutoReceiveInput.PLAYER0)
move = pawn.get_component_by_class(u.FloatingPawnMovement)
move.set_editor_property("max_speed", 165.0)
move.set_editor_property("acceleration", 700.0)
move.set_editor_property("deceleration", 900.0)
pawn.set_actor_label("YF_Walker")
editor.set_level_viewport_camera_info(start, direction)
if not u.EditorLoadingAndSavingUtils.save_map(editor.get_editor_world(), "/Game/Walk"):
    raise RuntimeError("保存 Walk 失败")
if not levels.load_level("/Game/Walk"):
    raise RuntimeError("不能重新打开 Walk")
world = editor.get_editor_world()
pawn = next(a for a in actors.get_all_level_actors() if a.get_actor_label() == "YF_Walker")


def trace(start, end):
    hit = u.SystemLibrary.sphere_trace_single(
        world,
        u.Vector(*start),
        u.Vector(*end),
        35.0,
        u.TraceTypeQuery.TRACE_TYPE_QUERY1,
        False,
        [pawn],
        u.DrawDebugTrace.NONE,
        True,
    )
    return bool(hit)


tests = {
    "glass_passage": not trace((-x + 60, 0, 155), (-x - 125, 0, 155)),
    "pier": not trace((-x - 120, 0, 155), (-x - 980, 0, 155)),
    "pier_end": trace((-x - 980, 0, 155), (-x - 1120, 0, 155)),
    "pier_side": trace((-x - 550, 0, 155), (-x - 550, 160, 155)),
    "table": trace((0, 115, 155), (0, -74, 155)),
    "ceiling": trace((65, y - 42, 155), (65, y - 42, 260)),
}
if room.get("lookout"):
    tests.update(
        pier_end=trace((-3000,0,155),(-3210,0,155)),
        extension=not trace((-1270,0,155),(-3040,0,155)),
        crossing=not trace((-2380,-245,155),(-2380,245,155)),
        seat_a=trace((-2670,-90,155),(-2670,-286,155)),
        seat_b=trace((-2670,90,155),(-2670,286,155)),
        scope=trace((-2930,172,155),(-3130,172,155)),
        boundary=trace((-2410,170,155),(-2410,335,155)),
        neck=trace((-1650,0,155),(-1650,125,155)),
    )
# 新增的落地资产也要在重开关卡后验证阻挡体，而非只统计数量。
for name, (l, f, r, t) in room["bounds"].items():
    if name.startswith("sr_"):
        center = ((l+r)*50, -(f+t)*50, 155)
        tests[name] = trace((l*100-50, center[1], 155), center)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ue_fx import verify_sky, verify_plants, verify_water

guards = sum(a.get_actor_label().startswith("Guard_") for a in actors.get_all_level_actors())
status = dict(
    guards=guards,
    lookout=bool(room.get("lookout")),
    sky=verify_sky(actors),
    water=verify_water(actors),
    vegetation=verify_plants(actors),
    waterline=verify_plants(actors, "Waterline"),
    grove=verify_plants(actors, "Grove"),
    checks=tests,
    speed=pawn.get_component_by_class(u.FloatingPawnMovement).get_editor_property("max_speed"),
    success=all(tests.values())
    and guards == count
    and pawn.get_editor_property("auto_possess_player") == u.AutoReceiveInput.PLAYER0,
)
if (root / "lit-glass.json").is_file():
    from ue_rain import verify_glass
    status["lit_panes"] = verify_glass(actors)
(root / "walk.json").write_text(json.dumps(status, indent=2), encoding="utf8")
u.log("YF saved Walk " + str(status))
