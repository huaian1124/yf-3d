"""用馆藏实拍和独立几何反例验证静物场景。"""

import argparse
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import manifold3d as mf
import numpy as np

repo = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=repo / "skills/yf-3d")
parser.add_argument("--rtx", action="store_true")
args = parser.parse_args()
scripts = args.skill.resolve() / "scripts"
sys.path.insert(0, str(scripts))
from assembly import inspect
from still_life import support_check, prepare_scene
from planner import compile_plan
from studio import read_glb

base = mf.Manifold.cube((100, 100, 10))
cube = mf.Manifold.cube((20, 20, 30))
for x, z, issue in [
    (40, 10, None),
    (93, 10, "tipping"),
    (40, 14, "gap"),
    (40, 8, "overlap"),
    (110, 10, "unsupported"),
]:
    bodies = {"base": base, "top": cube.translate((x, 40, z))}
    parents = {"base": None, "top": "base"}
    r = inspect(bodies, parents, 0.05)
    support_check(bodies, parents, r)
    if issue:
        assert issue in [i["type"] for i in r["issues"]], r
    else:
        assert not r["issues"] and r["supports"]["top"]["contact_mm2"] == 400
        assert r["supports"]["top"]["margin_mm"] == 10

# 上层悬臂本身能放稳，但其负载会将下层托盘的重心移出支撑面。
bodies = {
    "base": mf.Manifold.cube((10, 20, 10)).translate((45, 0, 0)),
    "tray": mf.Manifold.cube((100, 20, 1)).translate((0, 0, 10)),
    "weight": cube.translate((78, 0, 11)),
}
parents = {"base": None, "tray": "base", "weight": "tray"}
r = inspect(bodies, parents, 0.05)
support_check(bodies, parents, r)
assert {"part": "tray", "type": "tipping"} in r["issues"]

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)

    def run(source, title, *flags, fail=False):
        dest = folder / title
        cmd = [
            sys.executable,
            "-X",
            "utf8",
            scripts / "render.py",
            source,
            dest,
            "--scene",
            "--size",
            "480",
            "360",
            "--spp",
            "16",
            *flags,
        ]
        proc = subprocess.run(cmd, capture_output=True, encoding="utf8", errors="replace")
        if fail:
            assert proc.returncode and not dest.exists() and "tipping" in proc.stderr, proc.stderr
            return
        assert proc.returncode == 0, proc.stderr
        return json.loads((dest / "report.json").read_bytes())

    source = repo / "examples/porcelain.json"
    report = run(source, "pair")
    out = folder / "pair"
    assert len(report["assembly"]["supports"]) == 6 and not report["assembly"]["issues"]
    assert set(report["pbr"]) == {"west", "coral"}
    scene, _ = read_glb(out / "model.glb")
    assert len(scene["images"]) == 2
    plan = json.loads((out / "plan.json").read_bytes())
    assert compile_plan(plan, 4 / 3)[0] == (out / "source.pipe").read_bytes()
    for key, height in (("west", 184), ("coral", 176)):
        item = report["captures"][key]
        assert item["foreground"] == "u2netp" and not item["height_supplied"]
        assert item["width_iou"] > 0.95 and 0 < item["highlight_fraction"] < 0.25
        assert abs(item["estimated_height_mm"] / height - 1) < 0.05
        print(key, item["estimated_height_mm"], height)
    for bad in ("../bad.jpg", "C:/bad.jpg"):
        try:
            prepare_scene({"parts": {"object": {"shape": "photo", "image": bad}}}, folder, folder)
        except SystemExit as exc:
            assert "相对" in str(exc)
        else:
            raise AssertionError("路径越界")
    invalid = copy.deepcopy(plan)
    invalid["parts"]["west"]["offset"] = [75, 0]
    test = folder / "unstable.json"
    test.write_text(json.dumps(invalid))
    run(test, "reject", fail=True)
    flagged = run(test, "flagged", "--assembly", "report")
    assert any(i["type"] == "tipping" for i in flagged["assembly"]["issues"])
    if args.rtx:
        from cinematic import fingerprint
        from PIL import Image

        flags = ["--rtx", "--pbr", out / "surfaces.json", "--angle", "12", "--env-rotation"]
        for angle in (0, 90):
            info = run(out / "plan.json", str(angle), *flags, str(angle))
            assert info["rendering"]["env_rotation"] == angle
        assert (folder / "0/model.glb").read_bytes() == (folder / "90/model.glb").read_bytes()
        images = [np.asarray(Image.open(folder / str(i) / "render.png"), float) for i in (0, 90)]
        assert np.mean(np.abs(images[0] - images[1])) > 1
        setup = argparse.Namespace(studio="soft", angle=12, no_floor=False, hdr=None, env_rotation=0)
        key = fingerprint(out, setup, {}, 1.5).digest()
        setup.env_rotation = 90
        assert key != fingerprint(out, setup, {}, 1.5).digest()
    print("静物场景通过", "含 RTX 环境光" if args.rtx else "基础检查")
