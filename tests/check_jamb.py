"""在多种房间尺寸中检查移门搭接、把手、固定窗和横梁的实测间隙。"""

import argparse
import json
from pathlib import Path
import sys
import tempfile

repo = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=repo / "skills/yf-3d")
args = parser.parse_args()
sys.path.insert(0, str(args.skill.resolve() / "scripts"))
from room import build_room
from render import bob
from assembly import solids


def check(size, wd):
    cfg = wd / "room.json"
    cfg.write_text(json.dumps(dict(size_mm=size)))
    script, room = build_room(cfg, True, True)
    lines = [
        line
        for line in script.splitlines()
        if line.startswith((b"sash_", b"frame_", b"pane_", b"sill_", b"slider_"))
    ]
    target = wd / f"moving-{size[0]}.glb"
    bob(b"\n".join(lines), wd, "--scene", "--out", target)
    models = solids(target)
    posts = [
        m
        for name, m in models.items()
        if name.startswith("sash_") and m.bounding_box()[5] - m.bounding_box()[2] > 2000
    ]
    assert len(posts) == 2
    fixed = [m for name, m in models.items() if name.startswith(("frame_", "sill_", "pane_"))]
    (grip,) = [
        m
        for name, m in models.items()
        if name.startswith("sash_") and 158 < m.bounding_box()[4] - m.bounding_box()[1] < 162
    ]
    opening = room["shore"]["opening"] * 1000
    for post in posts:
        assert post.volume() > 0 and len(post.decompose()) == 1
        # 隔离新搭接边，排除把手与原立柱的安装接触。
        x = post.bounding_box()[0] + 45.01
        import manifold3d as mf

        strip = post ^ mf.Manifold.cube([50, 10000, 5000]).translate([x, -5000, 0])
        assert strip.volume() > 0 and strip.min_gap(grip, 8) > 3.8
        for j in range(41):
            moving = post.translate([0, -opening * j / 40, 0])
            gap = min(moving.min_gap(m, 4) for m in fixed)
            assert gap > 0.44, (size, j, gap)
            if j in (0, 40):
                assert gap < 0.56, (size, j, gap)
    print(size, "两侧立柱各 41 个位置通过")


with tempfile.TemporaryDirectory() as tmp:
    for dims in ([6600, 6400, 3300], [6000, 5600, 3000], [9000, 9000, 4200]):
        check(dims, Path(tmp))
