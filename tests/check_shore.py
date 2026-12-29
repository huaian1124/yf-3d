"""复核室外路径、资源校验、离线交互与 GPU 同步读回耗时。"""

import argparse
import json
import sys
import tempfile
from pathlib import Path

repo = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=repo / "skills/yf-3d")
parser.add_argument("--page", type=Path)
parser.add_argument("--kit", type=Path)
parser.add_argument("--night", action="store_true")
parser.add_argument("--whole", action="store_true", help="对照不分区的植被批次")
args = parser.parse_args()
sys.path.insert(0, str(args.skill.resolve() / "scripts"))
from room import build_room
from room_kit import prepare
from shore import bank_profile, bank_plants, bank_rings, waterline
from studio import read_glb

# 独立检查生成点，旧场景的地表和植物碰撞边界不因加密改变。
# 远岸使用放样后真正的直线段，而不是在稀疏截线之间重新计算曲线。
rings = bank_rings()
assert len(rings) == 255 and rings == sorted(set(rings)) and rings[0] == -rings[-1] == -73
bands = list(waterline())
assert bands == list(waterline()) and [len(v) for _, _, v in bands] == [18,68,18,60]
for kind, side, items in bands:
    for (px, py, pz), yaw, size in items:
        y = -py/100
        assert 14 < y*side < 50 and size > 0 and -180 <= yaw <= 180
        a, b = next((a,b) for a,b in zip(rings,rings[1:]) if a <= y <= b)
        t = (y-a)/(b-a)
        left, right = (bank_profile(-3.3,6.4,v) for v in (a,b))
        rock = kind.startswith("rock")
        assert any(abs((left[i][0]*(1-t)+right[i][0]*t)*100-px) < 0.001 and
                   abs((left[i][1]*(1-t)+right[i][1]*t)*100-pz-(15 if rock else 2)*size) < 0.001
                   for i in ([1] if rock else [2,3,4,5]))
groups = list(bank_plants())
assert groups == list(bank_plants()) and len(groups) == 8
assert sum(len(items) for _, _, items in groups) == 2092
for kind, side, items in groups:
    for (px, py, pz), yaw, size in items:
        y = -py / 100
        assert y * side >= (3.75 if side > 0 else 6.75) and 0 <= abs(y) <= 21
        profile = bank_profile(-3.3, 6.4, y)
        x = px / 100
        (l, a), (r, b) = next((lo, hi) for lo, hi in zip(profile, profile[1:]) if lo[0] <= x <= hi[0])
        surface = a + (b - a) * (x - l) / (r - l)
        assert abs(surface * 100 - pz - 1.7 * size) < 1.0e-5 and -180 <= yaw <= 180
with tempfile.TemporaryDirectory() as tmp:
    config = Path(tmp) / "input.json"
    for size in ([6000, 5600, 3000], [9000, 9000, 4200]):
        config.write_text(json.dumps({"size_mm": size}))
        script, room = build_room(config, True, True)
        assert script.count(b"pages_") == 3 and script.count(b"binding_") == 9
        assert all(script.count(tag) == 1 for tag in (b"shade_", b"worktop_", b"planter_"))
        assert script.count(b"leaf_") == 70 and script.count(b"citrus_") == 3
        assert b"throw_" in script and script.count(b"celadon_") == 3
        assert b"foil_" not in script and script.count(b"spine_") == 102
        assert script.count(b"porch_") == 2 and script.count(b"rafter_") == 15
        assert script.count(b"bank_") == 1
        w, d, h = room["size"]
        for i in range(-124, 125):
            y = 0.25 * i
            profile = bank_profile(-w / 2, d, y)
            assert all(a[0] < b[0] for a, b in zip(profile, profile[1:]))
            assert profile[0][1] < profile[1][1] == -0.82 < profile[2][1]
            if -d / 2 - 2.95 <= y <= d / 2:
                assert profile[6][0] > w / 2 and max(z for _, z in profile[:7]) < -0.11
        assert room["shore"]["opening"] > 1 and b"slider_" in script
    config.write_text(json.dumps({"size_mm": [6600, 6400, 3300], "positions_mm": {"lamp": [-2400, 0]}}))
    try:
        build_room(config, True, True)
    except SystemExit as e:
        assert "通道" in str(e)
    else:
        raise AssertionError("应拒绝阻断露台的家具")

