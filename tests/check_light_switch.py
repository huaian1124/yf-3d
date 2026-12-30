"""离线打开湖屋，复测三处开关和昼夜变化有没有触发着色器重新链接。"""
import sys
from pathlib import Path
from time import perf_counter

from playwright.sync_api import sync_playwright


with sync_playwright() as api:
    engine = api.chromium
    browser = engine.launch(**({} if Path(engine.executable_path).exists() else {"channel": "chrome"}))
    page = browser.new_page(offline=True, viewport=dict(width=1152, height=680))
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.add_init_script("""
        window.links = 0;
        const gl = WebGL2RenderingContext.prototype, link = gl.linkProgram;
        gl.linkProgram = function(...args) { window.links++; return link.apply(this, args); };
    """)
    start = perf_counter()
    page.goto(Path(sys.argv[1]).resolve().as_uri(), wait_until="commit")
    page.locator("output[hidden]").wait_for(state="attached", timeout=120000)
    print("首载秒数", round(perf_counter() - start, 3))
    assert page.evaluate("window.links") > 0, "未检测到 WebGL2 渲染"

    def measure(label, hour=None):
        page.select_option("#props", label=label)
        page.wait_for_timeout(850)
        if hour is None:
            assert page.locator("#use").is_visible(), label
        links, peak = page.evaluate("""async hour => {
            const frame = () => new Promise(requestAnimationFrame);
            let last = await frame(), before = window.links, peak = 0;
            if (hour === null) document.querySelector("#use").click();
            else {
                const bar = document.querySelector("#hour");
                bar.value = hour;
                bar.dispatchEvent(new Event("input"));
            }
            for (let i=0; i<(hour === null ? 32 : 75); i++) {
                const now = await frame();
                peak = Math.max(peak, now-last);
                last = now;
            }
            return [window.links-before, peak];
        }""", hour)
        print(label, hour or "", "最大帧间隔", round(peak, 2), "毫秒")
        assert links == 0, (label, hour, links)

    lamps = ["阅读灯 · 灯杆开关", "露台 · 门柱开关", "平台 · 桥桩开关"]
    for i, name in enumerate(lamps + lamps[::-1]):
        measure(name)
        assert ("关闭" in page.locator("#use").inner_text()) == (i < 3), name
    for view in ["栈桥 · 远岬", "茶几 · 眼镜"]:
        for value in (15, 20, 15):
            measure(view, value)
    assert not errors, errors
    browser.close()
