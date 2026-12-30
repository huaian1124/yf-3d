"""从实际提交给 WebGL 的视图矩阵核验鼠标方向、暂停和恢复。"""
import math
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright
with sync_playwright() as api:
    e = api.chromium
    b = e.launch(**({} if Path(e.executable_path).exists() else {"channel":"chrome"}))
    p = b.new_page(offline=True, viewport={"width":1280,"height":720})
    errors = []
    p.on("pageerror",lambda error: errors.append(str(error)))
    p.add_init_script("""const proto = WebGL2RenderingContext.prototype;
        const get = proto.getUniformLocation, upload = proto.uniformMatrix4fv;
        const views = new WeakSet();
        proto.getUniformLocation = function(program, name) {
            const u = get.call(this,program,name);
            if(u && name==="viewMatrix") views.add(u);
            return u;
        };
        proto.uniformMatrix4fv = function(loc, ...args) {
            if(views.has(loc)) window.view = Array.from(args[1]);
            return upload.call(this,loc,...args);
        };
    """)
    p.goto(Path(sys.argv[1]).resolve().as_uri(),wait_until="commit")
    p.locator("output[hidden]").wait_for(state="attached",timeout=100000)
    def view():
        p.wait_for_timeout(220)
        return p.evaluate("window.view")

    p.select_option("#props", label="栈桥 · 远岬")
    p.mouse.move(425,380)
    before = view()
    p.mouse.move(530,320)
    after = view()
    # 已知机位向右、向上转，检查水平旋转量和俯仰方向。
    assert math.isclose(math.atan2(after[8],after[0])-math.atan2(before[8],before[0]), .21, abs_tol=.005)
    assert after[6] < before[6] - .1
    # 从四边移出后在另一处进入，画面外的路程不参与转头。
    for outside, inside in [((500,-580),(450,590)), ((450,1600),(480,275)),
                            ((-180,280),(1060,330)), ((1560,330),(280,350))]:
        p.mouse.move(*outside)
        p.mouse.move(*inside)
        assert view() == after, (outside, inside)
    p.mouse.move(290,340)
    resumed = view()
    assert math.isclose(math.asin(-resumed[6])-math.asin(-after[6]), .02, abs_tol=.001)
    after = resumed
    p.keyboard.press("Escape")
    p.mouse.move(650,420)
    assert view() == after
    p.mouse.click(650,420)
    assert view() == after
    assert p.evaluate("document.pointerLockElement === document.querySelector('canvas')")
    p.mouse.move(730,390)
    locked = view()
    assert locked != after
    p.keyboard.press("Escape")
    p.mouse.move(580,340)
    assert view() == locked and p.evaluate("!document.pointerLockElement")
    p.select_option("#props",label="阅读灯 · 灯杆开关")
    p.locator("#use").wait_for(state="visible", timeout=2500)
    p.keyboard.press("e")
    assert "关闭" in p.locator("#use").inner_text()
    p.keyboard.press("e")
    assert "打开" in p.locator("#use").inner_text()
    p.locator("#tour").click()
    p.wait_for_timeout(350)
    p.keyboard.press("Escape")
    assert view() == view()
    assert not errors, errors
    b.close()
    print("无按键转头、四边进出、方向、Esc 固定、单击恢复、鼠标锁定、灯控与导览暂停通过")
