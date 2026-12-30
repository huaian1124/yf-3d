"""启动湖岸自由漫游、自动导览，或用同一条 UE 路线记录帧耗时。"""

import argparse
import csv
import json
import math
import os
from pathlib import Path
import subprocess
import time
import sys
from trail import SECONDS, complete

from planner import require
from ue_realtime import BUFFERED, LEGACY, MOTION, OPTIONS, RAIN41, environment


# 仅在 UE 本次运行中保持输入，退出后不会改变玩家按键绑定。
WALK_TESTS = {
    "passage": ("W", "A"),
    "room": ("W", "Gamepad_RightX -0.55"),
    "shelf": ("D",),
}


def walk_metrics(points, values):
    """在 UE 平面坐标（厘米）中统计移动与水平转向，跨越正负 180 度取短弧。"""
    distance = rotation = 0.0
    moving = []
    for i, (a, b) in enumerate(zip(points, points[1:]), 1):
        step = math.hypot(b[0] - a[0], b[1] - a[1])
        turn = abs(math.remainder(b[2] - a[2], 360))
        distance += step
        rotation += turn
        if step >= 0.05 or turn >= 0.05:
            moving.append(values[i])
    return dict(
        distance_m=round(distance / 100, 3),
        yaw_deg=round(rotation, 2),
        motion_frames=len(moving),
        motion_peak_ms=round(max(moving), 3) if moving else None,
    )


# UE 的不同线程可能错开计时。这些行只作为同帧线索，不能将耗时直接相加。
COUNTERS = {
    "stream": "Exclusive/GameThread/EventWait/RenderAssetStreaming",
    "render_wait": "Exclusive/RenderThread/EventWait",
    "game": "GameThreadTime",
    "render": "RenderThreadTime",
    "pending": "TextureStreaming/PendingStreamInData",
    "vram": "GPUMem/LocalUsedMB",
}


