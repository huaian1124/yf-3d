"""验证可编辑场景、碰撞记录、MRQ 成片与帧耗时统计。"""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import subprocess

repo = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=repo / "skills/yf-3d")
parser.add_argument("--project", type=Path)
parser.add_argument("--video", type=Path)
args = parser.parse_args()
sys.path.insert(0, str(args.skill.resolve() / "scripts"))
from ue_play import summarize
from ue_realtime import prepare
from video import tool
from temporal import audit

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    try:
        prepare(folder, folder)
    except SystemExit:
        pass
    else:
        raise AssertionError("没有拦截覆盖")
    csv = folder / "frames.csv"
    csv.write_text("FrameTime\n" + "10\n" * 798 + "20\n" * 42 + "100\n" * 60)
    assert summarize(csv) == dict(frames=840, fps=95.24, p95_ms=10.0, over_budget=42)
    csv.write_text("FrameTime\n12\n")
    try:
        summarize(csv)
    except SystemExit:
        pass
    else:
        raise AssertionError("没有拦截残缺采样")

if args.project:
    root = args.project
    for name in ["Shore.umap", "Route.umap", "Walk.umap", "LakesideTour.uasset"]:
        assert (root / "Content" / name).stat().st_size > 1000
    assert len(list((root / "Content/Weather").glob("*.uasset"))) == 5
    walk = json.loads((root / "walk.json").read_bytes())
    assert (
        walk["success"]
        and walk["guards"] == 21
        and len(walk["checks"]) == 6
        and all(walk["checks"].values())
    )
    route = json.loads((root / "route.json").read_bytes())
    assert route["success"] and (route["frames"], route["fps"], route["doors"]) == (840, 60, 6)
    print("关卡、相机序列、风场水面材质与阻挡记录通过")
if args.video:
    video = args.video
    ff = tool("ffmpeg")
    info = audit(video, ff, tool("ffprobe"), 840, 60, [1920, 1080], False)
    lines = subprocess.check_output(
        [ff, "-v", "error", "-xerror", "-i", video, "-f", "framemd5", "-"], text=True
    )
    decoded = [l.split(",")[-1] for l in lines.splitlines() if not l.startswith("#")]
    assert len(decoded) == len(set(decoded)) == 840
    print("840 个不同解码画面", info, "SHA256", hashlib.sha256(video.read_bytes()).hexdigest())
