"""从参考轮廓到 GLB，验证截面、通孔、偏移、明暗和拒绝路径。"""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import numpy as np

repo = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=repo / "skills/yf-3d")
scripts = parser.parse_args().skill.resolve() / "scripts"
sys.path.insert(0, str(scripts))
from assembly import solids
from profiles import delight
from render import metered_exposure

ramp = np.linspace(55, 180, 256).astype("uint8")[None, :, None].repeat(3, 2).repeat(50, 0)
assert delight(ramp).std() < ramp.std() * 0.25
assert np.array_equal(delight(np.full_like(ramp, 75)), np.full_like(ramp, 75))
assert [metered_exposure(1, {"mean": x}) for x in (30, 128, 200)] == [2, 1, 0.775]

with tempfile.TemporaryDirectory() as tmp:

    def run(title, source, width, *flags, error=None):
        dest = Path(tmp) / title
        cmd = [
            sys.executable,
            "-X",
            "utf8",
            scripts / "render.py",
            repo / "examples" / (source + ".png"),
            dest,
            "--width-mm",
            str(width),
            "--size",
            "320",
            "320",
            "--spp",
            "6",
            *flags,
        ]
        proc = subprocess.run(cmd, capture_output=True, encoding="utf8", errors="replace")
        if error:
            assert proc.returncode and error in proc.stderr and not dest.exists(), proc.stderr
            return
        assert proc.returncode == 0, proc.stderr
        report = json.loads((dest / "report.json").read_bytes())
        mesh = solids(dest / "model.glb")["body"]
        assert mesh.volume() > 0 and len(mesh.decompose()) == 1 and not report["warnings"]
        return mesh, report

    run("invalid", "cup", 84, "--profile", "--wall-mm", "60", error="壁厚")
    run("missing", "cup", 84, "--profile", "--handle", "right", error="--wall-mm")
    run("clash", "plate", 160, "--profile", "--extrude-mm", "12", error="--extrude-mm")
    for side in ("left", "right"):
        m, r = run(side, "cup", 84, "--profile", "--wall-mm", "4", "--handle", side)
        assert m.genus() == 1 and r["profile"]["overall_mm"][0] > 110
        assert (m.bounding_box()[0] < -60) == (side == "left")
        assert [m.slice(z).num_contour() for z in (3.9, 4.1, 47, 95)] == [1, 2, 3, 2]

    vase, r = run("lean", "offset", 125, "--profile", "--asymmetric", "--wall-mm", "3", "--delight")
    assert vase.genus() == 0 and vase.slice(178).num_contour() == 2
    assert abs(r["profile"]["center_travel_mm"][0] - 50) < 1
    assert r["profile"]["delighted"] and r["profile"]["silhouette_iou"]["front"] > 0.98
    plate, r = run("plate", "plate", 160, "--extrude-mm", "12")
    assert r["extrusion"]["round_holes"] == 4
    assert plate.genus() == r["extrusion"]["holes"] == 5
    assert np.allclose(r["extrusion"]["size_mm"], [160, 12, 100], atol=1)
    assert plate.slice(50).num_contour() == 2
    print("左右杯柄、底厚、偏口、贯穿孔、侧光校正与失败保护通过")
