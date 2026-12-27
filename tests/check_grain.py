"""用实测 GLB 顶点核对实尺、纹路方向、切线和纹理复用。"""

import argparse
import json
from pathlib import Path
import sys
import tempfile
import shutil

import numpy as np

repo = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=repo / "skills/yf-3d")
skill = parser.parse_args().skill.resolve()
sys.path.insert(0, str(skill / "scripts"))
from pbr import apply_maps
from review import values
from studio import read_glb
from render import bob

with tempfile.TemporaryDirectory() as tmp:
    wd = Path(tmp)
    glb = wd / "test.glb"
    cfg = wd / "maps.json"
    shutil.copyfile(skill / "assets/met-36539.jpg", wd / "map.jpg")
    bob(
        b'a1=box(.2,.12,.1) | mat(color="#bd8123")\na2=box(.2,.12,.1) | move(.4,0,0) | mat(color="#bb8822")',
        wd,
        "--out",
        glb,
        "--scene",
    )
    spec = dict(base="map.jpg", normal="map.jpg", tile_mm=[100, 50], u_axis="x", tint=True)
    for opt in (
        dict(tile_mm=[]),
        dict(tile_mm=[1, False]),
        dict(rotation_deg=float("nan")),
        dict(u_axis="bad"),
        dict(tint=1),
        dict(tile_mm=[1, 0]),
    ):
        cfg.write_text(json.dumps({"a1": {**spec, **opt}}))
        try:
            apply_maps(glb, cfg)
        except SystemExit:
            continue
        raise AssertionError(opt)
    cfg.write_text(json.dumps({"a1": spec, "a2": dict(spec, rotation_deg=90, tint=False)}))
    report = apply_maps(glb, cfg)
    scene, data = read_glb(glb)
    assert len(scene["images"]) == len(scene["textures"]) == 1
    for mesh in scene["meshes"]:
        name = mesh["name"]
        prim = mesh["primitives"][0]
        attrs = prim["attributes"]
        uv, normals = [np.asarray(list(values(scene, data, attrs[k]))) for k in ("TEXCOORD_0", "NORMAL")]
        top = normals[:, 1] > 0.99
        extent = np.ptp(uv[top], axis=0)
        assert np.allclose(extent, [2, 2.4] if name == "a1" else [1.2, 4]), extent
        acc = scene["accessors"][attrs["TANGENT"]]
        start = scene["bufferViews"][acc["bufferView"]]["byteOffset"]
        t = np.frombuffer(data, "<f4", count=4 * acc["count"], offset=start).reshape(-1, 4)
        assert np.allclose((t[:, :3] * normals).sum(1), 0) and np.allclose(np.abs(t[:, 3]), 1)
        assert np.allclose(t[top, :3], [1, 0, 0] if name == "a1" else [0, 0, -1], atol=1e-6)
        color = scene["materials"][prim["material"]]["pbrMetallicRoughness"]["baseColorFactor"]
        assert (min(color[:3]) < 1) == (name == "a1")
        assert report[name]["maps"] == ["base", "normal"]
print("实尺、方向、贴图复用、染色、切线与错误拦截通过")
