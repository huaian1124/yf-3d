"""验证刚体运动、撞件采样、相机轨迹、续渲和时间异常。"""

from argparse import Namespace
from pathlib import Path
import json
import sys
import tempfile

import numpy as np
from manifold3d import Manifold

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "skills/yf-3d/scripts"))
from assembly import solids
from cinematic import pose, check_path, frame_scene
from studio import stage, STUDIOS, read_glb
from render import bob
from temporal import analyze
from video import SHOTS

args = Namespace(
    fps=60, seconds=2, shot="explode", assembly="report", tolerance=0.05, studio="industrial", angle=None
)
parts = {
    "a": {"bbox_min": [0, 0, 0], "bbox_max": [0.01, 0.01, 0.01]},
    "b": {"bbox_min": [0.02, 0, 0], "bbox_max": [0.03, 0.01, 0.01]},
}
rig = {"a": {"move": [0.04, 0, 0]}, "b": {"move": [0, 0, 0]}}
cube = Manifold.cube((10, 10, 10))
bodies = {"a": cube, "b": cube.translate((20, 0, 0))}
r = check_path(bodies, args, parts, rig)
assert r["collisions"] and not any(c["frame"] in (0, 119) for c in r["collisions"])
args.assembly = "strict"
try:
    check_path(bodies, args, parts, rig)
except SystemExit as err:
    assert "运动采样" in str(err)
else:
    raise AssertionError("未拒绝撞件")
args.shot = "mechanism"
rig = {"a": {"pivot": [0.005, 0.005, 0.005], "turns": 1}}
m = pose(args.shot, 0.25, parts, rig)[0]["a"]
assert np.allclose(m @ np.array([0.01, 0.005, 0.005, 1]), [0.005, 0.01, 0.005, 1])
assert np.allclose(pose(args.shot, 1, parts, rig)[0]["a"], np.eye(4))


def stats(seq, loop=False):
    return analyze((bytes([v] * 50) for v in seq), loop)


transition = stats([20, 21, 25, 90, 91])
assert transition["max_luma_step"] == 65 and transition["max_luma_frame"] == 3
assert stats([1, 2, 3, 3, 4])["repeat_candidates"] == [3]
assert stats([10, 10, 170, 10, 10])["flash"] == [2]
assert stats([10, 12, 14, 100, 102, 104])["abrupt"] == [3]
assert stats(range(25), True)["seam_warning"]
assert not stats([1, 2, 3, 2], True)["seam_warning"]
with tempfile.TemporaryDirectory() as tmp:
    wd = Path(tmp)
    path = wd / "scene.glb"
    report = bob(b"spindle=box(1,2,3)", wd, "--out", path, "--scene")
    assert np.allclose(solids(path)["spindle"].bounding_box(),[-500,-1000,-1500,500,1000,1500])
    stage(path, wd / "base.glb", report["parts"].values(), STUDIOS["industrial"], [640, 360], 0, True)
    scene, _ = read_glb(wd / "base.glb")
    tests = []
    for shot in SHOTS:
        if shot in ("timeline", "tour"):
            continue
        args.shot = shot
        for t in (0, 0.27, 0.99):
            key = frame_scene(scene, report["parts"], {"spindle": {"turns": 1}}, args, t)
            cam = next(n for n in key["nodes"] if n.get("camera") == 0)
            assert np.isclose(np.linalg.norm(cam["rotation"]), 1)
            tests.append(json.dumps(key, allow_nan=False))
    assert len(set(tests)) >= 15
print("通过 8 种机位或刚体轨迹、碰撞采样、重复帧、闪烁、跳变和循环检查")
