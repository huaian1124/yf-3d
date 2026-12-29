"""比较 SimReady 减面前后的静态几何投影和材质。"""

import argparse
import json
from pathlib import Path
import sys

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skills/yf-3d/scripts"))
from studio import read_glb
from review import values


def triangles(folder):
    scene, binary = read_glb(folder/"model.glb")
    blocks = []
    slots = []
    for mesh in scene["meshes"]:
        for p in mesh["primitives"]:
            attrs = p["attributes"]
            pos = np.array(list(values(scene,binary,attrs["POSITION"])))
            idx = np.array(list(values(scene,binary,p["indices"]))).reshape(-1,3)
            blocks.append(pos[idx])
            assert {"TEXCOORD_0", "NORMAL", "TANGENT"} <= attrs.keys()
            mat = scene["materials"][p["material"]]
            slots.append((mat["name"], mat.get("alphaMode"), "normalTexture" in mat,
                          "baseColorTexture" in mat["pbrMetallicRoughness"]))
    return np.concatenate(blocks), sorted(slots)


def overlap(a, b, axis):
    # 两版使用同一投影范围。只测网格外轮廓，不把叶片透明区域解释为实体变化。
    lo, hi = a.min((0,1)), a.max((0,1))
    scale = 1000 / (hi-lo).max()
    masks = []
    for tri in (a,b):
        mask = np.zeros((1024,1024), dtype=np.uint8)
        pixels = np.rint((tri[:,:,axis] - lo[list(axis)]) * scale + 12).astype(np.int32)
        for face in pixels:
            cv2.fillConvexPoly(mask,face,1)
        masks.append(mask)
    x,y=masks
    return round(float((x & y).sum()/(x | y).sum()),5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original",type=Path)
    parser.add_argument("reduced",type=Path)
    args = parser.parse_args()
    output = {}
    for item in json.loads((Path(__file__).resolve().parents[1]/"examples/simready-lake.json").read_bytes()):
        name=item["asset"]
        a, slots = triangles(args.original/name)
        b, current = triangles(args.reduced/name)
        ratio = 0.5 if name == "decor_plant_dried_vase_a01" else 0.3
        assert slots == current and abs(len(b)/len(a)-ratio) < 0.01
        delta = np.max(abs(np.ptp(a,axis=(0,1))-np.ptp(b,axis=(0,1))))*1000
        assert delta < 1.1
        iou = [overlap(a,b,axis) for axis in ((0,1),(1,2),(0,2))]
        output[name] = dict(original=len(a), reduced=len(b), max_size_change_mm=round(float(delta),4), iou=iou)
    print(json.dumps(output,indent=2))
    assert all(min(row["iou"])>0.95 for row in output.values())
