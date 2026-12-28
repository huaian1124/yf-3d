"""复核标准湖屋板件的双向纹理缩放、切线与几何一致性。"""

import argparse
import json
from pathlib import Path
import sys

import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("model", type=Path)
parser.add_argument("--previous", type=Path)
parser.add_argument("--skill", type=Path, default=Path(__file__).resolve().parents[1] / "skills/yf-3d")
args = parser.parse_args()
sys.path.insert(0, str(args.skill.resolve() / "scripts"))
from review import values
from studio import read_glb


def members(path):
    scene, data = read_glb(path)
    for mesh in scene["meshes"]:
        name = mesh["name"]
        if name.split("_")[0] not in {
            "siding", "column", "frame", "sash", "rafter", "ledger", "eave", "fascia",
            "beam", "batten", "deck", "trim", "pierstone", "wall",
        }:
            continue
        prim = mesh["primitives"][0]
        at = prim["attributes"]
        if "TEXCOORD_0" not in at:
            continue
        index = np.array(list(values(scene, data, prim["indices"]))).reshape(-1, 3)
        pos, normals, uv = [np.array(list(values(scene, data, at[k]))) for k in ("POSITION", "NORMAL", "TEXCOORD_0")]
        acc = scene["accessors"][at["TANGENT"]]
        view = scene["bufferViews"][acc["bufferView"]]
        assert acc["componentType"] == 5126 and acc["type"] == "VEC4" and acc["count"] == len(normals)
        tangent = np.frombuffer(data, "<f4", len(normals)*4, view.get("byteOffset",0)+acc.get("byteOffset",0)).reshape(-1,4)
        assert np.allclose(np.linalg.norm(tangent[:, :3], axis=1), 1, atol=1e-5), name
        assert np.max(abs((tangent[:, :3]*normals).sum(1))) < 1e-5 and np.all(abs(tangent[:,3]) == 1), name
        yield name, (pos[index], normals[index], uv[index])


def distortion(pos, uv):
    # 将每个三角形的两个边向量换到面内正交坐标，奇异值比排除单位和旋转的影响。
    edges = pos[:, 1:] - pos[:, :1]
    a, b = edges.transpose(1, 0, 2)
    area = np.linalg.norm(np.cross(a, b), axis=1) / 2
    assert np.all(area > 0)
    x = a / np.linalg.norm(a, axis=1, keepdims=True)
    y = b - x * (b*x).sum(axis=1, keepdims=True)
    y /= np.linalg.norm(y, axis=1, keepdims=True)
    jac = np.linalg.solve(edges @ np.stack((x, y), axis=-1), uv[:, 1:] - uv[:, :1])
    scale = np.linalg.svd(jac, compute_uv=False)
    return scale[:, 0] / np.maximum(scale[:, 1], 1e-10), area


def measure(items):
    result = {}
    for name, (pos, normals, uv) in items.items():
        ratio, area = distortion(pos, uv)
        stat = result.setdefault(name.split("_")[0], dict(parts=0, faces=0, over2=0, peak=0, area_over2_m2=0))
        stat["parts"] += 1
        stat["faces"] += len(ratio)
        stat["over2"] += int((ratio > 2).sum())
        stat["peak"] = max(stat["peak"], round(float(ratio.max()), 5))
        stat["area_over2_m2"] += float(area[ratio > 2].sum())
    for stat in result.values():
        stat["area_over2_m2"] = round(stat["area_over2_m2"], 5)
    return result


current = dict(members(args.model))
assert len(current) == 240
report = dict(after=measure(current))
assert all(s["peak"] < 1.74 for s in report["after"].values())
if args.previous:
    previous = dict(members(args.previous))
    assert previous.keys() == current.keys()
    for name, (pos, normals, _) in current.items():
        assert np.array_equal(pos, previous[name][0]) and np.array_equal(normals, previous[name][1]), name
    report["before"] = measure(previous)
print(json.dumps(report, indent=2))
