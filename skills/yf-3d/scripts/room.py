"""用 Bob 搭建单间阅读室，生成家具占地与第一人称路线。"""

import json
import math
import random

from planner import number, require

# 米制占地包含装饰，另留出通行半径。
FOOTPRINTS = {
    "sofa": (3.04, 1.12),
    "table": (1.56, 0.88),
    "shelf": (0.46, 2.70),
    "tree": (1.25, 1.25),
    "lamp": (0.56, 0.56),
}


def layout(config):
    require(
        isinstance(config, dict) and set(config) <= {"size_mm", "positions_mm"},
        "房间只接受 size_mm、positions_mm",
    )
    size = config.get("size_mm")
    require(
        isinstance(size, list)
        and len(size) == 3
        and all(map(number, size))
        and 6000 <= size[0] <= 9000
        and 5600 <= size[1] <= 9000
        and 3000 <= size[2] <= 4200,
        "阅读室宽 6000–9000、深 5600–9000、高 3000–4200 毫米",
    )
    fixed = config.get("positions_mm", {})
    require(isinstance(fixed, dict) and fixed.keys() <= FOOTPRINTS.keys(), "未知家具")
    w, d, h = [n / 1000 for n in size]
    x, y = w / 2, d / 2
    anchors = {
        "sofa": (0, y - 0.77),
        "shelf": (x - 0.26, 0.15),
        "table": (0, y - 2.46),
        "tree": (-x + 0.8, y - 1.03),
        "lamp": (1.96, y - 1.05),
    }
    path = [[0.65, -y + 0.42], [-1.38, y - 3.56]]
    radius = 0.26
    # 预留整段直线路线的包围矩形，自动机位和手动机位使用同一碰撞半径。
    clear = [path[1][0] - radius, path[0][1] - radius, path[0][0] + radius, path[1][1] + radius]
    bounds = {}
    for name in [*fixed, *(n for n in anchors if n not in fixed)]:
        a, b = FOOTPRINTS[name]
        if name in fixed:
            p = fixed[name]
            require(
                isinstance(p, list) and len(p) == 2 and all(map(number, p)), name + " 位置需提供两个毫米数"
            )
            candidates = [(p[0] / 1000, p[1] / 1000)]
        else:
            u, v = anchors[name]
            candidates = [
                (u + i * 0.1, v + j * 0.1)
                for i, j in sorted(
                    ((i, j) for i in range(-20, 21) for j in range(-20, 21)),
                    key=lambda pair: pair[0] ** 2 + pair[1] ** 2,
                )
            ]
        for u, v in candidates:
            l, f, r, t = [round(n, 5) for n in (u - a / 2, v - b / 2, u + a / 2, v + b / 2)]
            if name == "table" and (abs(u) + 1.98 >= x or abs(v) + 1.065 >= y):
                continue
            if l < -x + 0.02 or r > x - 0.02 or f < -y + 0.02 or t > y - 0.14:
                continue
            if all(
                r + 0.04 <= a0 or l >= a1 + 0.04 or t + 0.04 <= b0 or f >= b1 + 0.04
                for a0, b0, a1, b1 in [clear, *bounds.values()]
            ):
                bounds[name] = [l, f, r, t]
                break
        require(name in bounds, name + " 越界、遮挡入口路线或与其他家具冲突")
    return dict(
        size=[w, d, h], bounds=bounds, path=path, radius=radius, eye=1.55, target=[0, y - 1.15, 1.15]
    )