def summarize(path, hz=60, preroll=False, realtime=False, walk=False, seconds=14):
    lead = hz // 2 if preroll else 0
    count = seconds * hz + lead
    with path.open(encoding="utf-8-sig") as stream:
        rows = csv.DictReader(stream)
        if realtime:
            # 按帧开始时刻划段，完整保留穿过边界的长帧。
            values = []
            fractions = [] if "DynamicResolutionPercentage" in (rows.fieldnames or ()) else None
            gpu = [] if "GPUTime" in (rows.fieldnames or ()) else None
            metrics = {k:[] for k,col in COUNTERS.items() if col in (rows.fieldnames or ())}
            starts = []
            columns = ("View/PosX", "View/PosY", "View/ForwardX", "View/ForwardY")
            points = [] if walk and set(columns).issubset(rows.fieldnames or ()) else None
            elapsed = 0.0
            offset = 500 if preroll else 0
            for row in rows:
                try:
                    dt = float(row["FrameTime"])
                except (ValueError, KeyError, TypeError):
                    raise SystemExit("窗口采样中断或帧耗时无效")
                require(math.isfinite(dt) and dt > 0, "窗口帧耗时无效")
                if points is not None:
                    try:
                        x, y, fx, fy = (float(row[k]) for k in columns)
                        if not all(math.isfinite(v) for v in (x, y, fx, fy)) or math.hypot(fx, fy) < 1e-5:
                            raise ValueError
                        points.append((x, y, math.degrees(math.atan2(fy, fx))))
                    except (ValueError, TypeError):
                        # 旧工程或缺失的视点列仍可复核帧耗时，不把缺失数据当作静止。
                        points = None
                if gpu is not None:
                    try:
                        cost = float(row["GPUTime"])
                        if not math.isfinite(cost) or cost < 0:
                            raise ValueError
                        gpu.append(cost)
                    except (TypeError, ValueError):
                        gpu = None
                if fractions is not None:
                    try:
                        fraction = float(row["DynamicResolutionPercentage"])
                        if not math.isfinite(fraction) or not 0 < fraction <= 100.01:
                            raise ValueError
                        fractions.append(round(fraction,3))
                    except (TypeError,ValueError):
                        fractions = None
                for key, samples in metrics.items():
                    try:
                        value = float(row[COUNTERS[key]])
                        samples.append(round(value,4) if math.isfinite(value) and value >= 0 else None)
                    except (TypeError, ValueError):
                        samples.append(None)
                starts.append(elapsed - offset)
                values.append(dt)
                elapsed += dt
                if elapsed >= seconds*1000 + offset:
                    break
            require(elapsed >= seconds*1000 + offset, f"窗口记录不足 {seconds} 秒运动段")
            lead = sum(t < 0 for t in starts)
            first = sum(0 <= t < 1000 for t in starts)
            count = len(values)
            require(0 < first < count - lead, "窗口记录缺少首秒或后续样本")
        else:
            first = hz
            values = [float(row["FrameTime"]) for _, row in zip(range(count), rows)]
            require(
                len(values) == count and all(v > 0 and math.isfinite(v) for v in values),
                f"不足 {count} 个有效帧间隔",
            )
    # 预热的开销和全程峰值单列，不将预热混入运动段。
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
    if realtime:
        extra.update(
            frame_ms=values,
            elapsed_ms=round(sum(values), 3),
            worst_at_ms=round(starts[lead + values.index(max(values))], 3),
        )
        if metrics:
            signals = {k:v[lead:] for k,v in metrics.items()}
            extra["signals"] = signals
            extra["counter_peaks"] = {
                k:max((x for x in series if x is not None), default=None)
                for k,series in signals.items()
            }
            # 只排除首秒后排序，保留全程帧时间与首秒数据。
            peaks = sorted(range(first,count),key=values.__getitem__,reverse=True)
            extra["route_peaks"] = [
                dict(frame=i+1, at_ms=round(sum(values[:i]),3), frame_ms=values[i],
                     gpu_ms=gpu[lead+i] if gpu else None, **{k:v[i] for k,v in signals.items()})
                for i in peaks[:5] if i==peaks[0] or values[i]>1000/30
            ]
        if fractions:
            extra["scale_trace"] = fractions[lead:]
            extra["scale_min"] = min(extra["scale_trace"])
            extra["scale_max"] = max(extra["scale_trace"])
        if gpu and any(gpu[lead:]):
            costs = sorted(gpu[lead:])
            extra["gpu_p99_ms"] = round(costs[math.ceil(count*.99)-1],3)
            extra["gpu_p50_ms"] = round(costs[math.ceil(count*.50)-1],3)
            extra["gpu_ms"] = gpu[lead:]
        if points is not None:
            points = points[lead:]
            extra.update(walk_metrics(points, values), track=points)
    ordered = sorted(values)
    run=longest=0
    for elapsed in values:
        run=run+1 if elapsed>1000/hz else 0
        longest=max(longest,run)
    return dict(
        **extra,
        longest_over_budget=longest,
        route_over_33ms=sum(v > 1000/30 for v in values[first:]),
        frames=count,
        fps=round(count * 1000 / sum(values), 2),
        p95_ms=round(ordered[math.ceil(count * 0.95) - 1], 3),
        p99_ms=round(ordered[math.ceil(count * 0.99) - 1], 3),
        first_second_peak_ms=round(max(values[:first]), 3),
        route_peak_ms=round(max(values[first:]), 3),
        worst_frame=values.index(ordered[-1]) + 1,
        over_33ms=sum(v > 1000 / 30 for v in values),
        over_budget=sum(v > 1000 / hz for v in values),
    )


def walk_layout(root):
    """只导出与漫游阻挡体对应的平面尺寸，不把整个工程清单写入报告。"""
    path = root / "SourceArt/manifest.json"
    if not path.is_file():
        return None
    try:
        room = json.loads(path.read_bytes())["room"]
        x, y, _ = room["size"]
        gap = room["shore"]["opening"]
        boxes = {name: room["bounds"][name] for name in ("table", "shelf", "sofa", "lamp", "tree")}
        boxes.update((k,v) for k,v in room["bounds"].items() if k.startswith("sr_"))
        if not all(len(box) == 4 for box in boxes.values()):
            return None
        if not all(isinstance(v, (float, int)) and math.isfinite(v) and abs(v) < 100
                   for v in (x, y, gap, *(v for box in boxes.values() for v in box))):
            return None
        return dict(width=x, depth=y, gap=gap, boxes=boxes, lookout=bool(room.get("lookout")))
    except (TypeError, ValueError, KeyError, OverflowError):
        return None


