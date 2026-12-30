"""在已验证的 UE 湖岸工程副本中制作 高帧率相机轨迹与原生漫游关卡。"""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess

from planner import require

LEGACY = "sg.ShadowQuality 2,sg.GlobalIlluminationQuality 2,sg.AntiAliasingQuality 2,sg.PostProcessQuality 2,r.Lumen.Reflections.DownsampleFactor 2,r.TSR.History.ScreenPercentage 100,r.MotionBlurQuality 2,r.DepthOfFieldQuality 0,r.AntiAliasingMethod 2,r.Shadow.Virtual.SMRT.RayCountDirectional 4,r.Shadow.Virtual.SMRT.SamplesPerRayDirectional 3"
RAIN41 = "sg.ShadowQuality 2,sg.GlobalIlluminationQuality 2,sg.AntiAliasingQuality 2,sg.PostProcessQuality 2,r.Lumen.Reflections.DownsampleFactor 2,r.TSR.History.ScreenPercentage 100,r.MotionBlurQuality 0,r.DepthOfFieldQuality 0,r.AntiAliasingMethod 2,r.Shadow.Virtual.SMRT.RayCountDirectional 3,r.Shadow.Virtual.SMRT.SamplesPerRayDirectional 2,r.VolumetricFog.GridSizeZ 48,r.VolumetricFog.GridPixelSize 20,r.VolumetricFog.HistoryMissSupersampleCount 2,r.Lumen.ScreenProbeGather.TracingOctahedronResolution 4,r.Lumen.ScreenProbeGather.RadianceCache.NumProbesToTraceBudget 72,r.TranslucencyLightingVolume.Dim 32"

OPTIONS = RAIN41 + (
    ",r.Lumen.ScreenProbeGather.DownsampleFactor 32,r.Lumen.Reflections.MaxRoughnessToTrace 0.26"
    ",r.Shadow.MaxResolution 1024,r.Shadow.CSM.MaxCascades 2,r.BloomQuality 3,r.AmbientOcclusionLevels 1,r.TemporalAA.Quality 2"
)


# 与当前漫游档统一抗锯齿、运动和原生画幅。光照与阴影仍由各渲染入口决定。
MOTION = {"r.AntiAliasingMethod":2,"r.TemporalAA.Quality":2,"r.MotionBlurQuality":0,
          "r.DepthOfFieldQuality":0,"r.ScreenPercentage":100}


BUFFERED = {"r.NumBufferedOcclusionQueries": 2}


def prepare(source, root, rain=False, batch_details=False):
    require(not root.exists() and not root.is_relative_to(source), "请使用原工程之外的新目录")
    require(
        json.loads((source / "verify.json").read_bytes())["success"]
        and json.loads((source / "capture.json").read_bytes())["success"],
        "先完成湖岸导入、复查和拍摄",
    )
    room = json.loads((source / "SourceArt/manifest.json").read_bytes())["room"]
    require(
        room["shore"]["length"] == 10.4
        and room["size"] == [6.6, 6.4, 3.3]
        and room["bounds"]["table"] == [-0.78, 0.3, 0.78, 1.18],
        "本路线对应标准湖岸布局",
    )
    project = json.loads((source / "YFShore.uproject").read_text("utf-8-sig"))
    for plugin in ("SequencerScripting", "MovieRenderPipeline"):
        if not any(p["Name"] == plugin for p in project["Plugins"]):
            project["Plugins"].append(dict(Name=plugin, Enabled=True))
    root.mkdir(parents=True)
    (root / ".yf-test-version").write_text("v5.30.1", encoding="ascii")
    if batch_details:
        (root / "batch-details.json").write_text("true", encoding="ascii")
    if rain:
        (root / "rain.json").write_text(json.dumps(dict(weather="rain", layers=12)), encoding="utf8")
    for name in ("Content", "Config", "SourceArt"):
        shutil.copytree(source / name, root / name)
    for name in ("verify.json", "import.json", "capture.json"):
        shutil.copyfile(source / name, root / name)
    (root / "YFShore.uproject").write_text(json.dumps(project, indent=2), encoding="utf8")


def environment(root):
    cache = root.parent / "YFDerivedDataCache"
    cache.mkdir(exist_ok=True)
    env = dict(os.environ, TEMP=str(cache), TMP=str(cache))
    env["UE-LocalDataCachePath"] = str(cache)
    env["UE-ZenDataPath"] = str(cache / "Zen")
    return env


