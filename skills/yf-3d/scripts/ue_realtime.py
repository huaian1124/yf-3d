"""在已验证的 UE 湖岸工程副本中制作 高帧率相机轨迹与原生漫游关卡。"""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess

from planner import require

LEGACY = "sg.ShadowQuality 2,sg.GlobalIlluminationQuality 2,sg.AntiAliasingQuality 2,sg.PostProcessQuality 2,r.Lumen.Reflections.DownsampleFactor 2,r.TSR.History.ScreenPercentage 100,r.MotionBlurQuality 2,r.DepthOfFieldQuality 0,r.AntiAliasingMethod 2,r.Shadow.Virtual.SMRT.RayCountDirectional 4,r.Shadow.Virtual.SMRT.SamplesPerRayDirectional 3"
RAIN41 = "sg.ShadowQuality 2,sg.GlobalIlluminationQuality 2,sg.AntiAliasingQuality 2,sg.PostProcessQuality 2,r.Lumen.Reflections.DownsampleFactor 2,r.TSR.History.ScreenPercentage 100,r.MotionBlurQuality 0,r.DepthOfFieldQuality 0,r.AntiAliasingMethod 2,r.Shadow.Virtual.SMRT.RayCountDirectional 3,r.Shadow.Virtual.SMRT.SamplesPerRayDirectional 2,r.VolumetricFog.GridSizeZ 48,r.VolumetricFog.GridPixelSize 20,r.VolumetricFog.HistoryMissSupersampleCount 2,r.Lumen.ScreenProbeGather.TracingOctahedronResolution 4,r.Lumen.ScreenProbeGather.RadianceCache.NumProbesToTraceBudget 72,r.TranslucencyLightingVolumeDim 32"

OPTIONS = RAIN41 + (
    ",r.Lumen.ScreenProbeGather.DownsampleFactor 32,r.Lumen.Reflections.MaxRoughnessToTrace 0.26"
    ",r.Shadow.MaxResolution 1024,r.Shadow.CSM.MaxCascades 2,r.BloomQuality 3,r.AmbientOcclusionLevels 1"
)


def prepare(source, root, rain=False):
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
    if rain:
        (root / "rain.json").write_text(json.dumps(dict(weather="rain", layers=12)), encoding="utf8")
    for name in ("Content", "Config", "SourceArt"):
        shutil.copytree(source / name, root / name)
    for name in ("verify.json", "import.json", "capture.json"):
        shutil.copyfile(source / name, root / name)
    with (root / "Config/DefaultEngine.ini").open("a", encoding="utf8") as ini:
        ini.write("\n[SystemSettings]\nr.ExposureOffset=-0.55\n")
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
        "route": ("ue_walk", "route"),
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
    proc = subprocess.run(
        cmd, cwd=editor.parent, env=dict(environment(root), YF_MOVIE_FPS=str(fps)), timeout=3600
    )
    require(proc.returncode == 0 and result.is_file(), f"未完成 {phase}，请查看工程 Saved/Logs")
    info = json.loads(result.read_bytes())
    print(info, flush=True)
    require(info["success"], "UE 验收失败 " + phase)


def encode(root):
    from video import tool, choose_encoder
    from temporal import audit

    fps = json.loads((root / "movie.json").read_bytes())["fps"]
    require(fps in (60, 90, 120), "电影帧率无效")
    target = root / "Lakeside.mp4"
    ff = tool("ffmpeg")
    enc = choose_encoder(ff, "auto")
    flags = ["-preset", "p5", "-cq", "16", "-b:v", "0"] if enc == "h264_nvenc" else ["-crf", "17"]
    require(
        not target.exists() and len(list((root / "Frames").glob("lake_*.png"))) == 14 * fps,
        f"需要 {14 * fps} 帧且不能覆盖已有视频",
    )
    subprocess.run(
        [
            ff,
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-framerate",
            str(fps),
            "-i",
            root / "Frames/lake_%04d.png",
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
    info = audit(target, ff, tool("ffprobe"), 14 * fps, fps, [1920, 1080], False)
    (root / "audit.json").write_text(json.dumps(info, indent=2), encoding="utf8")
    print(info)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--editor", type=Path, required=True)
    parser.add_argument("--movie", action="store_true")
    parser.add_argument("--rain", action="store_true", help="启用湖岸阵雨、玻璃水滴和湿木材质")
    parser.add_argument("--movie-fps", type=int, choices=(60, 90, 120), help="同时启用电影渲染")
    args = parser.parse_args()
    editor = args.editor.resolve(strict=True)
    require(editor.name.lower() == "unrealeditor.exe", "需要 UnrealEditor.exe")
    root = args.dest.resolve()
    prepare(args.source.resolve(strict=True), root, args.rain)
    execute(root, editor, "route")
    execute(root, editor, "walk")
    if args.movie or args.movie_fps:
        execute(root, editor, "movie", args.movie_fps or 60)
        encode(root)
