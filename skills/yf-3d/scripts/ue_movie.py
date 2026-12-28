"""用 Unreal Movie Render Queue 输出指定帧率 的独立 PNG 序列。"""

import json
import os
from pathlib import Path
import unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
folder = root / "Frames"
inspection = os.environ.get("YF_APPROACH", "")
if folder.exists() or not u.EditorAssetLibrary.does_asset_exist("/Game/LakesideTour"):
    raise RuntimeError("请先生成 LakesideTour，并使用空的输出目录")
fps = int(os.environ.get("YF_MOVIE_FPS", "60"))
if fps not in (60, 90, 120):
    raise ValueError("电影帧率无效")
if inspection:
    if (
        inspection not in ("native", "high")
        or fps != 120
        or root.resolve() != Path(os.environ["YF_INSPECT_ROOT"]).resolve()
        or u.EditorAssetLibrary.does_asset_exist("/Game/Approach")
    ):
        raise RuntimeError("近景检查需要独立的 Walk 副本")
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if not levels.load_level("/Game/Walk"):
        raise RuntimeError("无法重开 Walk")
    for a in actors.get_all_level_actors():
        if isinstance(a, u.DefaultPawn):
            a.set_actor_hidden_in_game(True)
    cam = actors.spawn_actor_from_class(u.CameraActor, u.Vector(-100, 158, 155))
    cam.camera_component.set_field_of_view(72)
    cam.camera_component.set_editor_property("constrain_aspect_ratio", False)
    seq = u.AssetToolsHelpers.get_asset_tools().create_asset(
        "Approach", "/Game", u.LevelSequence, u.LevelSequenceFactoryNew()
    )
    seq.set_display_rate(u.FrameRate(fps, 1))
    seq.set_playback_start(0)
    seq.set_playback_end(600)
    binding = seq.add_possessable(cam)
    section = binding.add_track(u.MovieScene3DTransformTrack).add_section()
    section.set_range(0, 600)
    cuts = seq.add_track(u.MovieSceneCameraCutTrack)
    channels = section.get_all_channels()
    # 复用历史原始机位。每段先移动 135 帧，再原地观察 15 帧。
    for j, (start, end, target) in enumerate(
        [
            ((-116, 172, 155), (-292, 146, 155), (-337, 166, 150)),
            ((-217, 60, 155), (-382, 10, 155), (-344, 91, 121)),
            ((-68, 132, 155), (-18, -5, 155), (-32, -74, 54)),
            ((96, 93, 155), (240, 55, 155), (290, 72, 140)),
        ]
    ):
        cut = cuts.add_section()
        cut.set_range(j * 150, (j + 1) * 150)
        cut.set_camera_binding_id(seq.get_binding_id(binding))
        for i in range(150):
            t = min(i / 135.0, 1.0)
            pos = [a + (b - a) * t for a, b in zip(start, end)]
            rot = u.MathLibrary.find_look_at_rotation(u.Vector(*pos), u.Vector(*target))
            for ch, val in zip(channels, (*pos, 0, rot.pitch, rot.yaw, 1, 1, 1)):
                ch.add_key(
                    u.FrameNumber(j * 150 + i), float(val), interpolation=u.MovieSceneKeyInterpolation.LINEAR
                )
    if not u.EditorAssetLibrary.save_loaded_asset(seq) or not levels.save_current_level():
        raise RuntimeError("近景序列保存失败")
folder.mkdir()
queue = u.MoviePipelineQueue()
job = queue.allocate_new_job(u.MoviePipelineExecutorJob)
job.map = u.SoftObjectPath("/Game/Walk.Walk" if inspection else "/Game/Route.Route")
job.sequence = u.SoftObjectPath(
    "/Game/Approach.Approach" if inspection else "/Game/LakesideTour.LakesideTour"
)
config = job.get_configuration()
out = config.find_or_add_setting_by_class(u.MoviePipelineOutputSetting)
out.output_directory = u.DirectoryPath(str(folder))
size = (2880, 1620) if inspection == "high" or os.environ.get("YF_FILM")=="high" else (1920, 1080)
out.output_resolution = u.IntPoint(*size)
out.file_name_format = "lake_{frame_number}"
out.zero_pad_frame_numbers = 4
out.flush_disk_writes_per_shot = True
out.use_custom_frame_rate = True
out.output_frame_rate = u.FrameRate(fps, 1)
config.find_or_add_setting_by_class(u.MoviePipelineDeferredPassBase)
config.find_or_add_setting_by_class(u.MoviePipelineImageSequenceOutput_PNG)
aa = config.find_or_add_setting_by_class(u.MoviePipelineAntiAliasingSetting)
aa.engine_warm_up_count = 48
aa.render_warm_up_count = 16
aa.temporal_sample_count = 1
aa.spatial_sample_count = 1
motion = {}
if os.environ.get("YF_ENGINE_AA") != "1":
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from ue_realtime import BUFFERED,MOTION
    motion = {**BUFFERED,**MOTION} if os.environ.get("YF_BUFFERED")=="1" else MOTION
    custom = config.find_or_add_setting_by_class(u.MoviePipelineConsoleVariableSetting)
    for name,value in motion.items():
        if not custom.add_or_update_console_variable(name,float(value)):
            raise RuntimeError("无法设置电影画质参数 "+name)
sub = u.get_editor_subsystem(u.MoviePipelineQueueSubsystem)
executor = u.MoviePipelinePIEExecutor(sub)


def finish(executor, success):
    count = len(list(folder.glob("lake_*.png")))
    result = dict(
        success=bool(success and count == (600 if inspection else 14 * fps)),
        inspection=inspection,
        motion=motion,
        size=size,
        frames=count,
        fps=fps,
        engine=u.SystemLibrary.get_engine_version(),
    )
    (root / "movie.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    u.log("YF movie " + str(result))
    u.EditorPythonScripting.set_keep_python_script_alive(False)


executor.on_executor_finished_delegate.add_callable_unique(finish)
u.EditorPythonScripting.set_keep_python_script_alive(True)
sub.render_queue_instance_with_executor_instance(queue, executor)