def execute(root, editor, phase, fps=60):
    script, report = {
        "walk": ("ue_free", "walk"),
        "turn": ("ue_turn", "turn"),
        "route": ("ue_walk", "route"),
        "views": ("ue_capture", "views"),
        "surfaces": ("ue_capture", "views"),
        "plants": ("ue_capture", "views"),
        "water": ("ue_capture", "views"),
        "lookout": ("ue_capture", "views"),
        "movie": ("ue_movie", "movie"),
    }[phase]
    path = Path(__file__).with_name(script + ".py").resolve()
    result = root / (report + ".json")
    require(not result.exists(), "已有记录 " + str(result))
    cmd = [
        editor,
        root / "YFShore.uproject",
        "/Game/Shore",
        "-unattended",
        "-NoSplash",
        "-NoSound",
        "-RenderOffscreen",
        f"-ExecutePythonScript={path}",
    ]
    print("UE", phase, flush=True)
    env = dict(environment(root), YF_MOVIE_FPS=str(fps))
    env["YF_BUFFERED"]="1" if (root/"buffered.json").is_file() else "0"
    env["YF_ENGINE_AA"]="1" if (root/"engine-aa.json").is_file() else "0"
    env.pop("YF_APPROACH", None)
    env.pop("YF_FILM",None)
    if phase=="movie" and (root/"film.json").is_file():
        env["YF_FILM"]=json.loads((root/"film.json").read_bytes())
    if phase == "movie" and (root / "inspection.json").exists():
        env.update(
            YF_APPROACH=json.loads((root / "inspection.json").read_bytes()),
            YF_INSPECT_ROOT=str(root.resolve()),
        )
    if phase in ("views", "surfaces", "plants", "water", "lookout"):
        env.update(YF_UE_PHASE=phase, YF_WALK_ROOT=str(root.resolve()))
    proc = subprocess.run(cmd, cwd=editor.parent, env=env, timeout=3600)
    require(proc.returncode == 0 and result.is_file(), f"未完成 {phase}，请查看工程 Saved/Logs")
    info = json.loads(result.read_bytes())
    print(info, flush=True)
    require(info["success"], "UE 验收失败 " + phase)


