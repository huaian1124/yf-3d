"""从简报到成片，验证规划、改色、错误拒绝与多轮纠错。"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=root / "skills/yf-3d")
parser.add_argument("--rtx", action="store_true")
args = parser.parse_args()
scripts = args.skill.resolve() / "scripts"
sys.path.insert(0, str(scripts))
from planner import brief, compile_plan
from studio import read_glb


def reject(call, *values):
    try:
        call(*values)
    except SystemExit:
        return
    raise AssertionError("应拒绝无效计划")


for product in ["橙色双单元音箱", "台灯", "香水瓶"]:
    recipe = brief(product)
    source, boxes, fixes = compile_plan(recipe, 4 / 3)
    assert len(boxes) == len(recipe["parts"]) and not fixes
assert len(brief("单单元音箱")["parts"]) < len(brief("双单元音箱")["parts"])
for bad in ("未知模型", "墨绿白色台灯", "音箱 宽0mm", "双单元香水瓶", "音箱 加蓝牙"):
    reject(brief, bad)
plan = brief("宽20厘米的桌面音箱")
assert plan["parts"]["body"]["size"][0] == 200
for extra in (
    {"parent": "panel"},
    {"parent": "missing"},
    {"size": [0, 2, 3]},
    {"material": "xyz()"},
    {"bevel": -2},
    {"offset": [True, 0]},
    {"shape": "invalid"},
):
    invalid = json.loads(json.dumps(plan))
    invalid["parts"]["body"].update(extra)
    reject(compile_plan, invalid, 1)
_, bounds, _ = compile_plan(plan, 4 / 3)
plan["parts"]["body"]["size"][2] += 20
plan["parts"]["body"]["bevel"] = 80
_, revised, repairs = compile_plan(plan, 4 / 3)
assert repairs[0]["after"] == 35.1
assert abs(revised["knob0"][0][2] - bounds["knob0"][0][2] - 0.02) < 1e-8

with tempfile.TemporaryDirectory() as tmp:
    wd = Path(tmp)

    def run(src, name, *opts, fail=False):
        dest = wd / name
        result = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                scripts / "render.py",
                src,
                dest,
                "--size",
                "320",
                "240",
                "--spp",
                "8",
                *opts,
            ],
            encoding="utf8",
            capture_output=True,
            check=False,
        )
        if fail:
            assert result.returncode and not dest.exists(), result.stdout
            return result.stderr
        assert not result.returncode, result.stderr
        return json.loads((dest / "report.json").read_bytes())

    base = wd / "first"
    src = root / "examples/speaker.txt"
    r = run(src, "first")
    assert len(r["parts"]) == 22 and not r.get("warnings")
    second = run(
        base / "plan.json", "larger", "--edit", "body.size=[200,78,128]", "--edit", "body.bevel=80"
    )
    assert second["repairs"] and second["parts"]["body"]["bbox_max"][2] == 0.128
    if args.rtx:

        def edit(name, field, fail=False):
            return run(base / "plan.json", name, "--edit", field, "--rtx", "--reuse", base, fail=fail)

        changed = edit("blue", "body.material=#146057")
        assert changed["reused"] and changed["edits"][0]["after"] == "#146057"
        a, b = read_glb(base / "model.glb")
        c, d = read_glb(wd / "blue/model.glb")
        assert b == d and a["materials"] != c["materials"]
        assert a["materials"][1:] == c["materials"][1:]
        assert not changed["images"][0]["subject"]["issues"]
        edit("invalid", "body.size=[210,80,110]", True)
        scene = wd / "test.pipe"
        scene.write_text(
            'p=box(0.22,0.12,0.16,z0=0) | mat("ceramic")\ncamera((0,-0.16,0.15),(0,0,0.08),fov=34)\n'
        )
        proof = run(scene, "clip", "--rtx", "--proof")["proof"]
        assert "edge" in proof[0]["issues"] and not proof[-1]["issues"]
        rejected = run(scene, "stop", "--rtx", "--proof", "--exposure", "0.000001", fail=True)
        assert "三次小样" in rejected and "proof-01-3.png" in rejected
print(
    "通过建模规划、输入拒绝、父子重新定位与倒角检查",
    "以及 RTX 改色、裁切纠正和失败停止" if args.rtx else "",
)
