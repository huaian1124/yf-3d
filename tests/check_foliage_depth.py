"""固定岸松机位，检查树枝和水面之间是否出现额外的蓝灰色轮廓。"""
from io import BytesIO
from pathlib import Path
import sys

from PIL import Image
from playwright.sync_api import sync_playwright

with sync_playwright() as api:
    engine = api.chromium
    b = engine.launch(**({} if Path(engine.executable_path).exists() else {"channel":"chrome"}))
    p = b.new_page(offline=True, viewport=dict(width=1210,height=1344))
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("console", lambda e: errors.append(e.text[:350]) if e.type=="error" else None)
    # 仅在测试期间插入机位并冻结首帧风场，避免比较不同的摆动相位。
    p.add_init_script("""const parse=JSON.parse;
    JSON.parse=function(...args){
      const r=parse.apply(this,args);
      if(r?.lookout&&r?.shore&&r?.prop_views)
        r.prop_views.push({label:"岸松",eye:[-5.54,1.05],target:[-7.38,2.14,.84]});
      return r;
    };
    const raf=requestAnimationFrame.bind(window);
    window.still=true;
    window.requestAnimationFrame=cb=>raf(t=>cb(window.still?0:t));""")
    p.goto(Path(sys.argv[1]).resolve().as_uri(),wait_until="commit")
    p.locator("output[hidden]").wait_for(state="attached",timeout=100000)
    p.select_option("#props",label="岸松")
    p.wait_for_timeout(650)
    def pixels(x,y,width,height):
        data = p.screenshot(clip=dict(x=x,y=y,width=width,height=height))
        return Image.open(BytesIO(data)).convert("L").tobytes()

    # 树干应保持深色，右侧的水面空隙应透出明亮的远雾。
    trunk = pixels(790,395,12,26)
    gap = pixels(823,399,26,25)
    dark = sum(v<145 for v in gap)
    print("水面暗像素",dark,"/",len(gap))
    assert sum(trunk)/len(trunk)<95 and dark<25
    needles = pixels(830,290,180,150)
    p.evaluate("window.still=false")
    p.wait_for_timeout(900)
    moved = pixels(830,290,180,150)
    assert sum(abs(a-b)>35 for a,b in zip(needles,moved))>150
    p.locator("#weather").click()
    p.wait_for_timeout(250)
    p.locator("#weather").click()
    p.mouse.move(490,490)
    p.mouse.down()
    p.mouse.move(526,519,steps=10)
    p.mouse.up()
    p.wait_for_timeout(350)
    assert not errors,errors
    b.close()
    print("松枝遮挡、风场摆动、风雾切换、拖动转向通过")
