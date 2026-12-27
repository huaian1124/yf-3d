"""在脱离原贴图库的目录重建组合工程，验证物件旋转与贴图切线。"""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=root / "skills/yf-3d")
skill = parser.parse_args().skill.resolve()
scripts = skill / "scripts"
sys.path.insert(0, str(scripts))
from studio import read_glb
from review import values

with tempfile.TemporaryDirectory() as folder:
    wd = Path(folder)
    raw = wd / "source"
    raw.mkdir()
    shutil.copyfile(skill / "assets/met-36539.jpg", raw / "wood.jpg")
    pattern = dict(base="wood.jpg", normal="wood.jpg", tile_mm=[71, 58], space="object", u_axis="x")
    spec = dict(
        models=dict(slab=dict(parts=dict(top=dict(shape="box", size=[130, 68, 10], material="wood")))),
        objects=dict(
            west=dict(model="slab", xy_mm=[-125, 12]), east=dict(model="slab", xy_mm=[150, 0], yaw=90)
        ),
    )
    src = raw / "source.json"
    src.write_text(json.dumps(spec))
    cfg = raw / "pbr.json"

    def build(path, out, *extra, fail=False):
        r = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                scripts / "render.py",
                path,
                out,
                "--project",
                "--size",
                "320",
                "240",
                "--spp",
                "4",
                *extra,
            ],
            capture_output=True,
            encoding="utf8",
        )
        if fail:
            assert r.returncode and not out.exists(), r.stderr
        else:
            assert r.returncode == 0, r.stderr

    first = wd / "first"
    cfg.write_text(json.dumps(dict(west__top=dict(pattern, base="../wood.jpg"))))
    build(src, first, "--pbr", cfg, fail=True)
    cfg.write_text(json.dumps(dict(west__top=pattern, east__top=pattern)))
    build(src, first, "--pbr", cfg)
    (png,) = list((first / "maps").glob("*.png"))
    with Image.open(png) as image:
        assert not image.getexif()
    raw.rename(wd / "unavailable")
    out = wd / "portable"
    build(first / "project.json", out)
    assert (first / "model.glb").read_bytes() == (out / "model.glb").read_bytes()
    assert (first / "project.json").read_bytes() == (out / "project.json").read_bytes()
    scene, data = read_glb(out / "model.glb")
    assert len(scene["images"]) == 1
    spans = []
    for mesh in scene["meshes"]:
        attrs = mesh["primitives"][0]["attributes"]
        normals = np.array(list(values(scene, data, attrs["NORMAL"])))
        top = normals[:, 1] > 0.99
        tc = np.array(list(values(scene, data, attrs["TEXCOORD_0"])))
        spans.append(np.ptp(tc[top], axis=0))
        acc = scene["accessors"][attrs["TANGENT"]]
        start = scene["bufferViews"][acc["bufferView"]]["byteOffset"]
        tangent = np.frombuffer(data, "<f4", count=4 * acc["count"], offset=start).reshape(-1, 4)
        expected = [1, 0, 0] if mesh["name"] == "west__top" else [0, 0, -1]
        assert np.allclose(tangent[top, :3], expected, atol=1e-6)
    assert np.allclose(spans, [[130 / 71, 68 / 58]] * 2)
print("贴图独立重建、内容去重、局部方向、切线与路径拦截通过")