def walk_check(name, points, layout, report):
    """只验收标准湖屋的模拟输入。保留偏离路线的记录供复查。"""
    if not layout or not points:
        return "缺少视点或布局数据"
    # 标准 Walk 的坐标为厘米，终点允许 10 厘米偏差。输入被打断时不能把原地计时算成通行。
    end_x, end_y, length, yaw = {
        "room": (246, 18, 16.14, 630),
        "passage": (-565, -275, 8.68, 0),
        "shelf": (295, 155, 3.23, 0),
    }[name]
    if (math.dist(points[0][:2], (65, 278)) > 10 or math.dist(points[-1][:2], (end_x, end_y)) > 10
            or abs(report["distance_m"] - length) > 0.5 or abs(report["yaw_deg"] - yaw) > 10):
        return "起终点、路程或转向偏离标准路线"
    if name == "passage" and not any(abs(x + 330) < 5 and abs(y) <= layout["gap"] * 50 - 35 for x, y, _ in points):
        return "未经过玻璃门净开口"
    for left, front, right, back in layout["boxes"].values():
        for x, y, _ in points:
            dx = max(left * 100 - x, 0, x - right * 100)
            dy = max(-back * 100 - y, 0, y + front * 100)
            if math.hypot(dx, dy) < 34:
                return "采样点侵入家具阻挡范围"
    return "通过"


def save_profile(path, report, values, points, layout):
    template = (Path(__file__).resolve().parents[1] / "assets/profile.html").read_text("utf8")
    payload = dict(report=report, values=values, track=points, layout=layout)
    if report.get("guide") and report.get("complete"):
        from trail import TRAIL
        payload["views"] = TRAIL["views"]
    data = json.dumps(payload, allow_nan=False).replace("<", r"\u003c")
    with path.with_suffix(".html").open("x", encoding="utf8") as out:
        out.write(template.replace("__DATA__", data))
    with path.with_suffix(".json").open("x", encoding="utf8") as out:
        json.dump(report, out, indent=2)


