"""复核从 Bob 到 Blender 的局部替换，不要求打开 UE。"""

import argparse
from pathlib import Path
import json
import sys
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
parser.add_argument("result", type=Path)
parser.add_argument("--skill", type=Path, default=Path(__file__).resolve().parents[1]/"skills/yf-3d")
args = parser.parse_args()
sys.path.insert(0, str(args.skill/"scripts"))
from blender_bridge import digest, read_glb, refine, targets, uv_precision


def reject(fn):
    try:
        fn()
    except SystemExit:
        return
    raise AssertionError("未阻止危险输入")


old, src = read_glb(args.source/"model.glb")
new, dst = read_glb(args.result/"model.glb")
report = json.loads((args.result/"report.json").read_bytes())
plan = report["handoff"]
assert plan["source"] == digest(args.source/"model.glb")
assert report["model_sha256"] == digest(args.result/"model.glb")
assert report["blend_sha256"] == digest(args.result/"detail.blend")
assert report["uv_precision"] == uv_precision(new, dst)
assert dst.startswith(src) and len(new["meshes"]) == len(old["meshes"])
for key in ("materials","textures","images","nodes","scenes","extensions","cameras"):
    assert new.get(key) == old.get(key), key
assert set(plan["objects"]) == set(report["changes"])
for a,b in zip(old["meshes"],new["meshes"]):
    if a["name"] not in plan["objects"]:
        assert a == b
        continue
    left,right = a["primitives"][0],b["primitives"][0]
    assert left["material"] == right["material"] and left["indices"] != right["indices"]
    assert left["attributes"].keys() <= right["attributes"].keys()
    assert report["changes"][a["name"]]["max_bounds_shift_mm"] <= 50
reject(lambda: targets(old, ["__missing__"]))
reject(lambda: refine(args.source,args.result,Path("blender.exe")))
sample = dict(scenes=[dict(nodes=[0,1])], nodes=[dict(mesh=0,name="a"),dict(mesh=0,name="b")],
              meshes=[dict(name="a",primitives=[{}])])
reject(lambda: targets(sample,["a"]))
sample["nodes"][1] = dict(children=[0])
sample["scenes"][0]["nodes"] = [1]
reject(lambda: targets(sample, ["a"]))
with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    binary = base/"blender.exe"
    binary.touch()
    (base/"bad").mkdir()
    (base/"bad/model.glb").write_bytes(b"x")
    (base/"bad/report.json").write_text('{"model_sha256":"wrong"}')
    reject(lambda: refine(base/"bad",base/"out",binary))
    assert not (base/"out").exists()
print("通过：原有节点、材质和纹理保留，局部替换", plan["objects"])
