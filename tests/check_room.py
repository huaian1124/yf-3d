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
parser.add_argument("--kit", type=Path)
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

    if args.kit:
        from room_kit import prepare
        from studio import read_glb

        kit = args.kit.resolve()
        prepare(kit)
        temp = folder / "invalid"
        temp.mkdir()
        first = json.loads((scripts.parent / "assets/room-kit.json").read_bytes())[0][0].split("/")[-1]
        (temp / first).write_bytes(b"corrupt")
        try:
            prepare(temp)
        except SystemExit as exc:
            assert first in str(exc)
        else:
            raise AssertionError("损坏的材质不应通过")
        target = folder / "lodge"
        subprocess.run([*cmd[:5], target, *cmd[6:], "--room-kit", kit], check=True)
        model, _ = read_glb(target / "model.glb")
        assert len(model["textures"]) == 18
        info = json.loads((target / "report.json").read_bytes())
        assert info["room"]["annex"] == 2.65 and info["pbr"]["oak_wood_planks"] > 20
        assert sum("TANGENT" in m["primitives"][0]["attributes"] for m in model["meshes"]) > 100
        print("增强房间共用材质、切线和缓存校验通过")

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
                if page.locator("aside").is_visible():
                    page.locator("#home").click()
                    page.locator("#door").click()
                    page.wait_for_timeout(850)
                    x, y = move("s", 1100)
                    assert y < -4, (x, y)
                    page.locator("#door").click()
                    assert page.locator("#door").text_content() == "开门"
                    page.wait_for_timeout(850)
                    page.keyboard.down("w")
                    page.wait_for_timeout(1050)
                    page.keyboard.up("w")
                    y = float(page.locator("#meter").text_content().split(" / ")[-1][:-2])
                    assert y <= -3.73, y
                    page.locator("#home").click()
                    assert page.locator("#clock").text_content() == "15:00"
                    day = page.locator("canvas").screenshot()
                    for control in ("shade", "sash"):
                        page.locator("#" + control).click()
                        page.wait_for_timeout(950)
                        after = page.locator("canvas").screenshot()
                        assert after != day
                        day = after
                    page.locator("#hour").evaluate("e=>{e.value=21;e.dispatchEvent(new Event('input'))}")
                    page.wait_for_timeout(300)
                    assert page.locator("#clock").text_content() == "21:00"
                    assert day != page.locator("canvas").screenshot()
                    page.locator("#cycle").click()
                    page.wait_for_timeout(600)
                    assert page.locator("#clock").text_content() != "21:00"
                    print("玄关通行、关门阻挡、百叶窗、推拉窗和昼夜切换通过")
                    # 每帧同步读回一个像素，区别于只计数浏览器回调。
                    page.locator("#cycle").click()
                    for cycle in (False, True):
                        page.locator("#home").click()
                        page.locator("#hour").evaluate(
                            "el=>{el.value=15;el.dispatchEvent(new Event('input'))}"
                        )
                        if cycle:
                            page.locator("#cycle").click()
                        page.locator("#tour").click()
                        page.wait_for_timeout(600)
                        print(
                            "cycle",
                            cycle,
                            page.evaluate("""async()=>{
                       const gl=document.querySelector('canvas').getContext('webgl2'),ticks=[],color=new Uint8Array(4);
                       await new Promise(resolve=>requestAnimationFrame(function next(){
                         gl.readPixels(900,575,1,1,gl.RGBA,gl.UNSIGNED_BYTE,color);
                         ticks.push(performance.now());
                         if(ticks.at(-1)-ticks[0]<5000)requestAnimationFrame(next);else resolve();
                       }));
                       const dt=ticks.slice(1).map((v,i)=>v-ticks[i]).sort((a,b)=>a-b);
                       return {ticks:dt.length,hz:1000*dt.length/(ticks.at(-1)-ticks[0]),p95:dt[Math.floor(dt.length*.95)],slow:dt.filter(t=>t>17).length,pixel:Array.from(color),error:gl.getError()};
                     }"""),
                            flush=True,
                        )
            assert not errors, errors
            page.close()
        assert runs[1]["draws"] < runs[0]["draws"] / 2
        browser.close()
