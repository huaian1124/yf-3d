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
from ue_realtime import BUFFERED, LEGACY, MOTION, OPTIONS, RAIN41, environment


def summarize(path, hz=60, preroll=False):
    lead = hz // 2 if preroll else 0
    count = 14 * hz + lead
    with path.open(encoding="utf-8-sig") as stream:
        rows = csv.DictReader(stream)
        values = [float(row["FrameTime"]) for _, row in zip(range(count), rows)]
    require(
        len(values) == count and all(v > 0 and math.isfinite(v) for v in values),
        f"不足 {count} 个有效帧间隔",
    )
    # 预热的开销和全程峰值单列，运动段始终统计完整 14 秒。
    extra = {}
    if lead:
        extra = dict(
            preroll_frames=lead,
            preroll_total_ms=round(sum(values[:lead]), 3),
            preroll_peak_ms=round(max(values[:lead]), 3),
            overall_peak_ms=round(max(values), 3),
            overall_over_33ms=sum(v > 1000 / 30 for v in values),
        )
        values = values[lead:]
        count = len(values)
    ordered = sorted(values)
    run=longest=0
    for elapsed in values:
        run=run+1 if elapsed>1000/hz else 0
        longest=max(longest,run)
    return dict(
        **extra,
        longest_over_budget=longest,
        route_over_33ms=sum(v > 1000/30 for v in values[hz:]),
        frames=count,
        fps=round(count * 1000 / sum(values), 2),
        p95_ms=round(ordered[math.ceil(count * 0.95) - 1], 3),
        p99_ms=round(ordered[math.ceil(count * 0.99) - 1], 3),
        first_second_peak_ms=round(max(values[:hz]), 3),
        route_peak_ms=round(max(values[hz:]), 3),
        worst_frame=values.index(ordered[-1]) + 1,
        over_33ms=sum(v > 1000 / 30 for v in values),
        over_budget=sum(v > 1000 / hz for v in values),
    )


def play(root, editor, mode, stock, legacy=False, previous=False, hz=None, buffered=False, preroll=False, turns=False, near=False):
    require(editor.is_file() and editor.name.lower() == "unrealeditor.exe", "需要本机 UE 编辑器路径")
    require(not preroll or mode in ("tour", "benchmark"), "预热仅适用于自动导览和路线复测")
    scene = "Ready" if preroll else "Walk" if mode == "walk" else "Route"
    if turns:
        require(mode in ("tour", "benchmark") and not preroll, "急转需单独用于导览或复测")
        scene = "Turn"
        require((root / "Content/TurnTour.uasset").is_file() and (root / "turn.json").is_file()
                and json.loads((root / "turn.json").read_bytes()).get("success") is True, "请先生成并验收急转路线")
    if preroll:
        require((root / "Content/ReadyTour.uasset").is_file(), "请重建含预热序列的 UE 工程")
    require((root / "Content" / (scene + ".umap")).is_file(), "找不到 " + scene)
    project = root / "YFShore.uproject"
    require(project.is_file(), "缺少湖岸工程")
    benchmark = mode == "benchmark"
    rate = hz or (60 if benchmark else 120)
    commands = [
        f"r.ScreenPercentage {MOTION['r.ScreenPercentage']}",
        "r.DynamicRes.OperationMode 0",
        f"t.MaxFPS {0 if benchmark else rate}",
    ]
    # UE 会记住上次的画质档位。每轮显式指定，避免对照组沿用优化档。
    if stock:
        commands.append(
            "sg.ShadowQuality 3,sg.GlobalIlluminationQuality 3,sg.AntiAliasingQuality 3,sg.PostProcessQuality 3,r.AntiAliasingMethod 4"
        )
    else:
        commands.append(LEGACY if legacy else RAIN41 if previous else OPTIONS)
    if near:
        # 只对中心距离小于 6.5 米的包围球跳过遮挡查询，保留远处剔除。
        commands.append("r.NeverOcclusionTestDistance 650")
    if buffered:
        commands.extend(f"{k} {v}" for k,v in BUFFERED.items())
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
    if benchmark:
        cmd.extend(
            [
                "-unattended",
                "-NoSound",
                "-RenderOffscreen",
                "-ForceRes",
                "-usefixedtimestep",
                f"-fps={rate}",
                "-ExitAfterCsvProfiling",
            ]
        )
        commands.extend(["csv.UseLegacyFrameTime 1", f"csvprofile frames={15 * rate}"])
    # Windows 原生命令行要求引号包住指令值，避免空格截断指令。
    require(os.name == "nt", "此启动入口面向 Windows")
    commandline = subprocess.list2cmdline(cmd) + ' -ExecCmds="' + ",".join(commands) + '"'
    start = time.time()
    child = subprocess.Popen(commandline, cwd=editor.parent, env=environment(root))
    if benchmark:
        require(child.wait(timeout=900) == 0, "UE 进程异常退出")
        files = [p for p in (root / "Saved/Profiling/CSV").glob("*.csv") if p.stat().st_mtime >= start]
        require(len(files) == 1, "需要本次唯一的 CSV")
        print(
            json.dumps(
                dict(stock=stock, legacy=legacy, previous=previous, buffered=buffered, turns=turns, near=near, hz=rate, **summarize(files[0], rate, preroll))
            )
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--editor", type=Path, required=True)
    parser.add_argument("--mode", choices=("walk", "tour", "benchmark"), default="walk")
    preset = parser.add_mutually_exclusive_group()
    preset.add_argument("--legacy", action="store_true", help="使用 v4.0 实时参数")
    preset.add_argument("--stock", action="store_true", help="使用 Epic 档和 TSR 作为基线")
    preset.add_argument("--previous", action="store_true", help="使用 v4.1 参数")
    parser.add_argument(
        "--hz", type=int, choices=(60, 90, 120), help="漫游或导览帧率上限，基准模式为仿真频率且不限帧"
    )
    parser.add_argument("--buffered",action="store_true",help="多缓冲一帧遮挡查询，转身时需检查迟显")
    parser.add_argument("--preroll", action="store_true", help="自动导览起步前静止半秒，复测时单列开销")
    parser.add_argument("--turns", action="store_true", help="播放或复测穿门与书柜急转路线")
    parser.add_argument("--near", action="store_true", help="跳过中心距离小于 6.5 米的物件遮挡查询，需复测性能")
    args = parser.parse_args()
    play(
        args.project.resolve(),
        args.editor.resolve(),
        args.mode,
        args.stock,
        args.legacy,
        args.previous,
        args.hz,
        args.buffered,
        args.preroll,
        args.turns,
        args.near,
    )
