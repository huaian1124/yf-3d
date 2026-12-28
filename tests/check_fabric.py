"""在 Blender 后台检查布面非相邻三角形和沙发接触，参数为原版、新版 GLB。"""

import json
from pathlib import Path
import sys

from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/yf-3d/scripts"))
from studio import read_glb
from review import values


def inspect(path):
    scene, data = read_glb(path)
    trees, intersections = {}, {}
    for mesh in scene["meshes"]:
        name = mesh["name"]
        if not name.startswith(("throw_", "sofa_", "pillow_", "piping_", "cord_")):
            continue
        part = mesh["primitives"][0]
        vertices = list(values(scene, data, part["attributes"]["POSITION"]))
        indices = [v[0] for v in values(scene, data, part["indices"])]
        faces = [indices[i:i+3] for i in range(0, len(indices), 3)]
        tree = BVHTree.FromPolygons(vertices, faces, all_triangles=True)
        trees[name] = tree
        if name.startswith("throw_"):
            blanket = vertices
        if name.startswith(("throw_", "pillow_")):
            intersections[name] = sum(
                1 for a, b in tree.overlap(tree) if a < b
                and not {vertices[i] for i in faces[a]}.intersection(vertices[i] for i in faces[b])
            )
    assert len(intersections) == 3
    contacts = {}
    for name in intersections:
        contacts[name] = {
            key: len(hits) for key, tree in trees.items()
            if key != name and (hits := tree.overlap(trees[name]))
        }
    gap = min(tree.find_nearest(v)[3] for k, tree in trees.items() if k.startswith("sofa_") for v in blanket)
    return dict(self_intersections=intersections, contacts=contacts, nearest_vertex_mm=round(1000*gap, 3))


old, new = (inspect(Path(p)) for p in sys.argv[-2:])
print("YF_FABRIC", json.dumps(dict(before=old, after=new)))
assert old["contacts"].keys() == new["contacts"].keys()
assert not any(new["self_intersections"].values())
assert new["nearest_vertex_mm"] < 1
for name, hits in new["contacts"].items():
    if name.startswith("throw_"):
        assert not hits
    else:
        assert hits.keys() == old["contacts"][name].keys()
