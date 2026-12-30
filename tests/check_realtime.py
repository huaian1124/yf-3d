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
from ue_play import summarize, walk_metrics, walk_check, walk_layout
from ue_realtime import BUFFERED, LEGACY, MOTION, OPTIONS, prepare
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
    source = folder / "source"
    for sub in ("SourceArt", "Config", "Content"):
        (source / sub).mkdir(parents=True)
    for name in ("import", "verify", "capture"):
        (source / (name + ".json")).write_text('{"success":true}')
    (source / "YFShore.uproject").write_text('{"Plugins":[]}')
    room = dict(shore=dict(length=10.4), size=[6.6, 6.4, 3.3], bounds=dict(table=[-0.78,0.3,0.78,1.18]))
    (source / "SourceArt/manifest.json").write_text(json.dumps(dict(room=room)))
    for flag in (False, True):
        target = folder / str(flag)
        prepare(source, target, batch_details=flag)
        assert (target / "batch-details.json").exists() == flag
        assert not (target / "rain.json").exists()
    from unittest.mock import Mock, patch
    from ue_realtime import execute
    for flag in (True,False):
        target=folder/str(flag)
        if not flag:
            (target/"buffered.json").write_text("true")
        if flag:
            (target/"engine-aa.json").write_text("true")
        record=target/"movie.json"
        def complete(*args,**kw):
            assert kw["env"]["YF_ENGINE_AA"]==str(int(flag))
            assert kw["env"]["YF_BUFFERED"]==str(int(not flag))
            record.write_text('{"success":true}')
            return subprocess.CompletedProcess(args,0)
        with patch("ue_realtime.subprocess.run",side_effect=complete):
            execute(target,folder/"UnrealEditor.exe","movie",120)
    if sys.platform=="win32":
        from ue_play import play
        game=source/"Content/Walk.umap"
        game.touch()
        exe=folder/"UnrealEditor.exe"
        exe.touch()
        for flag in (False,True):
            with patch("ue_play.subprocess.Popen") as launch:
                play(source,exe,"walk",False,hz=90,buffered=flag)
                command=launch.call_args.args[0]
                assert ("r.NumBufferedOcclusionQueries 2" in command)==flag
                assert "bCaptureMouseOnLaunch" not in command
                assert "r.NeverOcclusionTestDistance" not in command
                assert "r.ScreenPercentage 100" in command and "t.MaxFPS 90" in command
        with patch("ue_play.subprocess.Popen") as launch:
            play(source, exe, "walk", False, buffered=True, near=True)
            command = launch.call_args.args[0]
            assert "/Game/Walk " in command and "r.NumBufferedOcclusionQueries 2" in command
            assert "r.NeverOcclusionTestDistance 650" in command
        for mode in ("tour", "walk"):
            with patch("ue_play.subprocess.Popen") as launch:
                try:
                    play(source, exe, mode, False, preroll=True)
                except SystemExit:
                    pass
                else:
                    raise AssertionError("不应允许旧工程或自由漫游预热")
                launch.assert_not_called()
        (source/"walk.json").write_text('{"lookout":true}')
        with patch("ue_play.subprocess.Popen") as launch:
            play(source,exe,"walk",False,hz=120,steady=True)
            command=launch.call_args.args[0]
            assert "ue_interact.py" in command and "r.ScreenPercentage 80" in command
            assert "r.Lumen.Reflections.Allow 0" in command and "r.SSR.Quality 2" in command
        with patch("ue_play.subprocess.Popen") as launch:
            play(source,exe,"walk",False,hz=90,steady=True,guide=True)
            env=launch.call_args.kwargs["env"]
            assert env["YF_WALK_PACE"]=="90" and env["YF_WALK_GUIDE"]=="1"
        with patch("ue_play.subprocess.Popen") as launch:
            play(source,exe,"walk",False,hz=90)
            env=launch.call_args.kwargs["env"]
            assert env["YF_WALK_PACE"]=="" and env["YF_WALK_GUIDE"]=="0"
        with patch("ue_play.subprocess.Popen") as launch:
            play(source,exe,"walk",False,hz=90,adaptive=True)
            cmd=launch.call_args.args[0]
            assert all(s in cmd for s in ("r.DynamicRes.OperationMode 2","r.DynamicRes.MinScreenPercentage 80",
                                           "r.DynamicRes.MaxScreenPercentage 100","r.DynamicRes.FrameTimeBudget 11.1111"))
            assert launch.call_args.kwargs["env"]["YF_WALK_PACE"]=="90"
        with patch("ue_play.subprocess.Popen") as launch:
            play(source,exe,"walk",False,hz=90,adaptive=True,resident=True)
            assert launch.call_args.args[0].count("-NoTextureStreaming")==1
            play(source,exe,"walk",False,hz=90,adaptive=True)
            assert "-NoTextureStreaming" not in launch.call_args.args[0]
        (source / "Content/Ready.umap").touch()
        (source / "Content/ReadyTour.uasset").touch()
        with patch("ue_play.subprocess.Popen") as launch:
            play(source, exe, "tour", False, hz=120, preroll=True)
            assert "/Game/Ready " in launch.call_args.args[0]
        (source / "Content/Turn.umap").touch()
        (source / "Content/TurnTour.uasset").touch()
        for mode, ready, warm in (("tour", False, False), ("walk", True, False), ("tour", True, True)):
            (source / "turn.json").write_text(json.dumps({"success": ready}))
            with patch("ue_play.subprocess.Popen") as launch:
                try:
                    play(source, exe, mode, False, turns=True, preroll=warm)
                except SystemExit:
                    pass
                else:
                    raise AssertionError("未拦截急转路线误用")
                launch.assert_not_called()
        with patch("ue_play.subprocess.Popen") as launch:
            play(source, exe, "tour", False, hz=120, turns=True)
            assert "/Game/Turn " in launch.call_args.args[0]
        with patch("ue_play.subprocess.Popen") as launch:
            try:
                play(source, exe, "benchmark", False, profile=True)
            except SystemExit:
                pass
            else:
                raise AssertionError("不能在离屏测试中混用窗口记录")
            launch.assert_not_called()
        folder_csv = source / "Saved/Profiling/CSV"
        folder_csv.mkdir(parents=True)
        for mode, hz in (("walk", 90), ("tour", 120)):
            sample = folder_csv / (mode + ".csv")
            def spawn(command, **kwargs):
                assert "-RenderOffscreen" not in command and "-usefixedtimestep" not in command
                assert "-NoSound" not in command and f"t.MaxFPS {hz}" in command
                assert "-ExitAfterCsvProfiling" in command and f"csvprofile frames={15 * hz}" in command
                sample.write_text("FrameTime\n" + "12\n" * (15 * hz))
                child = Mock()
                child.wait.return_value = 0
                return child
            with patch("ue_play.subprocess.Popen", side_effect=spawn), patch("ue_play.time.time", return_value=0):
                play(source, exe, mode, False, hz=hz, turns=mode == "tour", profile=True)
            report = json.loads(sample.with_suffix(".json").read_bytes())
            page = sample.with_suffix(".html").read_text("utf8")
            assert "__DATA__" not in page
            payload = json.loads(page.split('id="data" type="application/json">')[1].split("</script>")[0])
            assert payload["report"] == report and payload["values"] == [12.0] * 1167
            assert report["realtime"] and report["mode"] == mode and report["frames"] == 1167
            assert report["scene"] == ("Walk" if mode == "walk" else "Turn")
            sample.unlink()
        for windowed in (True, False):
            sample = folder_csv / "benchmark.csv"
            def run_benchmark(command, **kwargs):
                assert ("-RenderOffscreen" not in command) == windowed
                assert "-usefixedtimestep" in command and "t.MaxFPS 0" in command
                sample.write_text("FrameTime\n" + "10\n" * 1680)
                child = Mock()
                child.wait.return_value = 0
                return child
            with patch("ue_play.subprocess.Popen", side_effect=run_benchmark), patch("ue_play.time.time", return_value=0):
                play(source, exe, "benchmark", False, hz=120, turns=True, windowed=windowed)
            sample.unlink()
        for preset in ("passage", "room", "shelf"):
            def drive(command, **kwargs):
                assert "/Game/Walk " in command and "csvprofile frames=1800" in command
                assert "-DefaultViewportMouseCaptureMode=NoCapture" in command
                assert "-ini:Input:[/Script/Engine.InputSettings]:bCaptureMouseOnLaunch=False" in command
                expected = {"room": "W,Input.+key Gamepad_RightX -0.55", "passage": "W,Input.+key A", "shelf": "D"}
                assert "Input.+key " + expected[preset] + ",csv." in command
                raise StopIteration
            with patch("ue_play.subprocess.Popen", side_effect=drive) as launch:
                try:
                    play(source, exe, "walk", False, walk_test=preset)
                except StopIteration:
                    pass
                launch.assert_called_once()
        for mode, preset in (("walk", "W,quit"), ("tour", "room"), ("benchmark", "room")):
            with patch("ue_play.subprocess.Popen") as launch:
                try:
                    play(source, exe, mode, False, walk_test=preset)
                except SystemExit:
                    pass
                else:
                    raise AssertionError("急转或未知输入方案未拦截")
                launch.assert_not_called()
    assert BUFFERED=={"r.NumBufferedOcclusionQueries":2}
    assert MOTION["r.ScreenPercentage"]==100
    for key,v in MOTION.items():
        if key!="r.ScreenPercentage":
            assert f"{key} {v}" in OPTIONS.split(",")
    assert "r.MotionBlurQuality 0" in OPTIONS and "r.MotionBlurQuality 2" in LEGACY
    for config in (LEGACY, OPTIONS):
        assert "r.AntiAliasingMethod 2" in config
        assert "r.ScreenPercentage " not in config
    csv = folder / "frames.csv"
    sample = walk_metrics([(3, 4, 179), (0, 0, -179), (0, 0, -179)], [9, 12, 70])
    assert sample == dict(distance_m=0.05, yaw_deg=2.0, motion_frames=1, motion_peak_ms=12)
    header = "FrameTime,View/PosX,View/PosY,View/ForwardX,View/ForwardY\n"
    csv.write_text(header + "10,0,0,1,0\n" * 1400)
    still = summarize(csv, 120, realtime=True, walk=True)
    assert still["motion_frames"] == 0 and still["motion_peak_ms"] is None
    csv.write_text(header + "10,0,0,1,0\n" * 1399 + "10,nan,0,1,0\n")
    assert "track" not in summarize(csv, 120, realtime=True, walk=True)
    layout = dict(gap=1.575, boxes={"table": [-0.78, 0.30, 0.78, 1.18]})
    points = [(65, 278, 0), (-330, -18, 0), (-565, -275, 0)]
    summary = dict(distance_m=8.68, yaw_deg=0)
    assert walk_check("passage", points, layout, summary) == "通过"
    assert walk_check("passage", points, layout, dict(summary, yaw_deg=45)) != "通过"
    assert walk_check("passage", points[::2], layout, summary) != "通过"
    points.insert(1, (0, -50, 0))
    assert walk_check("passage", points, layout, summary) != "通过"
    csv.write_text("FrameTime\n" + "10\n" * 798 + "20\n" * 42 + "100\n" * 60)
    assert summarize(csv) == dict(
        frames=840,
        longest_over_budget=42,
        route_over_33ms=0,
        fps=95.24,
        p95_ms=10.0,
        p99_ms=20.0,
        first_second_peak_ms=10.0,
        route_peak_ms=20.0,
        worst_frame=799,
        over_33ms=0,
        over_budget=42,
    )
    csv.write_text("FrameTime\n10\n10\n105\n" + "10\n" * 837)
    hitch = summarize(csv)
    assert hitch["worst_frame"] == 3 and hitch["first_second_peak_ms"] == 105
    assert hitch["route_over_33ms"]==0 and hitch["longest_over_budget"]==1
    assert hitch["over_33ms"] == 1 and hitch["route_peak_ms"] == 10
    csv.write_text("FrameTime\n"+"10\n"*60+"45\n"*3+"10\n"*777)
    stalled=summarize(csv)
    assert stalled["longest_over_budget"]==3 and stalled["route_over_33ms"]==3
    for hz in (90, 120):
        csv.write_text("FrameTime\n" + "10\n" * (14 * hz))
        assert summarize(csv, hz) == dict(
            frames=14 * hz,
            longest_over_budget=0 if hz == 90 else 1680,
            route_over_33ms=0,
            fps=100.0,
            p95_ms=10.0,
            p99_ms=10.0,
            first_second_peak_ms=10.0,
            route_peak_ms=10.0,
            worst_frame=1,
            over_33ms=0,
            over_budget=0 if hz == 90 else 1680,
        )
    for hz in (60, 90, 120):
        csv.write_text("FrameTime\n80\n" + "5\n" * (hz // 2 - 1) + "6\n" * (14 * hz - 1) + "45\n")
        warm = summarize(csv, hz, preroll=True)
        assert warm["preroll_frames"] == hz // 2 and warm["frames"] == 14 * hz
        assert warm["preroll_total_ms"] == 80 + 5 * (hz // 2 - 1)
        assert warm["preroll_peak_ms"] == warm["overall_peak_ms"] == 80
        assert warm["first_second_peak_ms"] == 6 and warm["route_peak_ms"] == 45
        assert warm["worst_frame"] == 14 * hz and warm["overall_over_33ms"] == 2
        assert warm["over_33ms"] == 1
        csv.write_text("FrameTime\n" + "6\n" * (14 * hz + hz // 2 - 1))
        try:
            summarize(csv, hz, preroll=True)
        except SystemExit:
            pass
        else:
            raise AssertionError("没有拦截预热后少采的尾帧")
    csv.write_text("FrameTime\n" + "10\n" * 99 + "140\n" + "10\n" * 1287 + "500\n")
    live = summarize(csv, 120, realtime=True)
    assert live["frames"] == 1387 and live["elapsed_ms"] == 14000
    assert live["first_second_peak_ms"] == 140 and live["route_peak_ms"] == 10
    assert live["worst_at_ms"] == 990 and live["over_33ms"] == 1
    csv.write_text("FrameTime\n" + "20\n" * 25 + "10\n" * 1400)
    warm = summarize(csv, 90, preroll=True, realtime=True)
    assert warm["preroll_frames"] == 25 and warm["frames"] == 1400
    assert warm["elapsed_ms"] == 14000 and warm["worst_at_ms"] == 0
    for tail in ("", "nan", "0", "结束"):
        csv.write_text("FrameTime\n" + "10\n" * 1399 + tail)
        try:
            summarize(csv, 90, realtime=True)
        except SystemExit:
            pass
        else:
            raise AssertionError("未拒绝窗口采样缺帧或无效数据")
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
    if (root / "film.json").is_file():
        mode=json.loads((root/"film.json").read_bytes())
        assert mode in ("native","high")
        movie=json.loads((root/"movie.json").read_bytes())
        assert movie["success"] and not movie["inspection"]
        assert movie["size"]==([2880,1620] if mode=="high" else [1920,1080])
        assert movie["frames"]==14*movie["fps"]
        assert (root/"Lakeside.mp4").is_file()
        audit_record=json.loads((root/"audit.json").read_bytes())
        assert audit_record["decoded"]==audit_record["distinct"]==movie["frames"]
    weather = {p.stem for p in (root / "Content/Weather").glob("*.uasset")}
    rain = root / "rain.json"
    weather.discard("YF_Glass")
    route = json.loads((root / "route.json").read_bytes())
    if not rain.exists() and route.get("batches"):
        expected = {"SM_Batch_" + k for k in route["batches"]}
        assert expected <= weather and sum(route["batches"].values()) > len(expected)
        weather -= expected
    if rain.exists():
        assert json.loads(rain.read_bytes()) == {"weather": "rain", "layers": 12}
        extra = {"YF_" + k for k in ("Rain", "Beads", "Steam", "Loam", "WetOak")}
        extra.update("SM_Batch_" + k for k in ("bolt", "cage", "fringe"))
        decoration = weather & {"SM_Batch_spine", "SM_Batch_foil"}
        assert len(decoration) == 1
        extra.update(decoration)
        if "YF_Celadon" in weather:
            extra.update("YF_" + n for n in ("Celadon", "Porcelain", "Infusion", "Citrus"))
        if "YF_Bank" in weather:
            extra.add("YF_Bank")
        if "YF_Bark" in weather:
            extra.add("YF_Bark")
        if "YF_Leaf" in weather:
            extra.add("YF_Leaf")
        if "YF_Worktop" in weather:
            extra.update("YF_" + n for n in ("Shade", "Pages", "Planter", "Worktop", "Binding", "Leaf"))
        assert extra <= weather
        weather -= extra
    if route.get("grove"):
        assert {"YF_ReadingCover","YF_Cedar"} <= weather
        weather -= {"YF_ReadingCover","YF_Cedar"}
    if "YF_Ridge" in weather:
        weather.remove("YF_Ridge")
    if route.get("waterline"):
        assert "YF_LakeRock" in weather and route["water"].split(".")[-1] in weather
        weather.remove("YF_LakeRock")
        for log in (root/"Saved/Logs").glob("YFShore*.log"):
            assert not any("Failed to compile Material" in line and
                           ("YF_Water_" in line or "YF_LakeRock" in line)
                           for line in log.read_text("utf8",errors="replace").splitlines())
    assert len(weather) == 5
    layout = walk_layout(root)
    props = {key for key in layout["boxes"] if key.startswith("sr_")}
    walk = json.loads((root / "walk.json").read_bytes())
    assert (
        walk["success"]
        and walk["guards"] == (29 if walk.get("lookout") else 21) + len(props)
        and len(walk["checks"]) == (13 if walk.get("lookout") else 6) + len(props) and props <= walk["checks"].keys()
        and all(walk["checks"].values())
    )
    if (root / "turn.json").exists():
        turns = json.loads((root / "turn.json").read_bytes())
        assert turns["success"] and turns["clearance_cm"] == 35 and turns["fps"] == 60
        keys = turns["keys"]
        assert keys[0][0] == 0 and keys[-1][0] == 840
        assert [(a[0], b[0]) for a, b in zip(keys, keys[1:]) if a[2] != b[2]] == [(210, 240), (666, 696), (732, 762)]
        for a, b in zip(keys, keys[1:]):
            assert b[0] > a[0] and 1.5 * 60 * abs(b[1] - a[1]) / (b[0] - a[0]) <= walk["speed"]
        for name in ("Turn.umap", "TurnTour.uasset"):
            assert (root / "Content" / name).stat().st_size > 1000
    assert walk_layout(root)["boxes"]["table"] == [-0.78, 0.3, 0.78, 1.18]
    if (root / "lit-glass.json").is_file():
        assert not rain.exists() and json.loads((root / "lit-glass.json").read_bytes()) is True
        assert route["lit_panes"] == walk["lit_panes"]
        assert len(set(route["lit_panes"])) == 3 and sum(k.startswith("slider_") for k in route["lit_panes"]) == 1
        assert (root / "Content/Weather/YF_Glass.uasset").is_file()
        for log in (root/"Saved/Logs").glob("YFShore*.log"):
            assert not any("YF_Glass" in line and "Failed to compile Material" in line
                           for line in log.read_text("utf8", errors="replace").splitlines())
    else:
        assert not route.get("lit_panes") and not walk.get("lit_panes")
    if "preroll_frames" in route:
        assert route["preroll_frames"] == 30
        for name in ("Ready.umap", "ReadyTour.uasset"):
            assert (root / "Content" / name).stat().st_size > 1000
    assert route["success"] and (route["frames"], route["fps"], route["doors"]) == (840, 60, 6)
    if (root / "views.json").is_file():
        from PIL import Image, ImageStat
        views = json.loads((root / "views.json").read_bytes())
        base={"room.png","inside.png","threshold.png","dock.png","edge.png","reverse.png","tea.png","mooring.png"}
        surfaces = {f"{key}.png" for key in ("boards", "house", "post", "joint", "front", "cladding", "entry", "corner")}
        plants = {f"{key}.png" for key in ("orchid", "petals", "stand", "reading", "hall", "reeds")}
        lookout = {f"{key}.png" for key in ("glasses","support","bridge","landing","seat","back","scope")}
        water = {f"{key}.png" for key in ("column","edge","opposite","dock","side","low")}
        assert views["success"] and set(views["images"]) in (base,base|{"column.png","opposite.png"},surfaces,plants,water,lookout)
        if set(views["images"]) == water:
            assert views["water"] == walk["water"]
            if "waterline" in walk:
                assert views["wet_rocks"] == 108
        for file in views["images"]:
            with Image.open(root / "WalkViews" / file) as im:
                assert im.size == (1920, 1080) and ImageStat.Stat(im.convert("L")).stddev[0] > 10
    if "water" in route or "water" in walk:
        assert route["water"] == walk["water"] and walk["water"].startswith("/Game/Weather/")
    if route.get("grove"):
        assert route["grove"] == walk["grove"] and len(walk["grove"])==4
    if "waterline" in route or "waterline" in walk:
        assert route["waterline"] == walk["waterline"] == [18,18,60,68]
    if "vegetation" in route or "vegetation" in walk:
        assert route["vegetation"] == walk["vegetation"]
        if "YF_Bank" in {p.stem for p in (root / "Content/Weather").glob("*.uasset")}:
            assert walk["vegetation"] == [92, 92, 96, 96, 98, 98, 760, 760]
    if "sky" in route or "sky" in walk:
        assert route["sky"] == walk["sky"] == "/Game/Sky/YFLake.YFLake"
        assert (root / "Content/Sky/YFLake.uasset").is_file()
        if rain.exists():
            assert "YF_Bark" in {p.stem for p in (root / "Content/Weather").glob("*.uasset")}
    print("关卡、相机序列、风场水面材质与阻挡记录通过")
if args.video:
    video = args.video
    ff = tool("ffmpeg")
    movie = (args.project or video.parent) / "movie.json"
    fps = json.loads(movie.read_bytes())["fps"] if movie.exists() else 60
    assert fps in (60, 90, 120)
    info = audit(video, ff, tool("ffprobe"), 14 * fps, fps, [1920, 1080], False)
    lines = subprocess.check_output(
        [ff, "-v", "error", "-xerror", "-i", video, "-f", "framemd5", "-"], text=True
    )
    decoded = [l.split(",")[-1] for l in lines.splitlines() if not l.startswith("#")]
    assert len(decoded) == len(set(decoded)) == 14 * fps
    print(len(decoded), "个不同解码画面", info, "SHA256", hashlib.sha256(video.read_bytes()).hexdigest())
