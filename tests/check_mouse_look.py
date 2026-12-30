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
    def locked():
        return p.evaluate("document.pointerLockElement === document.querySelector('canvas')")

    p.mouse.move(425,380)
    start = view()
    p.mouse.move(530,320)
    assert view() == start and not locked()
    p.keyboard.press("w")
    before = view()
    assert locked()
    p.mouse.move(635,260)
    after = view()
    assert math.isclose(math.atan2(after[8],after[0])-math.atan2(before[8],before[0]), .21, abs_tol=.005)
    assert after[6] < before[6] - .1

    # 超出 1280 像素窗口后继续向右转两圈，再反向越过左边界。
    for x in (*range(1035,7036,400), *range(6635,-566,-400)):
        p.mouse.move(x,260)
        v = view()
        turn = (x-635)*.002 + math.atan2(after[8],after[0])
        assert locked() and math.isclose(v[0], math.cos(turn), abs_tol=.002), x
        assert math.isclose(v[8], math.sin(turn), abs_tol=.002), x
        assert math.isclose(v[6],after[6],abs_tol=.001)
    # 从上下两边继续转头，再模拟一次异常的纵向跳变。
    for y in (-20,-70,180,440,690,760,800):
        p.mouse.move(x,y)
        v = view()
        assert math.isclose(math.asin(-v[6]),math.asin(-after[6])+(260-y)*.002,abs_tol=.002)
    p.mouse.move(x,-600)
    assert view() == v
    p.keyboard.press("Escape")
    p.mouse.move(650,420)
    assert view() == v and not locked()
    p.mouse.click(650,420)
    assert view() == v and locked()
    p.mouse.move(730,390)
    assert view() != v
    p.keyboard.press("Escape")
    # 立即重新申请，模拟上一轮的解锁通知晚于新请求到达。
    p.evaluate("""()=>{document.querySelector('canvas').requestPointerLock=()=>{
        document.dispatchEvent(new Event('pointerlockchange'));
        return Promise.reject(new Error('denied'));
    }}""")
    # 模拟拒绝锁定，确认提示准确且旧的边界保护仍然生效。
    p.mouse.click(600,360)
    p.mouse.move(580,340)
    after = view()
    assert "未锁定" in p.locator("#look").inner_text() and not locked()
    for outside, inside in [((500,-580),(450,590)), ((450,1600),(480,275)),
                            ((-180,280),(1060,330)), ((1560,330),(280,350))]:
        p.mouse.move(*outside)
        p.mouse.move(*inside)
        assert view() == after, (outside, inside)
    p.mouse.move(290,350)
    assert view() != after
    p.keyboard.press("Escape")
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
    print("按键锁定、越界连续转身、异常俯仰、Esc 固定、单击恢复、拒绝时降级、灯控与导览暂停通过")
