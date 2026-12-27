"""用 Unreal Movie Render Queue 输出指定帧率 的独立 PNG 序列。"""

import json
import os
from pathlib import Path
import unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
folder = root / "Frames"
if folder.exists() or not u.EditorAssetLibrary.does_asset_exist("/Game/LakesideTour"):
    raise RuntimeError("请先生成 LakesideTour，并使用空的输出目录")
fps = int(os.environ.get("YF_MOVIE_FPS", "60"))
if fps not in (60, 90, 120):
    raise ValueError("电影帧率无效")
folder.mkdir()
queue = u.MoviePipelineQueue()
job = queue.allocate_new_job(u.MoviePipelineExecutorJob)
job.map = u.SoftObjectPath("/Game/Route.Route")
job.sequence = u.SoftObjectPath("/Game/LakesideTour.LakesideTour")
config = job.get_configuration()
out = config.find_or_add_setting_by_class(u.MoviePipelineOutputSetting)
out.output_directory = u.DirectoryPath(str(folder))
out.output_resolution = u.IntPoint(1920, 1080)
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
sub = u.get_editor_subsystem(u.MoviePipelineQueueSubsystem)
executor = u.MoviePipelinePIEExecutor(sub)


def finish(executor, success):
    count = len(list(folder.glob("lake_*.png")))
    result = dict(
        success=bool(success and count == 14 * fps),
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
