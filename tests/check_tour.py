"""从发布工程复算机位、验证两种渲染器和离线交互。"""

import argparse
from pathlib import Path
import json
import math
import sys
import tempfile
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=root / "skills/yf-3d")
parser.add_argument("project", type=Path)
args = parser.parse_args()
sys.path.insert(0, str(args.skill.resolve() / "scripts"))
from cinematic import frame_scene
from studio import stage, read_glb, STUDIOS
from video import camera_tour

d = args.project
r = json.loads((d / "report.json").read_bytes())
v = r["video"]
track = json.loads((d / "tour.json").read_bytes())
assert v["frames"] == v["audit"]["decoded"] == len(track["frames"])
assert r["tour"] == track["stops"] and v["shot"] == "tour"
with tempfile.TemporaryDirectory() as tmp:
    wd = Path(tmp)
    base = wd / "render.glb"
    preset = r["rendering"]
    stage(
        d / "model.glb",
        base,
        r["parts"].values(),
        STUDIOS[preset["studio"]],
        r["size"],
        preset["angle"],
        True,
        next(a["position"] for a in reversed(r["proof"]) if a["view"] == 1),
    )
    actual = camera_tour(wd, r["images"], v["size"], v["fps"], v["frames"])
    assert track == actual
    side = camera_tour(wd, r["images"], [720, 1280], 60, 97)
    assert len(side["frames"]) == 97 and side["frames"][0][3] > track["frames"][0][3]
    try:
        camera_tour(wd, r["images"], v["size"], 60, 2)
    except SystemExit:
        pass
    else:
        raise AssertionError("过短的导览不能包含全部目标")
    scene = read_glb(base)[0]
    args.shot = "tour"
    args.tour = track
    for marker in track["stops"]:
        i = marker["frame"]
        x, y, z, f = track["frames"][i]
        preview = frame_scene(scene, {}, {}, args, i / v["frames"])
        cam = next(n for n in preview["nodes"] if n.get("camera") == 0)
        assert cam["translation"] == [x, y, z] and cam["rotation"] == track["rotation"]
        assert preview["cameras"][0]["perspective"]["yfov"] == f
        if marker["target"]:
            original = next(a["camera"] for a in r["images"] if a.get("closeup") == marker["target"])
            assert math.dist([x, y, z], original["position"]) < 1e-8
    assert len({tuple(row) for row in track["frames"]}) == v["frames"]

with sync_playwright() as api:
    c = api.chromium
    browser = c.launch(headless=True, **({} if Path(c.executable_path).exists() else {"channel": "chrome"}))
    page = browser.new_page(offline=True, viewport=dict(width=1180, height=760))
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto((d / "viewer.html").resolve().as_uri())
    page.locator("output[hidden]").wait_for(state="attached", timeout=30000)
    btn = page.locator("#tour")
    btn.click()
    assert btn.get_attribute("aria-pressed") == "true"
    canvas = page.locator("canvas")
    a = canvas.screenshot()
    page.wait_for_timeout(400)
    assert canvas.screenshot() != a
    btn.click()
    assert btn.get_attribute("aria-pressed") == "false"
    page.locator("#ox").fill("8.25")
    assert btn.is_disabled()
    page.locator("#reset").click()
    assert btn.is_enabled()
    assert not errors, errors
    browser.close()
print("导览关键帧、竖屏适配、缓存轨迹、RTX 机位和离线播放通过", v["frames"])
