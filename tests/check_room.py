"""检查房间尺度、自动布置、越界拒绝、离线漫游和同路线绘制成本。"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=root / "skills/yf-3d")
parser.add_argument("--page", type=Path)
args = parser.parse_args()
scripts = args.skill.resolve() / "scripts"
sys.path.insert(0, str(scripts))
from room import layout, build_room, verify_room
from render import bob

source = root / "examples/reading-room.json"
example = json.loads(source.read_text("utf-8-sig"))
assert layout(example) == layout(example)
for config in [
    {"size_mm": [5000, 6400, 3200]},
    {**example, "positions_mm": {"table": [0, -1500]}},
    {**example, "positions_mm": {"tree": [2900, 1000]}},
    {**example, "positions_mm": {"lamp": [1800, 600], "shelf": [1800, 600]}},
]:
    try:
        layout(config)
    except SystemExit:
        pass
    else:
        raise AssertionError(config)

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    for size in ([6000, 5600, 3000], [9000, 9000, 4200]):
        file = folder / "room.json"
        file.write_text(json.dumps({"size_mm": size}))
        script, room = build_room(file)
        verify_room(room, bob(script, folder))
        assert room["triangles"] < 50000
    anchored = layout({**example, "positions_mm": {"lamp": [-2500, 2150]}})
    assert anchored["bounds"]["tree"] != layout(example)["bounds"]["tree"]
    out = folder / "result"
    cmd = [
        sys.executable,
        "-X",
        "utf8",
        scripts / "render.py",
        source,
        out,
        "--room",
        "--size",
        "480",
        "270",
        "--spp",
        "5",
    ]
    assert (
        subprocess.run([*cmd, "--mp4", "--shot", "orbit"], capture_output=True).returncode
        and not out.exists()
    )
    subprocess.run(cmd, check=True)
    report = json.loads((out / "report.json").read_bytes())
    assert report["room"]["bounds"] == layout(example)["bounds"]
    assert (out / "viewer.html").is_file() and (out / "room.json").read_bytes() == source.read_bytes()
    print("布局与 Bob 建模通过", report["room"]["meshes"], report["room"]["triangles"])

if args.page:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        chrome = p.chromium
        browser = chrome.launch(
            headless=True, **({} if Path(chrome.executable_path).exists() else {"channel": "chrome"})
        )
        runs = []
        for mode in ["#baseline", ""]:
            page = browser.new_page(viewport={"width": 1920, "height": 1080}, offline=True)
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(args.page.resolve().as_uri() + mode)
            page.locator("output[hidden]").wait_for(state="attached")
            page.locator("#meter").click()
            page.locator("#tour").click()
            page.wait_for_timeout(700)
            run = page.evaluate("""async()=>{
              const canvas=document.querySelector("canvas");
              const gl=canvas.getContext("webgl2");
              const ext=gl.getExtension("WEBGL_debug_renderer_info");
              const ticks=[];
              await new Promise(resolve=>requestAnimationFrame(function next(t){
                ticks.push(t);
                if(t-ticks[0]<5000)requestAnimationFrame(next);else resolve();
              }));
              const dt=ticks.slice(1).map((v,i)=>v-ticks[i]).sort((x,y)=>x-y);
              return {gpu:ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):"unknown",
                size:[canvas.width,canvas.height],frames:dt.length,over17ms:dt.filter(t=>t>17).length,
                fps:1000*dt.length/(ticks.at(-1)-ticks[0]),p95_ms:dt[Math.floor(dt.length*.95)],
                draws:Number(document.querySelector("#meter").textContent.split(" · ")[1].split(" ")[0])};
            }""")
            assert run["size"] == [1920, 1080] and run["draws"] > 0
            print(mode or "optimized", json.dumps(run), flush=True)
            runs.append(run)
            if not mode:

                def move(key, ms):
                    page.locator("#home").click()
                    page.keyboard.down(key)
                    page.wait_for_timeout(ms)
                    page.keyboard.up(key)
                    return list(
                        map(float, page.locator("#meter").text_content().split(" · ")[-1][:-2].split(" / "))
                    )

                x, y = move("w", 2200)
                assert -0.18 < y <= 0.04, (x, y)
                x, y = move("s", 700)
                assert -2.94 <= y < -2.82, (x, y)
                page.mouse.move(540, 420)
                page.mouse.down()
                page.mouse.move(740, 440)
                page.mouse.up()
                page.locator("#home").click()
                page.locator("#tour").click()
                page.wait_for_timeout(300)
                page.locator("#tour").click()
                assert page.locator("#tour").text_content() == "继续漫游"
            assert not errors, errors
            page.close()
        assert runs[1]["draws"] < runs[0]["draws"] / 2
        browser.close()
