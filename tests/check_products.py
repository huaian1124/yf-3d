"""验收十二类产品、孔和齿轮约束，并可选测试本地图片重建。"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=root / "skills/yf-3d")
parser.add_argument("--image", action="store_true")
args = parser.parse_args()
scripts = args.skill.resolve() / "scripts"
sys.path.insert(0, str(scripts))
from planner import brief, compile_plan, check_parts
from products import PRODUCTS
from render import bob
from assembly import inspect, solids
from studio import read_glb
from surfaces import fetch

assert brief("深蓝色 94 mm 开发板")["parts"]["board"]["material"] == "#164773"
assert brief("PCB") == brief("电路板") == brief("Pcb")
assert len(PRODUCTS) == 9
assert brief("PCB 宽212mm")["parts"]["board"]["holes"][0] == [-96, -54, 6.4]
for part, patch in [
    ("board", {"holes": [[0, 0, 5], [2, 0, 5]]}),
    ("board", {"holes": [[53, 0, 4]]}),
    ("wheel0", {"teeth": 1}),
    ("wheel1", {"holes": [[0, 0, 4]]}),
]:
    plan = brief("PCB" if part == "board" else "齿轮箱")
    plan["parts"][part].update(patch)
    try:
        compile_plan(plan, 4 / 3)
    except SystemExit:
        continue
    raise AssertionError(patch)

with tempfile.TemporaryDirectory() as tmp:
    wd = Path(tmp)
    bad = wd / "metal_plate_diff_2k.jpg"
    bad.write_bytes(b"tampered")
    try:
        fetch(wd, "metal_plate", "foot", 400)
    except SystemExit:
        assert bad.read_bytes() == b"tampered"
    else:
        raise AssertionError("未拦截损坏贴图")
    for i, product in enumerate(["音箱", "台灯", "香水瓶", *PRODUCTS]):
        plan = brief(product)
        src, bounds, _ = compile_plan(plan, 4 / 3)
        glb = wd / f"{i}.glb"
        report = bob(src, wd, "--scene", "--out", glb)
        check_parts(bounds, report, plan)
        assert all(p["watertight"] and p["volume"] > 0 for p in report["parts"].values())
        assert not report.get("warnings"), report.get("warnings")
        parents = {k: p.get("parent") for k, p in plan["parts"].items()}
        result = inspect(solids(glb), parents, 0.05)
        assert not result["issues"], (product, result)
        if product == "PCB":
            assert 0 < report["parts"]["track0_0"]["volume"] < 1e-9
        print(product, len(report["parts"]), flush=True)
    if args.image:
        dest = wd / "photo"
        subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                scripts / "render.py",
                root / "docs/camera.png",
                dest,
                "--width-mm",
                "142",
                "--size",
                "320",
                "240",
                "--spp",
                "4",
            ],
            check=True,
        )
        meta = json.loads((dest / "report.json").read_bytes())
        assert meta["proxy"]["foreground"] == "u2netp"
        assert abs(meta["proxy"]["size_m"][0] - 0.142) < 1e-5
        assert (dest / "mesh.obj").stat().st_size > 0
        assert "COLOR_0" in read_glb(dest / "colored.glb")[0]["meshes"][0]["primitives"][0]["attributes"]