def play(root, editor, mode, stock, legacy=False, previous=False, hz=None, buffered=False, preroll=False, turns=False, near=False, profile=False, windowed=False, walk_test=None, steady=False, guide=False, adaptive=False, resident=False):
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
    if walk_test is not None:
        require(mode == "walk" and walk_test in WALK_TESTS, "模拟输入只能用于指定的 Walk 测试")
        profile = True
    benchmark = mode == "benchmark"
    require(not windowed or benchmark, "--windowed 仅用于固定步长基准")
    require(not (benchmark and profile), "窗口记录仅适用于 walk 和 tour")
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
    if adaptive:
        require(mode=="walk", "动态画质仅支持 Walk")
        steady = True
    if steady:
        require(not (stock or legacy or previous), "稳帧档不能与历史画质档混用")
        # 给 TAA 重建保留固定像素预算，避免负载临界时反复切换画质。
        fraction = 80
        commands.extend([f"r.ScreenPercentage {fraction}", "r.TemporalAA.Upsampling 1",
                         "r.Shadow.Virtual.SMRT.RayCountDirectional 2",
                         "r.Shadow.Virtual.SMRT.SamplesPerRayDirectional 2",
                         "r.Lumen.ScreenProbeGather.RadianceCache.NumProbesToTraceBudget 48",
                         "r.VolumetricFog.GridPixelSize 24", "r.VolumetricFog.GridSizeZ 40",
                         "r.Lumen.Reflections.Allow 0", "r.SSR.Quality 2",
                         "r.Shadow.Virtual.ResolutionLodBiasDirectional 0",
                         "r.Lumen.ScreenProbeGather.IntegrateDownsampleFactor 2",
                         "r.Lumen.ScreenProbeGather.ShortRangeAO 0"])
    if adaptive:
        # 仅调整内部采样。若平台不支持动态分辨率，仍保留稳帧档固定比例。
        commands.extend(["r.DynamicRes.MinScreenPercentage 80", "r.DynamicRes.MaxScreenPercentage 100",
                         f"r.DynamicRes.FrameTimeBudget {1000/rate:.4f}", "r.DynamicRes.OperationMode 2"])
    interactive = mode == "walk" and (root/"walk.json").is_file() and json.loads((root/"walk.json").read_bytes()).get("lookout")
    require(not guide or interactive and not walk_test, "完整导览需要观景台 Walk，不能同时使用模拟按键")
    seconds = SECONDS if guide else 14
    if interactive:
        script = Path(__file__).with_name("ue_interact.py").resolve().as_posix()
        require(not any(c in script for c in (',','"', '\n', '\r', '|')), "技能路径含控制字符")
        commands.append("py " + script)
    if near:
        # 只对中心距离小于 6.5 米的包围球跳过遮挡查询，保留远处剔除。
        commands.append("r.NeverOcclusionTestDistance 650")
    if buffered:
        commands.extend(f"{k} {v}" for k,v in BUFFERED.items())
    if walk_test:
        commands.extend("Input.+key " + key for key in WALK_TESTS[walk_test])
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
    if resident:
        cmd.append("-NoTextureStreaming")
    if walk_test:
        # 视口捕获模式和启动时自动捕获是独立设置，仅覆盖本次模拟输入进程。
        cmd.extend(["-DefaultViewportMouseCaptureMode=NoCapture",
                    "-ini:Input:[/Script/Engine.InputSettings]:bCaptureMouseOnLaunch=False"])
    if benchmark:
        cmd.extend(
            [
                "-unattended",
                "-NoSound",
                *([] if windowed else ["-RenderOffscreen"]),
                "-ForceRes",
                "-usefixedtimestep",
                f"-fps={rate}",
            ]
        )
    if benchmark or profile:
        cmd.append("-ExitAfterCsvProfiling")
        commands.extend(["csv.UseLegacyFrameTime 1", f"csvprofile frames={(seconds+1) * rate}"])
    # Windows 原生命令行要求引号包住指令值，避免空格截断指令。
    require(os.name == "nt", "此启动入口面向 Windows")
    commandline = subprocess.list2cmdline(cmd) + ' -ExecCmds="' + ",".join(commands) + '"'
    start = time.time()
    env = dict(environment(root),YF_WALK_GUIDE=str(int(guide)),
               YF_WALK_PACE=str(rate) if interactive and steady else "")
    child = subprocess.Popen(commandline, cwd=editor.parent, env=env)
    if benchmark or profile:
        require(child.wait(timeout=900) == 0, "UE 进程异常退出")
        files = [p for p in (root / "Saved/Profiling/CSV").glob("*.csv") if p.stat().st_mtime >= start]
        require(len(files) == 1, "需要本次唯一的 CSV")
        report = dict(stock=stock, legacy=legacy, previous=previous, buffered=buffered,
                      turns=turns, near=near, hz=rate, **summarize(files[0], rate, preroll, profile, mode == "walk",seconds))
        report["resident"] = resident
        report["adaptive"] = adaptive
        report["screen_percentage"] = None if adaptive else fraction if steady else 100
        if adaptive and not report.get("scale_trace"):
            print("未获得动态分辨率读数，无法确认实际内部比例",file=sys.stderr)
        if benchmark:
            report["windowed"] = windowed
        if profile:
            values = report.pop("frame_ms")
            report.update(mode=mode, scene=scene, realtime=True)
            points = report.pop("track", None)
            layout = walk_layout(root) if points else None
            if guide:
                report["guide"] = True
                report["complete"] = complete(points)
            if walk_test:
                report.update(walk_test=walk_test, route_check=walk_check(walk_test, points, layout, report))
            save_profile(files[0], report, values, points, layout)
        report.pop("signals",None)
        report.pop("gpu_ms",None)
        report.pop("scale_trace",None)
        print(json.dumps(report))
        if guide:
            require(report["complete"],"导览未经过全部验收点，请核实轨迹")
        if walk_test:
            require(report["route_check"] == "通过", "模拟行走复测未通过，详见本次记录")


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
    parser.add_argument("--guide",action="store_true",help="在 Walk 中体验从茶几到望远镜的全程导览，WASD 可接管")
    parser.add_argument("--resident",action="store_true",help="小场景启动时加载全部纹理层级并驻留，额外占用显存")
    parser.add_argument("--adaptive",action="store_true",help="Walk 稳帧画质下按 GPU 负载在 80% 到 100% 间调整内部渲染比例")
    parser.add_argument("--steady",action="store_true",help="稳帧档，降低内部渲染比例并限制阴影和雾的开销")
    parser.add_argument("--near", action="store_true", help="跳过中心距离小于 6.5 米的物件遮挡查询，需复测性能")
    parser.add_argument("--profile", action="store_true", help="正常窗口计时，录满采样帧后退出，在 CSV 旁保存 HTML 和 JSON")
    parser.add_argument("--windowed", action="store_true", help="以正常窗口复测不限帧固定步长路线")
    parser.add_argument("--walk-test", choices=WALK_TESTS, help="用 UE 内部模拟输入走动，自动计时并退出")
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
        args.profile,
        args.windowed,
        args.walk_test,
        args.steady,
        args.guide,
        args.adaptive,
        args.resident,
    )
