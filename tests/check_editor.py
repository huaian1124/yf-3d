"""验证离线布局编辑、层级跟随、下载后重建和普通模型兼容。"""

import argparse
import json
from pathlib import Path
import sys
import subprocess
import tempfile
from playwright.sync_api import sync_playwright

repo = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=repo / "skills/yf-3d")
scripts = parser.parse_args().skill.resolve() / "scripts"
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    wd = Path(tmp)

    def build(src, out, *options):
        subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                scripts / "render.py",
                src,
                out,
                "--web",
                "--size",
                "320",
                "240",
                "--spp",
                "4",
                *options,
            ],
            check=True,
        )
        return json.loads((out / "report.json").read_bytes())

    chrome = pw.chromium
    browser = chrome.launch(
        headless=True, **({} if Path(chrome.executable_path).exists() else {"channel": "chrome"})
    )
    page = browser.new_page(offline=True, viewport=dict(width=1300, height=850))
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def visit(folder):
        page.goto((folder / "viewer.html").as_uri())
        page.locator("output[hidden]").wait_for(state="attached", timeout=15000)

    out = wd / "first"
    build(repo / "examples/scents.json", out, "--project")
    visit(out)
    obj = page.locator("#object")
    assert page.locator("#layout").is_visible()
    assert page.locator("#object option").count() == 6
    obj.select_option("left")
    pos = page.locator("#ox")
    pos.fill("100001")
    assert not page.locator("#download").is_enabled()
    pos.fill("-215")
    yaw = page.locator("#yaw")
    yaw.fill("-32")
    page.locator("#restoreItem").click()
    assert pos.input_value() == "-188" and yaw.input_value() == "-15"
    before = page.locator("canvas").screenshot()
    pos.fill("-215")
    yaw.fill("-32")
    assert page.locator("canvas").screenshot() != before
    page.locator("#part").select_option(label="amber__bottle")
    assert obj.input_value() == "amber"
    assert page.locator("#anchor").text_content() == "left.top"
    with page.expect_download(timeout=5000) as download:
        page.locator("#download").click()
    src = wd / "edited.json"
    download.value.save_as(src)
    page.locator("#reset").click()
    obj.select_option("left")
    assert pos.input_value() == "-188"
    page.set_viewport_size(dict(width=390, height=844))
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    revised = build(src, wd / "second", "--project")
    result = revised["project"]["amber"]
    assert result["origin_mm"] == [-215, -26, 33] and result["yaw"] == -32
    assert revised["project"]["right"]["yaw"] == 15
    build(repo / "examples/rhythm.json", wd / "legacy")
    visit(wd / "legacy")
    assert not page.locator("#layout").is_visible() and not errors, errors
    browser.close()
print("离线布局编辑、移动端宽度、下载、复位、父子跟随与旧版页面通过")
