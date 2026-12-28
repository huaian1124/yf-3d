"""从重开的 Walk 副本建立穿门、回头和书柜急转复测。"""

import json
from pathlib import Path
import unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
assets = u.EditorAssetLibrary
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
if any(assets.does_asset_exist("/Game/" + n) for n in ("Turn", "TurnTour")):
    raise RuntimeError("目标已存在，请使用新的副本")
if not levels.load_level("/Game/Walk"):
    raise RuntimeError("未找到漫游关卡")
if not u.EditorLoadingAndSavingUtils.save_map(editor.get_editor_world(), "/Game/Turn"):
    raise RuntimeError("无法另存急转关卡")
if not levels.load_level("/Game/Turn"):
    raise RuntimeError("无法重开急转关卡")
world = editor.get_editor_world()
pawn = next(a for a in actors.get_all_level_actors() if a.get_actor_label() == "YF_Walker")
# 沿过道往返。检查整个视点路线，不让镜头从家具或门框中穿过。
def eye(x):
    return u.Vector(x, 18, 155)


if u.SystemLibrary.sphere_trace_single(
    world, eye(-445), eye(224), 35.0, u.TraceTypeQuery.TRACE_TYPE_QUERY1,
    False, [pawn], u.DrawDebugTrace.NONE, True
):
    raise RuntimeError("35 厘米碰撞球未通过急转路线")
cam = actors.spawn_actor_from_class(u.CameraActor, eye(-190), u.Rotator(pitch=-6, yaw=-180, roll=0))
cam.camera_component.set_field_of_view(90)
cam.camera_component.set_editor_property("constrain_aspect_ratio", False)
seq = u.AssetToolsHelpers.get_asset_tools().create_asset("TurnTour", "/Game", u.LevelSequence, u.LevelSequenceFactoryNew())
seq.set_display_rate(u.FrameRate(60, 1))
seq.set_playback_start(0)
seq.set_playback_end(840)
binding = seq.add_possessable(cam)
track = binding.add_track(u.MovieScene3DTransformTrack).add_section()
track.set_range(0, 840)
cut = seq.add_track(u.MovieSceneCameraCutTrack).add_section()
cut.set_range(0, 840)
cut.set_camera_binding_id(seq.get_binding_id(binding))
# 帧号、走廊位置、水平角、俯仰角。三次快速回转之间保留静止观察段。
keys = [
    (0, -190, -180, -6), (60, -190, -180, -6), (210, -445, -180, -6),
    (240, -445, 0, -6), (270, -445, 0, -6), (642, 224, 0, -15),
    (666, 224, 0, -15), (696, 224, -180, -6), (732, 224, -180, -6),
    (762, 224, 0, -15), (840, 224, 0, -15),
]
channels = track.get_all_channels()
for (a, x, yaw, pitch), (b, dx, dy, dp) in zip(keys, keys[1:]):
    for frame in range(a, b + int(b == 840)):
        t = (frame - a) / (b - a)
        t = t * t * (3 - 2 * t)
        values = (x + t*(dx-x), 18, 155, 0, pitch + t*(dp-pitch), yaw + t*(dy-yaw), 1, 1, 1)
        for channel, value in zip(channels, values):
            channel.add_key(u.FrameNumber(frame), float(value), interpolation=u.MovieSceneKeyInterpolation.LINEAR)
player = actors.spawn_actor_from_class(u.LevelSequenceActor, u.Vector())
player.set_sequence(seq)
settings = player.get_editor_property("playback_settings")
settings.set_editor_property("auto_play", True)
settings.set_editor_property("hide_player", True)
player.set_editor_property("playback_settings", settings)
if not assets.save_loaded_asset(seq) or not levels.save_current_level() or not levels.load_level("/Game/Turn"):
    raise RuntimeError("急转路线存盘失败")
player = next(a for a in actors.get_all_level_actors() if isinstance(a, u.LevelSequenceActor))
seq = player.get_sequence()
bound = seq.locate_bound_objects(seq.get_bindings()[0], editor.get_editor_world())
if seq.get_name() != "TurnTour" or len(bound) != 1 or not isinstance(bound[0], u.CameraActor):
    raise RuntimeError("重开后相机绑定失效")
result = dict(success=seq.get_playback_end() == 840, fps=60, keys=keys, clearance_cm=35)
(root / "turn.json").write_text(json.dumps(result, indent=2), encoding="utf8")
