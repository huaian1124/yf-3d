"""启动湖岸自由漫游、自动导览，或用同一条 UE 路线记录帧耗时。"""

import argparse
import csv
import json
import math
import os
from pathlib import Path
import subprocess
import time

from planner import require
from ue_realtime import LEGACY, OPTIONS, environment


def summarize(path):
    with path.open(encoding="utf-8-sig") as stream:
        rows = csv.DictReader(stream)
        values = [float(row["FrameTime"]) for _, row in zip(range(840), rows)]
    require(len(values) == 840 and all(v > 0 and math.isfinite(v) for v in values), "不足 840 个有效帧间隔")
    return dict(
        frames=840,
        fps=round(840000 / sum(values), 2),
        p95_ms=round(sorted(values)[797], 3),
        over_budget=sum(v > 1000 / 60 for v in values),
    )


def play(root, editor, mode, stock, legacy=False):
    require(editor.is_file() and editor.name.lower() == "unrealeditor.exe", "需要本机 UE 编辑器路径")
    scene = "Walk" if mode == "walk" else "Route"
    require((root / "Content" / (scene + ".umap")).is_file(), "找不到 " + scene)
    project = root / "YFShore.uproject"
    require(project.is_file(), "缺少湖岸工程")
    commands = ["r.ScreenPercentage 100", "r.DynamicRes.OperationMode 0", "t.MaxFPS 0"]
    # UE 会记住上次的画质档位。每轮显式指定，避免对照组沿用优化档。
    if stock:
        commands.append(
            "sg.ShadowQuality 3,sg.GlobalIlluminationQuality 3,sg.AntiAliasingQuality 3,sg.PostProcessQuality 3,r.AntiAliasingMethod 4"
        )
    else:
        commands.append(LEGACY if legacy else OPTIONS)
    cmd = [
        editor,
        project,
        "/Game/" + scene,
        "-game",
        "-NoSplash",
        "-windowed",
        "-ResX=1920",
        "-ResY=1080",
        "-NoVsync",
    ]
    benchmark = mode == "benchmark"
    if benchmark:
        cmd.extend(
            [
                "-unattended",
                "-NoSound",
                "-RenderOffscreen",
                "-ForceRes",
                "-usefixedtimestep",
                "-fps=60",
                "-ExitAfterCsvProfiling",
            ]
        )
        commands.extend(["csv.UseLegacyFrameTime 1", "csvprofile frames=900"])
    # Windows 原生命令行要求引号包住指令值，避免空格截断指令。
    require(os.name == "nt", "此启动入口面向 Windows")
    commandline = subprocess.list2cmdline(cmd) + ' -ExecCmds="' + ",".join(commands) + '"'
    start = time.time()
    child = subprocess.Popen(commandline, cwd=editor.parent, env=environment(root))
    if benchmark:
        require(child.wait(timeout=900) == 0, "UE 进程异常退出")
        files = [p for p in (root / "Saved/Profiling/CSV").glob("*.csv") if p.stat().st_mtime >= start]
        require(len(files) == 1, "需要本次唯一的 CSV")
        print(json.dumps(dict(stock=stock, legacy=legacy, **summarize(files[0]))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--editor", type=Path, required=True)
    parser.add_argument("--mode", choices=("walk", "tour", "benchmark"), default="walk")
    preset = parser.add_mutually_exclusive_group()
    preset.add_argument("--legacy", action="store_true", help="使用 v4.0 实时参数")
    preset.add_argument("--stock", action="store_true", help="使用 Epic 档和 TSR 作为基线")
    args = parser.parse_args()
    play(args.project.resolve(), args.editor.resolve(), args.mode, args.stock, args.legacy)
