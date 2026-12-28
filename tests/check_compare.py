"""复核同源双视频离线加载、逐帧定位与时段统计切换。"""

import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("file", type=Path)
parser.add_argument("--screenshot", type=Path)
args = parser.parse_args()
with sync_playwright() as api:
    p = api.chromium
    browser = p.launch(headless=True, **({} if Path(p.executable_path).exists() else {"channel": "chrome"}))
    page = browser.new_page(viewport=dict(width=1320, height=790), offline=True)
    errors = []
    page.on("pageerror", lambda x: errors.append(str(x)))
    page.goto(args.file.resolve().as_uri())
    page.wait_for_function(
        "()=>[...document.querySelectorAll('video')].every(v=>v.videoWidth===1920&&v.videoHeight===1080&&v.duration===5)",
        timeout=12000,
    )
    buttons = page.locator("nav button")
    for i in range(4):
        buttons.nth(i).click()
        assert buttons.nth(i).get_attribute("aria-pressed") == "true"
        assert page.locator("#phase").text_content() == "靠近中"
        page.locator("#still").click()
        page.keyboard.press("ArrowRight")
        assert page.locator("#phase").text_content() == "停下后"
        assert page.locator("#slider").input_value() == str(i * 150 + 143)
        page.wait_for_function(
            "n=>[...document.querySelectorAll('video')].every(v=>!v.seeking&&Math.floor(v.currentTime*120)===n)",
            arg=i * 150 + 143,
            timeout=12000,
        )
    buttons.nth(0).click()
    page.locator("#play").click()
    page.wait_for_function("()=>Number(document.getElementById('slider').value)>120", timeout=7000)
    page.locator("#play").click()
    page.wait_for_function("()=>[...document.querySelectorAll('video')].every(v=>!v.seeking&&v.paused)")
    assert not errors and not page.locator("#warning").text_content(), errors
    if args.screenshot:
        buttons.nth(3).click()
        page.wait_for_timeout(1000)
        page.screenshot(path=args.screenshot)
    page.set_viewport_size(dict(width=390, height=844))
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    browser.close()
print("四机位、双片定位、播放暂停及窄屏布局通过")