if args.kit:
    prepare(args.kit, terrace=True)
    if (args.kit / "shudu_lake_8k.hdr").is_file():
        assert prepare(args.kit, terrace=True, detail=True).name == "shudu_lake_8k.hdr"

if args.page:
    from playwright.sync_api import sync_playwright

    path = args.page.resolve()
    model, _ = read_glb(path.with_name("model.glb"))
    instances = [n for n in model["nodes"] if n["name"].startswith("shore_")]
    assert len(instances) > 200 and len({n["mesh"] for n in instances}) < 32
    print("湖岸网格实例", len(instances), flush=True)
    with sync_playwright() as p:
        chrome = p.chromium
        b = chrome.launch(
            headless=True, **({} if Path(chrome.executable_path).exists() else {"channel": "chrome"})
        )
        pg = b.new_page(viewport={"width": 1920, "height": 1080}, offline=True)
        errors = []
        pg.on("pageerror", lambda err: errors.append(str(err)))
        pg.on(
            "console",
            lambda m: errors.append(m.text[:160]) if m.type == "error" or "GL_INVALID" in m.text else None,
        )
        pg.goto(path.as_uri() + ("#whole" if args.whole else ""))
        pg.locator("output[hidden]").wait_for(state="attached", timeout=60000)
        if args.night:
            pg.locator("#hour").evaluate("el=>{el.value=20;el.dispatchEvent(new Event('input'))}")
            pg.wait_for_timeout(600)
        pg.locator("#meter").click()
        if pg.locator("#props").count() and pg.locator("#props").is_visible():
            views = pg.evaluate("JSON.parse(document.getElementById('rig').textContent).prop_views")
            assert pg.locator("#props option").count() == 1 + len(views)
            for index, view in enumerate(views):
                pg.select_option("#props", str(index))
                point = " / ".join(f"{v:.2f}" for v in view["eye"])
                pg.wait_for_function("p=>document.getElementById('meter').textContent.includes(p)",arg=point,timeout=5000)
            pg.click("#home")
        pg.locator("#tour").click()
        # 每个采样点读回一个像素，避免只统计 CPU 提交速度。
        result = pg.evaluate("""async()=>{
          const gl=document.querySelector('canvas').getContext('webgl2'),c=new Uint8Array(4),samples=[];
          const meter=document.querySelector('#meter');
          await new Promise((resolve,reject)=>requestAnimationFrame(function next(){
            gl.readPixels(900,575,1,1,gl.RGBA,gl.UNSIGNED_BYTE,c);
            samples.push([performance.now(),parseFloat(meter.textContent.split(' · ').at(-1))]);
            if(document.querySelector('#tour').textContent==='重新漫游')resolve();
            else if(samples.at(-1)[0]-samples[0][0]>35000)reject(Error('路线超时'));
            else requestAnimationFrame(next);
          }));
          const stats=part=>{
            const dt=part.slice(1).map((v,i)=>v[0]-part[i][0]).sort((a,b)=>a-b);
            return {frames:dt.length,fps:dt.length*1000/(part.at(-1)[0]-part[0][0]),p95:dt[Math.floor(dt.length*.95)],over17:dt.filter(x=>x>17).length};
          };
          return {error:gl.getError(),size:[gl.drawingBufferWidth,gl.drawingBufferHeight],all:stats(samples),outside:stats(samples.filter(x=>x[1]<-4)),end:samples.at(-1)[1]};
        }""")
        print(json.dumps(result), flush=True)
        assert result["error"] == 0 and result["size"] == [1920, 1080] and abs(result["end"] + 11.8) < 0.01
        pg.keyboard.down("w")
        pg.wait_for_timeout(1050)
        pg.keyboard.up("w")
        x = float(pg.locator("#meter").text_content().split(" · ")[-1].split(" / ")[0])
        assert -13.45 <= x < -13.30, x
        pg.locator("#weather").click()
        assert pg.locator("#weather").text_content() == "风雾关"
        pg.locator("#home").click()
        pg.wait_for_timeout(1100)
        assert pg.locator("#sash").text_content() == "开露台门"
        # 同一条水岸从左到右横移，校验导出镜头与着色器可以实际运行。
        sides = pg.evaluate("""()=>{
            const snaps=[0,.5,1].map(t=>window.yfFrame("bank",t,640,360));
            return [new Set(snaps).size,document.querySelector("canvas").getContext("webgl2").getError()];
        }""")
        assert sides == [3,0],sides
        assert not errors, errors
        b.close()
        print("栈桥末端、风雾与复位检查通过")
