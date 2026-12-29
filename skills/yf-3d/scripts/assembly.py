"""用毫米制实体布尔交集和最短距离检查 Bob 零件。"""

from itertools import combinations
from math import dist

from review import values
from studio import read_glb


def solids(path):
    try:
        import manifold3d as mf
        import numpy as np
    except ImportError:
        raise SystemExit("装配检查需要 numpy 和 manifold3d 4.0.0")
    scene, data = read_glb(path)
    result = {}
    for node in scene["nodes"]:
        if "mesh" not in node:
            continue
        if set(node) & {"translation", "rotation", "scale", "matrix", "children"}:
            raise SystemExit("装配检查要求 Bob 扁平网格")
        mesh = scene["meshes"][node["mesh"]]
        name = node["name"]
        if name in result or len(mesh["primitives"]) != 1:
            raise SystemExit("需要每个零件对应一个唯一三角网格")
        prim = mesh["primitives"][0]
        points = (
            np.asarray(list(values(scene, data, prim["attributes"]["POSITION"])), dtype=np.float32) * 1000
        )
        # GLB 为 Y 向上，运动轴和支点使用 Bob 的 Z 向上坐标。
        points[:,1],points[:,2]=-points[:,2],points[:,1].copy()
        faces = np.asarray(list(values(scene, data, prim["indices"])), dtype=np.uint32).reshape(-1, 3)
        if not np.isfinite(points).all() or faces.max() >= len(points):
            raise SystemExit("无效网格 " + name)
        try:
            result[name] = mf.Manifold(mf.Mesh(points, faces).merge())
        except RuntimeError as exc:
            raise SystemExit(f"{name} 不能作为封闭实体检查 {exc}")
    return result


def inspect(solids, parents, tolerance, contacts=None):
    contacts = contacts or {}
    issues = []
    checked = 0
    boxes = {name: m.bounding_box() for name, m in solids.items()}
    for a, b in combinations(solids, 2):
        attached = (
            parents.get(a) == b or parents.get(b) == a or b in contacts.get(a, ()) or a in contacts.get(b, ())
        )
        x, y = boxes[a], boxes[b]
        apart = any(x[i] > y[i + 3] or y[i] > x[i + 3] for i in range(3))
        if not attached and apart:
            continue
        first, second = solids[a], solids[b]
        checked += 1
        if attached:
            # 先在容差附近查找，避免接触的高面数物件遍历所有三角形组合。
            limit = dist(x[:3], y[3:]) + dist(x[3:], y[:3]) + 1
            radius = min(limit, max(1.0, tolerance * 2))
            gap = first.min_gap(second, radius)
            while gap >= radius and radius < limit:
                radius = min(radius * 4, limit)
                gap = first.min_gap(second, radius)
            if gap > tolerance:
                issues.append(dict(pair=[a, b], type="gap", mm=round(gap, 6)))
                continue
        if not apart:
            overlap = (first ^ second).volume()
            if overlap > max(1e-6, tolerance**3):
                issues.append(dict(pair=[a, b], type="overlap", mm3=round(overlap, 6)))
    return dict(parts=len(solids), pairs_checked=checked, tolerance_mm=tolerance, issues=issues)