def build_room(path):
    config = json.loads(path.read_text("utf-8-sig"))
    room = layout(config)
    w, d, h = room["size"]
    X, Y = w / 2, d / 2
    lines = ["# 阅读室，米制 Z 向上"]
    rng = random.Random(34)
    wood = "7d5137"
    oak = "bc895d"
    cream = "eae0ce"
    black = "302827"
    gold = "bd8547"
    jade = "29615b"
    clay = "b45632"

    def part(name, shape, at, color):
        move = ",".join(f"{v:.6f}" for v in at)
        if color in (wood, oak):
            material = f'color="#{color}",shader=wood,color2="#{("573723" if color == wood else "976543")}",scale=2.5,roughness=0.48'
        elif color == "light":
            material = 'color="#fff0cd",emissive=(1,0.82,0.5),emission=2'
        else:
            material = f'color="#{color}",roughness=0.72'
        lines.append(f"{name}_{len(lines)} = {shape} | move({move}) | mat({material})")

    def box(name, at, size, color, bevel=0, rot=None):
        shape = "box(" + ",".join(f"{v:.6f}" for v in size) + ")"
        if bevel:
            shape += f" | bevel(all,{bevel},segs=4) | smooth()"
        if rot:
            shape += f" | rot({rot[0]},{rot[1]},{rot[2]})"
        part(name, shape, at, color)

    def cyl(name, at, r, height, color):
        part(name, f"cyl({r},{height},segs=48) | smooth()", at, color)

    def center(name):
        l, f, r, t = room["bounds"][name]
        return (l + r) / 2, (f + t) / 2

    # 落地窗、入口门洞、木格与踢脚线。
    # 交错铺板，窗外山脊为实际立面几何。
    rows = math.ceil(d / 0.215)
    for j in range(rows):
        cut = -1.25 + (j % 3) * 1.1
        for a, b in ((-X, cut), (cut, X)):
            box(
                "floor",
                ((a + b) / 2, -Y + (j + 0.5) * d / rows, -0.055),
                (b - a - 0.002, d / rows - 0.002, 0.11),
                oak,
            )
    for j, color in enumerate(["aec7c8", "829e9d", "496c66"]):
        points = [(-23, -5), (23, -5)]
        for k in range(115, -116, -1):
            v = k / 5
            z = (
                2.65
                - j * 0.85
                + 0.67 * math.sin(v * 0.54 + 2 * j)
                + 0.21 * math.sin(v * 1.52 + j)
                + 0.055 * math.sin(v * 7)
            )
            points.append((v, round(z, 4)))
        part("ridge", f"extrude2d({points},0,.08) | rot(90,0,0) | rot(0,0,90)", (-13 + 2 * j, 0, 0), color)
    box("ceiling", (0, 0, h + 0.05), (w, d, 0.1), "f6efdf")
    box("wall", (0, Y + 0.06, h / 2), (w, 0.12, h), cream)
    box("wall", (X + 0.06, 0, h / 2), (0.12, d, h), cream)
    for lo, hi in ((-X, 0.02), (1.28, X)):
        box("wall", ((lo + hi) / 2, -Y - 0.06, h / 2), (hi - lo, 0.12, h), cream)
    box("lintel", (0.65, -Y - 0.06, (h + 2.35) / 2), (1.26, 0.12, h - 2.35), cream)
    box("entry", (0.65, -Y - 0.09, 1.175), (1.26, 0.06, 2.35), wood)
    box("entry", (1.08, -Y - 0.035, 1.03), (0.23, 0.05, 0.044), gold, 0.012)
    box("sill", (-X - 0.05, 0, 0.16), (0.1, d, 0.32), wood)
    box("frame", (-X - 0.05, 0, h - 0.16), (0.1, d, 0.32), wood)
    for i in range(9):
        box("frame", (-X - 0.04, (d - 0.10) * (i / 8 - 0.5), h / 2), (0.1, 0.08, h - 0.64), wood)
    box("frame", (-X - 0.04, 0, h - 0.79), (0.12, d, 0.05), wood)
    for i in range(15):
        box("batten", (X - 1.31 + i * 0.086, Y - 0.048, h / 2), (0.055, 0.096, h), wood)
    for i in range(7):
        box("beam", (0, -Y + 0.42 + (d - 0.84) * i / 6, h - 0.06), (w, 0.085, 0.12), oak)
    box("trim", (0, Y - 0.018, 0.06), (w, 0.036, 0.12), wood)
    box("trim", (X - 0.009, 0, 0.06), (0.018, d, 0.12), wood)
    # 并排软垫、木扶手和倾斜靠枕。
    x, y = center("sofa")
    box("sofa", (x, y, 0.15), (2.94, 0.96, 0.18), wood, 0.035)
    box("sofa", (x, y + 0.35, 0.6), (2.98, 0.30, 0.84), "bf603b", 0.095)
    for i in (-1, 0, 1):
        box("sofa", (x + i * 0.83, y - 0.11, 0.365), (0.824, 0.86, 0.25), "d5784b", 0.07)
        box("sofa", (x + i * 0.83, y + 0.145, 0.735), (0.824, 0.225, 0.60), "ce6b41", 0.08, (-10, 0, 0))
    for sign in (-1, 1):
        for j in (-1, 1):
            cyl("sofa", (x + sign * 1.32, y + j * 0.37, 0.03), 0.045, 0.06, black)
        box("sofa", (x + sign * 1.375, y - 0.03, 0.478), (0.245, 0.98, 0.53), "bd5b35", 0.078)
        box(
            "sofa",
            (x + sign * 0.994, y - 0.148, 0.695),
            (0.442, 0.196, 0.445),
            jade if sign < 0 else "f4cf89",
            0.085,
            (-12, sign * 14, sign * 12),
        )
    # 后墙三联装饰画。
    for i in (-1, 0, 1):
        u = i * 0.795
        box("art", (u, Y - 0.038, 1.91), (0.74, 0.068, 1.13), black, 0.012)
        box("art", (u, Y - 0.076, 1.91), (0.696, 0.012, 1.086), "f6e8cd")
        part(
            "art",
            "cyl(.201,.009,segs=64) | rot(90,0,0)",
            (u + 0.06 * i, Y - 0.09, 2.13),
            [clay, "cf913b", jade][i + 1],
        )
        for k in range(3):
            base = 1.41 + 0.12 * k
            line = [(-0.32, 1.39), (0.32, 1.39)] + [
                (round(t / 100, 4), round(base + 0.17 + 0.095 * math.sin(t * 0.072 + i * 2 + k), 4))
                for t in range(32, -33, -2)
            ]
            part(
                "art",
                f"extrude2d({line},0,.003) | rot(90,0,0)",
                (u, Y - 0.105 + k * 0.005, 0),
                [black, jade, "d49058"][k],
            )
    x, y = center("table")
    box("rug", (x, y, 0.006), (3.82, 2.13, 0.012), "dfcfac")
    for sign in (-1, 1):
        for j in range(3):
            box("rug", (x + sign * (1.65 + 0.048 * j), y, 0.013), (0.014, 2.12, 0.002), jade)
        box("table", (x + sign * 0.526, y, 0.206), (0.14, 0.61, 0.388), wood, 0.018)
    for i in range(28):
        for side in (-1, 1):
            box("fringe", (x + side * 1.94, y - 1.02 + i * 0.075, 0.004), (0.06, 0.023, 0.008), "d8c8a6")
    box("table", (x, y, 0.428), (1.54, 0.84, 0.064), oak, 0.03)
    for i, c in enumerate([black, cream, clay]):
        box("table", (x - 0.32, y, 0.479 + i * 0.038), (0.38, 0.28, 0.037), c, 0.006, (0, 0, i * 6))
    part(
        "table",
        "revolve([(0,0),(.095,0),(.15,.074),(.134,.074),(.086,.014),(0,.014)],segs=64) | smooth()",
        (x + 0.31, y, 0.46),
        jade,
    )
    # 分层书架与书脊。
    x, y = center("shelf")
    box("shelf", (x + 0.19, y, 1.22), (0.04, 2.64, 2.44), wood)
    for i in range(4):
        box("shelf", (x, y - 1.29 + 0.86 * i, 1.22), (0.395, 0.04, 2.44), wood)
    for i in range(7):
        z = 0.02 + i * 0.39
        box("shelf", (x, y, z), (0.42, 2.62, 0.04), oak)
        if i == 6:
            break
        for j in range(3):
            v = y + (j - 1) * 0.86
            if (i + j) % 4 == 1:
                part(
                    "shelf",
                    "revolve([(0,0),(.07,0),(.104,.12),(.044,.198),(.042,.26),(0,.26)],segs=32) | smooth()",
                    (x, v, z + 0.02),
                    [jade, clay, cream][j],
                )
            else:
                for k in range(rng.randint(5, 10)):
                    ht = rng.uniform(0.20, 0.315)
                    box(
                        "shelf",
                        (x - 0.025, v - 0.35 + k * 0.069, z + 0.02 + ht / 2),
                        (0.255, 0.061, ht),
                        rng.choice([cream, clay, jade, "d3a157", black, "758071"]),
                    )
    x, y = center("lamp")
    cyl("lamp", (x, y, 0.025), 0.22, 0.05, black)
    cyl("lamp", (x, y, 0.77), 0.018, 1.47, gold)
    part("lamp", "sphere(.233,segs=48,rings=24) | smooth()", (x, y, 1.68), "light")
    room["lamp"] = [x, y, 1.68]
    x, y = center("tree")
    part("tree", "cone(.17,.235,.44,segs=48,z0=0) | smooth()", (x, y, 0), "bb7555")
    cyl("tree", (x, y, 0.44), 0.215, 0.015, black)
    for i in range(14):
        a = i * 2.4
        u, v = math.cos(a), math.sin(a)
        r = 0.44 - 0.017 * i
        z = 1.13 + i * 0.081
        part(
            "tree",
            f"tube([(0,0,.44),(.018,0,{z - 0.41}),({u * r},{v * r},{z})],r=.011,segs=8)",
            (x, y, 0),
            wood,
        )
        for j in (-1, 0, 1):
            part(
                "tree",
                f"sphere(1,segs=12,rings=8) | scale(.17,.079,.021) | rot(0,-32,{round(math.degrees(a)) + j * 48}) | smooth()",
                (x + u * (r - 0.08 * j * j), y + v * (r - 0.08 * j * j), z - 0.15 * j * j),
                rng.choice(["355437", "697843", "4d6838"]),
            )
    lines.extend(
        [
            "world(top=(0.62,0.8,1),horizon=(1,0.94,0.83),strength=1.1)",
            "sun(dir=(1,0.43,-0.57),strength=5)",
            f'light("area",at=({-X - 0.2},0,2.1),look=(1,1,1),size=4,power=190)',
            f'light("area",at=(0,0,{h - 0.19}),look=(0,0,0),size=2,power=78)',
            f"camera((0.65,{-Y + 0.42},1.55),(0,{Y - 1.15},1.15),fov=58)",
            "render(ground=false,bounces=6,denoise=true)",
        ]
    )
    return ("\n".join(lines) + "\n").encode(), room


def verify_room(room, report):
    """按实际网格复核导航障碍，不让生成物越出预留范围。"""
    require(not report.get("warnings"), "房间存在 Bob 建模警告，请检查 source.pipe")
    parts = report["parts"]
    for key, (l, f, r, t) in room["bounds"].items():
        group = [p for n, p in parts.items() if n.startswith(key + "_")]
        require(group, key + " 未生成")
        for p in group:
            x, y, z = p["bbox_min"]
            a, b, c = p["bbox_max"]
            require(
                x >= l - 0.001
                and y >= f - 0.001
                and z >= -0.001
                and a <= r + 0.001
                and b <= t + 0.001
                and c <= room["size"][2],
                key + " 超出预留碰撞范围",
            )
    room["meshes"] = len(parts)
    room["triangles"] = sum(p["tris"] for p in parts.values())
