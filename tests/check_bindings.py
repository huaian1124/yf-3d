"""从交付件复核共享纹理、格子边界、书名朝向和图集重建。"""

import argparse
from pathlib import Path
import sys
import numpy as np
from PIL import Image
import io
import json

repo = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=repo / "skills/yf-3d")
parser.add_argument("folder", type=Path)
args = parser.parse_args()
sys.path.insert(0, str(args.skill.resolve() / "scripts"))
from room_kit import binding_uv
from review import values
from studio import read_glb

path = args.folder
scene, binary = read_glb(path / "model.glb")
r = json.loads((path / "report.json").read_bytes())
shelf = "room" in r
pages = []
tiles = set()
for mesh in scene["meshes"]:
    name = mesh["name"]
    if not (name.startswith("spine_") if shelf else name.endswith("__volume")):
        continue
    prim = mesh["primitives"][0]
    mat = scene["materials"][prim["material"]]["pbrMetallicRoughness"]
    pages.append(mat["baseColorTexture"]["index"])
    xyz, uv = [
        np.asarray(list(values(scene, binary, prim["attributes"][key]))) for key in ("POSITION", "TEXCOORD_0")
    ]
    if shelf:
        cell = int(name.split("_")[-1]) * 7 % 24
    else:
        cell = r["pbr"][name]["binding"] - 1
        xyz = np.column_stack((-xyz[:, 2], xyz[:, 1], xyz[:, 0]))
    assert np.allclose(uv, binding_uv(xyz, cell), atol=2e-6)
    local = uv * [8, 3] - [cell % 8, cell // 8]
    assert local.min() > 0.02 and local.max() < 0.98
    assert np.corrcoef(xyz[:, 1], uv[:, 1])[0, 1] < -0.99
    tiles.add(cell)
assert len(pages) == (102 if shelf else 24) and len(set(pages)) == 1 and len(tiles) == 24
img = scene["images"][scene["textures"][pages[0]]["source"]]
view = scene["bufferViews"][img["bufferView"]]
start = view.get("byteOffset", 0)
with Image.open(io.BytesIO(binary[start : start + view["byteLength"]])) as atlas:
    assert atlas.size == (2048, 1920)
    assert np.asarray(atlas).std() > 25
    if not shelf:
        assert not r["assembly"]["issues"]
        spec = json.loads((path / "project.json").read_bytes())
        files = {v["base"] for v in spec["pbr"].values() if "binding" in v}
        assert len(files) == 1
        assert np.array_equal(np.array(atlas), np.array(Image.open(path / files.pop())))
print("书脊数量、装帧共享、方向、边界通过", len(pages), len(tiles))
