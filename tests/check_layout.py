"""核对排布展开、编辑、接触拒绝、实际贴图与旧计划兼容性。"""
import argparse
import itertools
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=root / "skills/yf-3d")
skill = parser.parse_args().skill.resolve()
scripts = skill / "scripts"
sys.path.insert(0, str(scripts))
from planner import compile_plan, expand_layout, placements, plan_input
from pbr import apply_maps
from review import uv_precision
from studio import read_glb


def reject(fn, arg):
    try:
        fn(arg)
    except SystemExit:
        return
    raise AssertionError(arg)


pattern = dict(scatter=12, area=[80, 60], spacing=8, seed=27)
pts = placements(pattern)
assert pts == placements(pattern)
assert min(math.dist(a, b) for a, b in itertools.combinations(pts, 2)) >= 8
assert all(abs(x) <= 40 and abs(y) <= 30 for x, y in pts)
assert placements(dict(grid=[2, 1], pitch=[4, 0])) == [(-2, 0), (2, 0)]
assert math.dist(placements(dict(circle=4, radius=8, start=90))[1], (-8, 0)) < 1e-7
for bad in (dict(pattern, spacing=200), dict(pattern, seed=True), dict(points=[[1, 1]] * 2),
            dict(grid=[256, 2], pitch=[1, 1]), dict(circle=0, radius=5), dict(pattern, extra=1)):
    reject(placements, bad)
pair = dict(repeat=dict(points=[[-15, 0], [15, 0]]))
for bad in (dict(a=pair, a_001={}), dict(a=pair, b=dict(parent="b")),
            dict(a=pair, b=dict(parent="a", repeat=dict(circle=128, radius=5)))):
    reject(expand_layout, dict(parts=bad))

for name, total in (("rhythm", 127), ("pavilion", 113), ("headland", 74)):
    layout, _ = plan_input(root / "examples" / (name + ".json"), [])
    flat = expand_layout(layout)
    assert len(flat["parts"]) == total and expand_layout(flat) is flat
    assert compile_plan(flat, 4 / 3)[0] == compile_plan(expand_layout(layout), 4 / 3)[0]

with tempfile.TemporaryDirectory() as tmp:
    wd = Path(tmp)
    src = wd / "test.json"
    src.write_text(json.dumps(dict(parts=dict(
        pin=dict(shape="cylinder", size=[2, 2], material="gold", face="front", parent="keycap",
                 repeat=dict(grid=[2, 1], pitch=[5, 0])),
        keycap=dict(shape="box", size=[12, 3, 8], material="abs", parent="body", face="front", **pair),
        body=dict(shape="box", size=[80, 14, 32], material="matte"),
    ))))
    cmd = [sys.executable, "-X", "utf8", scripts / "render.py", src, wd / "out",
           "--size", "320", "240", "--spp", "4", "--assembly", "strict", "--edit"]
    for pitch in (5, 22):
        r = subprocess.run([*cmd, f'keycap.repeat={{"grid":[3,1],"pitch":[{pitch},0]}}'],
                           capture_output=True, encoding="utf8")
        if pitch == 5:
            assert r.returncode and "装配检查失败" in r.stderr and not (wd / "out").exists(), r.stderr
        else:
            assert r.returncode == 0, r.stderr
    out = wd / "out"
    layout, _ = plan_input(out / "layout.json", [])
    flat, _ = plan_input(out / "plan.json", [])
    assert flat == expand_layout(layout) and len(flat["parts"]) == 10
    assert flat["parts"]["pin_003_002"]["parent"] == "keycap_003"
    _, bounds, _ = compile_plan(flat, 4 / 3)
    assert math.isclose(bounds["pin_003_002"][0][0], 0.0245)
    single, _ = plan_input(out / "plan.json", ["keycap_003.material=gold"])
    assert single["parts"]["keycap_001"]["material"] == "abs"
    shutil.copyfile(skill / "assets/met-36539.jpg", wd / "map.jpg")
    config = wd / "maps.json"
    config.write_text(json.dumps({"keycap_003": dict(base="map.jpg", tile_mm=8)}))
    glb = out / "model.glb"
    apply_maps(glb, config)
    scene, data = read_glb(glb)
    uv = uv_precision(scene, data)
    assert uv["checked"] == 1 and not uv["risk"], uv
    idx = next(p["attributes"]["TEXCOORD_0"] for m in scene["meshes"] for p in m["primitives"]
               if "TEXCOORD_0" in p["attributes"])
    view = scene["bufferViews"][scene["accessors"][idx]["bufferView"]]
    import struct
    modified = bytearray(data)
    struct.pack_into("<f", modified, view.get("byteOffset", 0), 316.7)
    assert uv_precision(scene, modified)["risk"] == ["keycap_003"]
    view["byteLength"] -= 1
    reject(lambda buf: uv_precision(scene, buf), data)
print("通过跨题材排布、嵌套侧装、局部修改、实体干涉拦截和贴图精度复核")
