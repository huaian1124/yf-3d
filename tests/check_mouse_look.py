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

    if p.locator("#props option",has_text="桥头 · 远山").count():
        p.select_option("#props",label="桥头 · 远山")
        first = view()
        p.select_option("#props",label="桥尾 · 远山")
        last = view()
        assert first[:12] == last[:12]
        assert math.isclose(math.dist(first[12:15],last[12:15]),17.7,abs_tol=.001)
    p.select_option("#props", label="栈桥 · 远岬")
    p.mouse.move(420,350)
    start = view()
    p.mouse.move(600,300)
    assert view() == start
    p.mouse.down()
    p.mouse.move(690,340,steps=5)
    p.mouse.up()
    dragged = view()
    assert math.isclose(math.atan2(dragged[8],dragged[0])-math.atan2(start[8],start[0]), -.36, abs_tol=.005)
    assert math.isclose(math.asin(-dragged[6])-math.asin(-start[6]), .16, abs_tol=.005)
    for x,y in [(500,-580),(480,590),(1500,250),(280,350)]:
        p.mouse.move(x,y)
        assert view() == dragged
    p.mouse.click(480,350)
    p.keyboard.down("w")
    p.wait_for_timeout(120)
    p.keyboard.up("w")
    p.mouse.move(650,400)
    assert view()[:12] == dragged[:12]
    assert p.evaluate("!document.pointerLockElement")
    p.select_option("#props",label="阅读灯 · 灯杆开关")
    p.locator("#use").wait_for(state="visible", timeout=2500)
    p.keyboard.press("e")
    assert "关闭" in p.locator("#use").inner_text()
    p.keyboard.press("e")
    assert "打开" in p.locator("#use").inner_text()
    assert not errors, errors
    b.close()
    print("拖动方向、松开固定、越界、单击、WASD 不锁鼠标和灯控通过")