def encode(root):
    from video import tool, choose_encoder
    from temporal import audit

    status = json.loads((root / "movie.json").read_bytes())
    fps = status["fps"]
    require(fps in (60, 90, 120), "电影帧率无效")
    inspection = status.get("inspection")
    count = 600 if inspection else 14 * fps
    require(status.get("success") is True and status.get("frames") == count, "电影渲染未完整通过")
    require(not inspection or (fps == 120 and inspection in ("native", "high")), "近景记录无效")
    size=status.get("size",[1920,1080])
    require(size in ([1920,1080],[2880,1620]),"未知拍摄尺寸，保留帧序列")
    target = root / "Lakeside.mp4"
    ff = tool("ffmpeg")
    enc = choose_encoder(ff, "auto")
    flags = ["-preset", "p5", "-cq", "16", "-b:v", "0"] if enc == "h264_nvenc" else ["-crf", "17"]
    require(
        not target.exists() and len(list((root / "Frames").glob("lake_*.png"))) == count,
        f"需要 {count} 帧且不能覆盖已有视频",
    )
    subprocess.run(
        [
            ff,
            "-nostdin",
            "-n",
            "-v",
            "error",
            "-xerror",
            "-framerate",
            str(fps),
            "-i",
            root / "Frames/lake_%04d.png",
            *(["-vf", "scale=1920:1080:flags=lanczos"] if size == [2880,1620] else []),
            "-c:v",
            enc,
            *flags,
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            target,
        ],
        check=True,
    )
    info = audit(target, ff, tool("ffprobe"), count, fps, [1920, 1080], False)
    # 通过完整解码再核对帧唯一性，失败时留下原始序列供排查。
    hashes = subprocess.check_output(
        [ff, "-v", "error", "-xerror", "-i", target, "-map", "0:v:0", "-f", "framemd5", "-"], text=True
    )
    info["distinct"] = len(
        {line.rsplit(",", 1)[-1] for line in hashes.splitlines() if not line.startswith("#")}
    )
    if inspection:
        # 仅排除序列中约定的三个切点，其他异常仍然阻止清理。
        info["cuts"] = [150, 300, 450]
        info["abrupt"] = [i for i in info["abrupt"] if i not in info["cuts"]]
        from flicker import approach

        (root / "regions.json").write_text(json.dumps(approach(target), indent=2), encoding="utf8")
    (root / "audit.json").write_text(json.dumps(info, indent=2), encoding="utf8")
    require(info["distinct"] == count, "成片存在重复帧，保留原始序列")
    from cleanup import clear_frames

    print(info)
    print("已清理原始帧字节", clear_frames(root / "Frames", target, info, count))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--editor", type=Path, required=True)
    parser.add_argument("--batch-details", action="store_true", help="试验性合并晴天静态小件，需对比帧耗时")
    parser.add_argument("--views", action="store_true", help="重开 Walk 并按十个机位复拍")
    detail = parser.add_mutually_exclusive_group()
    detail.add_argument("--surface-views", dest="detail_views", action="store_const", const="surfaces",
                        help="在已验收 Walk 的独立副本拍摄八个材质机位")
    detail.add_argument("--lookout-views", dest="detail_views", action="store_const", const="lookout",
                        help="复拍眼镜、平台与双岬的七个机位")
    detail.add_argument("--water-views", dest="detail_views", action="store_const", const="water",
                        help="在已验收 Walk 的独立副本拍摄六个水岸机位")
    detail.add_argument("--plant-views", dest="detail_views", action="store_const", const="plants",
                        help="在已验收 Walk 的独立副本拍摄六个室内植物机位")
    parser.add_argument(
        "--inspect", choices=("native", "high"), help="以已验证 Walk 为源，在独立副本拍摄 4 段近景"
    )
    parser.add_argument("--film",choices=("native","high"),help="直接从已验收 Route 的独立副本输出全程视频")
    parser.add_argument("--buffered",action="store_true",help="拍摄时复现双帧遮挡查询")
    parser.add_argument("--engine-aa",action="store_true",help="保留旧版 MRQ 引擎默认抗锯齿、运动模糊和景深，供对照")
    parser.add_argument("--turns", action="store_true", help="从已验收 Walk 生成急转测试副本")
    parser.add_argument("--movie", action="store_true")
    parser.add_argument("--rain", action="store_true", help="启用湖岸阵雨、玻璃水滴和湿木材质")
    parser.add_argument("--movie-fps", type=int, choices=(60, 90, 120), help="同时启用电影渲染")
    parser.add_argument("--lit-glass", action="store_true", help="新建晴天关卡时启用受光薄玻璃")
    args = parser.parse_args()
    if args.lit_glass and (args.rain or args.inspect or args.film or args.turns or args.detail_views):
        parser.error("--lit-glass 仅在从 Shore 建立晴天关卡时使用")
    editor = args.editor.resolve(strict=True)
    require(editor.name.lower() == "unrealeditor.exe", "需要 UnrealEditor.exe")
    root = args.dest.resolve()
    if (args.engine_aa or args.buffered) and not (args.movie or args.movie_fps or args.inspect or args.film):
        parser.error("--engine-aa 和 --buffered 仅适用于拍摄")
    if args.buffered and args.engine_aa:
        parser.error("双帧查询不能与引擎原设置混用")
    def render_movie(fps):
        if args.buffered:
            (root/"buffered.json").write_text("true",encoding="ascii")
        if args.engine_aa:
            (root/"engine-aa.json").write_text("true",encoding="ascii")
        execute(root, editor, "movie", fps)
        encode(root)
    if args.inspect or args.film or args.turns or args.detail_views:
        if (args.turns or args.detail_views) and (
            (args.turns and args.detail_views) or args.inspect or args.film or args.movie_fps
            or args.movie or args.views or args.rain or args.batch_details
        ):
            parser.error("--turns、--surface-views、--plant-views、--lookout-views 和 --water-views 各自单独使用")
        if args.movie or args.views or args.rain or args.batch_details or (args.inspect and (args.movie_fps or args.film)):
            parser.error("--inspect 单独使用，--film 可加 --movie-fps。两者沿用源工程设置")
        source = args.source.resolve(strict=True)
        require(
            (source / "Content/Walk.umap").is_file()
            and (source / "walk.json").is_file()
            and json.loads((source / "walk.json").read_bytes())["success"],
            "请先完成 Walk 验收",
        )
        if args.inspect:
            from importlib.util import find_spec
            require(find_spec("cv2") is not None and find_spec("numpy") is not None,"近景检查需要 OpenCV 和 numpy")
        elif args.film:
            require((source/"Content/Route.umap").is_file() and (source/"Content/LakesideTour.uasset").is_file()
                    and (source/"route.json").is_file() and json.loads((source/"route.json").read_bytes())["success"],
                    "请先完成 Route 验收")
        prepare(source, root)
        for record in ("walk.json","route.json","rain.json","lit-glass.json"):
            if (source/record).is_file():
                shutil.copyfile(source/record,root/record)
        if args.turns or args.detail_views:
            execute(root, editor, "turn" if args.turns else args.detail_views)
            raise SystemExit(0)
        mode="inspection.json" if args.inspect else "film.json"
        (root/mode).write_text(json.dumps(args.inspect or args.film))
        render_movie(120 if args.inspect else (args.movie_fps or 60))
        raise SystemExit(0)
    prepare(args.source.resolve(strict=True), root, args.rain, args.batch_details)
    if args.lit_glass:
        (root / "lit-glass.json").write_text("true", encoding="ascii")
    execute(root, editor, "route")
    execute(root, editor, "walk")
    if args.views:
        execute(root, editor, "views")
    if args.movie or args.movie_fps:
        render_movie(args.movie_fps or 60)
