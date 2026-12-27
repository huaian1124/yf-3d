"""离线对照同一路线上的整组与分区提交。测量渲染器多遍提交量及解码后画面差异。"""

import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright
import json
import numpy as np
from PIL import Image
import base64, io

parser = argparse.ArgumentParser()
parser.add_argument("page", type=Path)
args = parser.parse_args()
data = {}
frames = {}
with sync_playwright() as api:
    c = api.chromium
    browser = c.launch(headless=True, **({} if Path(c.executable_path).exists() else {"channel": "chrome"}))
    for name in ("whole", "cells"):
        page = browser.new_page(offline=True, viewport=dict(width=1280, height=720))
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text[:150]) if m.type == "error" else None)
        page.goto(args.page.resolve().as_uri() + "#" + name)
        page.locator("output[hidden]").wait_for(state="attached", timeout=60000)
        result = []
        images = []
        for t in (0, 0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875, 1):
            info = page.evaluate(
                """t=>{
            const canvas=document.querySelector('canvas');
            const jpg=window.yfFrame('walk',t,1280,720);
            return {jpg,draws:+canvas.dataset.draws,triangles:+canvas.dataset.triangles};
            }""",
                t,
            )
            images.append(
                np.asarray(Image.open(io.BytesIO(base64.b64decode(info.pop("jpg")))), dtype=np.int16)
            )
            result.append(info)
        assert min(r["draws"] for r in result) > 0
        assert not errors, errors
        page.close()
        data[name] = result
        frames[name] = images
    browser.close()
data["error"] = [round(float(np.abs(a - b).mean()), 4) for a, b in zip(frames["whole"], frames["cells"])]
for key in ("triangles", "draws"):
    before, after = [sum(r[key] for r in data[mode]) for mode in ("whole", "cells")]
    data[key + "_change_percent"] = round(100 * (after / before - 1), 2)
print(json.dumps(data))
assert data["triangles_change_percent"] < 0
assert max(data["error"]) < 2, "分区前后画面差异过大，请检查剔除边界"
