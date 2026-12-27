"""检查扫掠路径、实物接头和可选的湖屋回归。"""

import argparse
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=root / "skills/yf-3d")
parser.add_argument("--lake", type=Path)
args = parser.parse_args()
scripts = args.skill.resolve() / "scripts"
sys.path.insert(0, str(scripts))
from planner import sweep, plan_input, expand_layout, compile_plan
from assembly import inspect, solids
from studio import read_glb, write_glb

arc = dict(size=[8], bend=20, path=[[0, 0, 0], [100, 0, 0], [100, 100, 0]])
assert abs(sweep(arc)[2] - (160 + 10 * math.pi)) < 0.02
for bad in (
    dict(bend=100),
    dict(size=[40]),
    dict(path=[[0, 0, 0]] * 3),
    dict(offset=[1]),
    dict(path=[[0, 0, 0], [10, 0, 0], [20, 0, 0]]),
    dict(path=[[0, 0, 0], [90, 0, 0], [90, 30, 0], [0, 30, 0]]),
):
    try:
        sweep({**arc, **bad})
    except SystemExit:
        continue
    raise AssertionError(bad)

with tempfile.TemporaryDirectory() as tmp:
    wd = Path(tmp)
    for name in ("amp", "rail"):
        src = root / "examples" / (name + ".json")
        out = wd / name
        cmd = [
            sys.executable,
            "-X",
            "utf8",
            scripts / "render.py",
            src,
            out,
            "--assembly",
            "strict",
            "--size",
            "320",
            "240",
            "--spp",
            "4",
        ]
        if name == "amp":
            bad = subprocess.run(
                [*cmd, "--edit", "grip.path=[[-83,0,213],[-83,0,255],[83,0,255],[83,0,213]]"],
                capture_output=True,
                encoding="utf8",
            )
            assert bad.returncode and '"gap"' in bad.stderr and not out.exists(), bad.stderr
        subprocess.run(cmd, check=True)
        report = json.loads((out / "report.json").read_bytes())
        assert (
            not report["assembly"]["issues"] and sum(map(len, report["assembly"]["contacts"].values())) == 4
        )
        plan = expand_layout(plan_input(src, [])[0])
        assert compile_plan(plan, 4 / 3)[0] == (out / "source.pipe").read_bytes()
        assert report["sweeps"].keys() == report["assembly"]["contacts"].keys()
    if args.lake:
        scene, data = read_glb(args.lake / "model.glb")
        scene["nodes"] = [n for n in scene["nodes"] if n.get("name", "").startswith("rail_")]
        scene["scenes"] = [dict(nodes=list(range(len(scene["nodes"]))))]
        write_glb(wd / "rails.glb", scene, data)
        bars = solids(wd / "rails.glb")
        for i in (238, 352):
            contacts = {f"rail_{i}": [f"rail_{i + j}" for j in range(1, 5)]}
            selected = {k: bars[k] for k in [*contacts, *contacts[f"rail_{i}"]]}
            result = inspect(selected, {}, 0.05, contacts)
            print(i, result)
            assert result["pairs_checked"] == 4 and not result["issues"]
print("通过圆弧长度、接头、干涉和重建测试")
