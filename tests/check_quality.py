"""四类缺陷与配对对照，每类十组。用于回归，不估计真实场景准确率。"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw
from manifold3d import Manifold

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/yf-3d/scripts"))
from assembly import inspect
from review import detail, raster, score

cases = []


def record(kind, bad, good):
    cases.append((kind, bool(bad), bool(good)))


for i in range(10):
    a = Manifold.cube((20 + i, 20, 10))
    b = Manifold.cylinder(5, 3 + i * 0.2)

    def issues(z, parents):
        return inspect({"a": a, "b": b.translate((10, 10, z))}, parents, 0.05)["issues"]

    record("gap", issues(10.1 + i * 0.1, {"b": "a"}), issues(10.01, {"b": "a"}))
    record("overlap", issues(9.92 - i * 0.1, {}), issues(10, {}))
    mask = Image.new("L", (96, 96))
    ImageDraw.Draw(mask).ellipse((10 + i, 12, 85, 82 - i), fill=255)

    def weak(value):
        im = Image.new("L", mask.size, 180)
        im.paste(value, mask=mask)
        stats = {}
        detail(im, mask, stats)
        return "weak_outline" in stats["advisories"]

    record("outline", weak(180 + i), weak(60 + i * 8))
    pts = [(6, 6), (83, 8 + i), (12, 88)]

    def hidden(depth):
        front, back = {}, {}
        for d, zbuf in [(1, front), (depth, back)]:
            raster(zbuf, pts, [d] * 3, [0, 1, 2], mask.size)
        visible = sum(z >= back[k] for k, z in front.items()) / len(front)
        return (
            score(dict(visible=visible, issues=[], weak_outline=0, fill=0.8, black=0, white=0, detail=1))
            is None
        )

    record("occlusion", hidden(0.1 + i * 0.08), hidden(1.1 + i * 0.1))
assert len(cases) == 40
hits = sum(case[1] for case in cases)
false = sum(case[2] for case in cases)
print("检出", hits, "/40，误报", false, "/40")
assert hits >= 38 and false <= 2
