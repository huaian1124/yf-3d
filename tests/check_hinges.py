"""验证局部支点、组装件运动、行程中碰撞和视野范围。"""

import argparse
import json
from pathlib import Path
import sys
import tempfile

import numpy as np
from manifold3d import Manifold

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=root / "skills/yf-3d")
args = parser.parse_args()
sys.path.insert(0, str(args.skill.resolve() / "scripts"))
from video import load_rig
from cinematic import pose, check_path, motion_bounds

parts = {
    "door": dict(bbox_min=[0, 0, 0], bbox_max=[0.1, 0.01, 0.01]),
    "trim": dict(bbox_min=[0.05, 0, 0.01], bbox_max=[0.07, 0.01, 0.015]),
}
with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp) / "swing.json"

    def read(data):
        src.write_text(json.dumps(data))
        return load_rig(src, parts)

    joint = dict(pivot_local_mm=[-50, -5, 0], swing_deg=90)
    rig = read(dict(trim=dict(follow="door"), door=joint))
    assert np.allclose(rig["trim"]["pivot"], [0, 0, 0.005])
    for t in (0, 0.25, 0.5, 0.75, 1):
        m = pose("mechanism", t, parts, rig)[0]
        assert np.allclose(m["trim"], m["door"])
        assert np.allclose(m["door"] @ [0, 0, 0.005, 1], [0, 0, 0.005, 1])
        if t == 0.5:
            assert np.allclose(m["door"] @ [0.1, 0, 0, 1], [0, 0.1, 0, 1])
        if t in (0, 1):
            assert np.allclose(m["door"], np.eye(4))
    assert motion_bounds(parts, rig)[1][1] >= 0.1
    for bad in (
        dict(joint, turns=1),
        dict(joint, pivot=[0, 0, 0]),
        dict(joint, swing_deg=True),
        dict(joint, swing_deg=181),
        dict(follow="trim"),
        dict(follow="door"),
        dict(pivot_local_mm=[1]),
    ):
        try:
            read(dict(door=bad, trim=dict(follow="door")))
        except SystemExit:
            continue
        raise AssertionError(bad)
bodies = {
    "door": Manifold.cube((100, 10, 10)),
    "trim": Manifold.cube((20, 10, 5)).translate((50, 0, 10)),
    "stop": Manifold.cube((8, 8, 6)).translate((55, 59, 2)),
}
parts["stop"] = dict(bbox_min=[0.055, 0.059, 0.002], bbox_max=[0.063, 0.067, 0.008])
args = argparse.Namespace(fps=120, seconds=1, shot="mechanism", assembly="report", tolerance=0.05)
report = check_path(bodies, args, parts, rig)
hits = {c["frame"] for c in report["collisions"]}
assert (
    report["samples"] == list(range(120))
    and 30 in hits
    and 90 in hits
    and not hits.intersection({0, 60, 119})
)
args.assembly = "strict"
try:
    check_path(bodies, args, parts, rig)
except SystemExit as e:
    assert "运动采样" in str(e)
else:
    raise AssertionError("未拦截开合中途碰撞")
print("120 帧往返、局部支点、跟随和中途撞件拦截通过")
