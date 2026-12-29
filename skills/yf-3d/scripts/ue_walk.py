"""在湖岸工程副本生成原生自由漫游和可重复测量的电影轨迹。"""

import json
import math
import sys
from pathlib import Path
import unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
manifest = json.loads((root / "SourceArt/manifest.json").read_bytes())
room = manifest["room"]
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
assets = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
world = editor.get_editor_world()
if not world.get_path_name().startswith("/Game/Shore.") or not (root / "verify.json").exists():
    raise RuntimeError("需要启动并重开验收过的 Shore 关卡副本")
if any(assets.does_asset_exist("/Game/" + n) for n in ("Route", "Walk", "LakesideTour", "Ready", "ReadyTour")):
    raise RuntimeError("目标已存在，请换用新副本")

w, d, h = [v * 100 for v in room["size"]]
x = -w / 2
gap = room["shore"]["opening"] * 100
start = (65, d / 2 - 42, 155)


def rot(pitch, yaw):
    return u.Rotator(pitch=pitch, yaw=yaw, roll=0)


def smooth(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


def pose(t):
    progress = 0.62 * t + 0.38 * smooth(t)
    a = 65 - (w / 2 + room["shore"]["length"] * 100 - 125) * progress
    b = start[1] * (1 - smooth((65 - a) / (25 - x)))
    turn = smooth((50 - a) / (45 - x))
    return (
        a,
        b,
        155 + 0.8 * math.sin(t * math.pi * 16),
        0,
        -5 - 10 * math.sin(math.pi * t),
        -98 - 81 * turn,
        1,
        1,
        1,
    )


def save():
    if not levels.save_current_level() or not u.EditorLoadingAndSavingUtils.save_dirty_packages(True, True):
        raise RuntimeError("关卡存盘失败")


sys.path.insert(0, str(Path(__file__).resolve().parent))
from ue_fx import apply, verify_sky, verify_plants, verify_water

rain = (root / "rain.json").is_file()
apply(actors, rain, room.get("lookout",False))
from ue_rain import merge_details, stabilize_door, verify_glass

lit = (root / "lit-glass.json").is_file()
stabilize_door(actors, rain, lit)
if rain:
    from ue_rain import apply_rain

    apply_rain(actors)
batches = merge_details(actors) if rain or (root / "batch-details.json").exists() else {}
if not u.EditorLoadingAndSavingUtils.save_map(world, "/Game/Route"):
    raise RuntimeError("新关卡创建失败")
u.EditorAssetLibrary.save_directory("/Game/Weather")

# 先存两张空轨道地图。序列必须绑定各自地图中的对象，复制序列会保留原地图的引用。
if not u.EditorLoadingAndSavingUtils.save_map(world, "/Game/Ready"):
    raise RuntimeError("无法创建预热关卡")
for level, name, first in (("/Game/Ready", "ReadyTour", -30), ("/Game/Route", "LakesideTour", 0)):
    if not levels.load_level(level):
        raise RuntimeError("无法重开镜头关卡")
    world = editor.get_editor_world()
    u.log("YF world " + world.get_path_name())
    slider = []
    for a in actors.get_all_level_actors():
        if isinstance(a, u.StaticMeshActor):
            if a.get_actor_label().startswith(("sash_", "slider_")):
                a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
                slider.append(a)
            a.set_actor_enable_collision(False)

    cam = actors.spawn_actor_from_class(u.CameraActor, u.Vector(*start), rot(-5, -98))
    cam.set_actor_label("YF_Tracking")
    cam.camera_component.set_field_of_view(84)
    cam.camera_component.set_editor_property("constrain_aspect_ratio", False)
    seq = tools.create_asset(name, "/Game", u.LevelSequence, u.LevelSequenceFactoryNew())
    seq.set_display_rate(u.FrameRate(60, 1))
    seq.set_playback_start(first)
    seq.set_playback_end(840)


    def animate(actor, keys):
        binding = seq.add_possessable(actor)
        track = binding.add_track(u.MovieScene3DTransformTrack)
        sec = track.add_section()
        sec.set_range(first, 840)
        channels = sec.get_all_channels()
        if first < 0:
            keys = [(first, keys[0][1]), *keys]
        for frame, values in keys:
            for c, v in zip(channels, values):
                c.add_key(u.FrameNumber(frame), float(v), interpolation=u.MovieSceneKeyInterpolation.LINEAR)
        return binding


    binding = animate(cam, [(i, pose(i / 840)) for i in range(0, 841, 4)])
    cuts = seq.add_track(u.MovieSceneCameraCutTrack)
    cut = cuts.add_section()
    cut.set_range(first, 840)
    cut.set_camera_binding_id(seq.get_binding_id(binding))
    for a in slider:
        loc = a.get_actor_location()
        scale = a.get_actor_scale3d()
        animate(
            a,
            [
                (
                    frame,
                    (loc.x, loc.y + gap * smooth((frame - 78) / 96), loc.z, 0, 0, 0, scale.x, scale.y, scale.z),
                )
                for frame in range(0, 841, 6)
            ],
        )
    fog = next(a for a in actors.get_all_level_actors() if isinstance(a, u.ExponentialHeightFog))
    component = fog.get_component_by_class(u.ExponentialHeightFogComponent)
    fog_binding = seq.add_possessable(fog)
    fog_component = seq.add_possessable(component)
    fog_component.set_parent(fog_binding)
    density = fog_component.add_track(u.MovieSceneFloatTrack)
    density.set_property_name_and_path("FogDensity", "FogDensity")
    section = density.add_section()
    section.set_range(first, 840)
    weather_keys = (
        [(0, 0.022), (320, 0.028), (700, 0.033), (840, 0.027)]
        if rain
        else [(0, 0.014), (320, 0.018), (700, 0.052), (840, 0.045)]
    )
    for frame, value in weather_keys:
        section.get_all_channels()[0].add_key(u.FrameNumber(frame), value)
    u.log("YF animated " + str(len(slider)))
    if not assets.save_loaded_asset(seq):
        raise RuntimeError("序列存盘失败")
    player = actors.spawn_actor_from_class(u.LevelSequenceActor, u.Vector())
    player.set_sequence(seq)
    settings = player.get_editor_property("playback_settings")
    settings.set_editor_property("auto_play", True)
    settings.set_editor_property("hide_player", True)
    player.set_editor_property("playback_settings", settings)
    save()

    if not levels.load_level(level):
        raise RuntimeError("无法重开导览关卡")
    player = next(a for a in actors.get_all_level_actors() if isinstance(a, u.LevelSequenceActor))
    seq = player.get_sequence()
    if seq.get_name() != name or (seq.get_playback_start(), seq.get_playback_end()) != (first, 840):
        raise RuntimeError("导览序列重开不一致")
    if lit:
        verify_glass(actors)
    world = editor.get_editor_world()
    bindings = [b for b in seq.get_bindings() if not b.get_parent().is_valid()]
    if len(bindings) != 8 or any(len(seq.locate_bound_objects(b, world)) != 1 for b in bindings):
        raise RuntimeError("相机、移门或雾未绑定当前关卡")

result = dict(
    success=len(slider) == 6,
    batches=batches,
    frames=seq.get_playback_end(),
    doors=len(slider),
    sky=verify_sky(actors),
    water=verify_water(actors),
    vegetation=verify_plants(actors),
    waterline=verify_plants(actors, "Waterline"),
    grove=verify_plants(actors, "Grove"),
    fps=seq.get_display_rate().numerator,
)
if lit:
    result["lit_panes"] = verify_glass(actors)
result["preroll_frames"] = 30
(root / "route.json").write_text(json.dumps(result, indent=2), encoding="utf8")
u.log("YF saved Route")
