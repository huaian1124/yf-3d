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


def spectacles(x, y, top):
    """以封面为支撑平面，镜圈与回弯镜腿分别形成前后两对支点。"""
    front = y - .056
    for side in (-1, 1):
        center = (x + side*.034, front, top+.022)
        yield "rim", "pipe(.022,.0206,.0024,segs=64) | scale(1.2,1,1) | rot(90,0,0)", center, "bronze"
        yield "optic", "cyl(.0206,.0011,segs=64) | scale(1.2,1,1) | rot(90,0,0)", center, "glass"
        yield "hinge", "cyl(.0023,.005,segs=20)", (x+side*.0595,front+.001,top+.028), "bronze"
        arm = [(side*a,b,h) for a,b,h in [(.0595,.001,.028),(.062,.016,.029),(.064,.093,.031),
               (.063,.104,.029),(.061,.113,.019),(.057,.126,.003),(.055,.13,.0016),(.053,.135,.0016)]]
        yield "temple", f"tube({arm},r=.0016,segs=12) | smooth()", (x,front,top), "bronze"
    yield "bridge", "tube(spline([(-.010,0,0),(-.005,0,.003),(0,0,.0037),(.005,0,.003),(.010,0,0)],5),r=.0012,segs=12) | smooth()", (x,front,top+.029), "bronze"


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


def build_room(path, enhanced=False, terrace=False):
    config = json.loads(path.read_text("utf-8-sig"))
    room = layout(config)
    if enhanced:
        room["annex"] = 2.65
    w, d, h = room["size"]
    X, Y = w / 2, d / 2
    lines = ["# 阅读室，米制 Z 向上"]
    rng = random.Random(34)
    wood = "885a3c" if enhanced else "7d5137"
    oak = "c88f60" if enhanced else "bc895d"
    cream = "eae0ce"
    black = "302827"
    gold = "bd8547"
    jade = "29615b"
    clay = "aa4c29" if enhanced else "b45632"

    def part(name, shape, at, color):
        move = ",".join(f"{v:.6f}" for v in at)
        if color == "glass":
            material = 'color="#edfaff",transmission=1,ior=1.47,roughness=.025'
        elif color == "lake":
            material = 'color="#255459",metallic=.56,roughness=.17'
        elif color in (wood, oak):
            material = f'color="#{color}",shader=wood,color2="#{("573723" if color == wood else "976543")}",scale=2.5,roughness=0.48'
        elif enhanced and color == gold:
            material = 'color="#cda460",metallic=.87,roughness=.30'
        elif enhanced and color == "stoneware":
            material = 'color="#244e49",roughness=.26,clearcoat=.58'
        elif enhanced and color == "bronze":
            material = 'color="#866042",metallic=.79,roughness=.41'
        elif color == "zinc":
            material = 'color="#444646",metallic=.68,roughness=.4'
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
    for j, color in enumerate([] if enhanced else ["aec7c8", "829e9d", "496c66"]):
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
    track = 0.205 if enhanced else 0.09
    box("entry", (0.65, -Y - track, 1.175), (1.26, 0.06, 2.35), wood)
    box("entry", (1.08, -Y - track + 0.055, 1.03), (0.23, 0.05, 0.044), gold, 0.012)
    if terrace:
        from shore import boardwalk

        boardwalk(room, box, cyl, part)
    else:
        box("sill", (-X - 0.05, 0, 0.16), (0.1, d, 0.32), wood)
    box("frame", (-X - 0.05, 0, h - 0.16), (0.1, d, 0.32), wood)
    if enhanced:
        # 滑门后的玄关与阅读室共用地坪，关闭时门扇完整覆盖洞口。
        depth = room["annex"]
        z = -Y - depth / 2 - 0.12
        box("floor", (0, z, -0.055), (w, depth + 0.24, 0.11), oak)
        box("annex", (0, z, h + 0.05), (w, depth, 0.1), cream)
        box("annex", (0, -Y - depth - 0.18, h / 2), (w, 0.12, h), cream)
        for sign in (-1, 1):
            box("annex", (sign * (X + 0.06), z, h / 2), (0.12, depth, h), cream)
        # 靠墙长凳、挂画、黄铜壁灯。
        box("bench", (0, z - 1.01, 0.43), (2.1, 0.43, 0.09), wood, 0.025)
        for sign in (-1, 1):
            box("bench", (sign * 0.78, z - 1.01, 0.1925), (0.12, 0.38, 0.385), wood, 0.012)
            part("globe", "sphere(.11,segs=24,rings=12) | smooth()", (sign * 1.32, z - 1.18, 1.72), "light")
        box("mirror", (0, z - 1.29, 1.61), (1.15, 0.05, 1.53), gold, 0.018)
        box("mirror", (0, z - 1.256, 1.61), (1.094, 0.02, 1.47), jade)
        part("mirror", "cyl(.34,.02,segs=64) | rot(90,0,0)", (0, z - 1.23, 1.61), gold)
        for i in range(8):
            for sign in (-1, 1):
                box(
                    "doorstrip",
                    (0.115 + i * 0.149, -Y - track + sign * 0.036, 1.175),
                    (0.012, 0.012, 2.33),
                    black,
                )
        box("entry", (0.19, -Y - track - 0.054, 1.14), (0.043, 0.048, 0.51), gold, 0.009)
        box("rail", (0.65, -Y - track, 2.39), (3.9, 0.1, 0.08), black)
        for sign in (-1, 1):
            jamb = f"box(.045,.042,{h if terrace else h - 0.64:.6f})"
            if terrace:
                # 搭接边随门移动。距固定立框 0.5 毫米，避让上下槛、横档和偏置把手。
                bar = max(2.33, h - 0.79) - h / 2
                jamb += f" | add(box(.033,.012,{h - .642:.6f},at=(.038,0,0)))"
                jamb += f" | cut(box(.014,.020,.052,at=(.051,0,{bar:.6f})))"
            part("sash", jamb, (-X - .145, sign * (d - .1) / 8, h / 2), wood)
            box(
                "sash",
                (-X - 0.145, 0, 0.034 if terrace and sign < 0 else h / 2 + sign * (h / 2 - 0.35)),
                (0.045, (d - 0.1) / 4, 0.06),
                wood,
            )
        if not terrace:
            box("sash", (-X - 0.145, 0, 1.18), (0.045, (d - 0.1) / 4, 0.04), wood)
        box(
            "sash",
            (-X - 0.112, (d - 0.1) / 8 - 0.09 if terrace else 0.24, 1.22),
            (0.028, 0.16, 0.035),
            gold,
        )
        # 窗外树群由枝干和三维叶簇组成，环境贴图只负责远景。
        grove = random.Random(71)
        for j in range(0 if terrace else 6):
            gx = -X - 1.3 - grove.random() * 2.4
            gy = -3 + j * 1.58
            top = grove.uniform(2.65, 4.8)
            part(
                "bark",
                f"tube([(0,0,-3),(.12,0,.9),(-.07,.1,{top})],r=[.14,.085,.016],segs=10)",
                (gx, gy, 0),
                "574936",
            )
            for k in range(12):
                a = 2.4 * k
                reach = 1.12 - 0.046 * k
                u, v = math.cos(a) * reach, math.sin(a) * reach
                level = top - 2.7 + 0.208 * k
                part(
                    "bark",
                    f"tube([(.05,0,{level - 0.39}),({u * 0.6},{v * 0.6},{level - 0.18}),({u},{v},{level})],r=[.026,.014,.004],segs=6)",
                    (gx, gy, 0),
                    "615139",
                )
                for q in range(13):
                    pos = (
                        gx + u * grove.uniform(0.5, 1.22) + grove.uniform(-0.23, 0.23),
                        gy + v + grove.uniform(-0.3, 0.3),
                        level + grove.uniform(-0.18, 0.22),
                    )
                    tip = (gx + u, gy + v, level)
                    part("twig", f"tube([{tip},{pos}],r=.003,segs=5)", (0, 0, 0), "594635")
                    part(
                        "groveleaf",
                        f"sphere(1,segs=8,rings=4) | scale(.145,.062,.017) | rot(0,{grove.randint(-45, 45)},{grove.randint(0, 180)}) | smooth()",
                        pos,
                        grove.choice(["7a8b39", "324623", "4f642d", "849549", "9b9e49"]),
                    )
        for j in range(2):
            for i in range(9):
                box(
                    "blind",
                    (-X + 0.04, (d / 2) * (j - 0.5), h - 0.39 - i * 0.066),
                    (0.108, d / 2 - 0.035, 0.012),
                    oak,
                    rot=(0, 22, 0),
                )
    for i in range(9):
        if enhanced and i == 4:
            continue
        box("frame", (-X - 0.04, (d - 0.10) * (i / 8 - 0.5), h / 2), (0.1, 0.08, h - 0.64), wood)
    box("frame", (-X - 0.04, 0, max(2.33, h - 0.79)), (0.12, d, 0.05), wood)
    for i in range(15):
        box("batten", (X - 1.31 + i * 0.086, Y - 0.048, h / 2), (0.055, 0.096, h), wood)
    for i in range(7):
        box("beam", (0, -Y + 0.42 + (d - 0.84) * i / 6, h - 0.06), (w, 0.085, 0.12), oak)
    box("trim", (0, Y - 0.018, 0.06), (w, 0.036, 0.12), wood)
    box("trim", (X - 0.009, 0, 0.06), (0.018, d, 0.12), wood)
    # 并排软垫、木扶手和倾斜靠枕。
    x, y = center("sofa")
    if enhanced:
        # 鼓起的超椭圆靠枕，边缘收紧并沿中缝包边。
        def pillow(sign):
            loops = []
            for i in range(23):
                a = math.pi * (i + 0.12) / 22.24
                ring = []
                for k in range(80):
                    t = 2 * math.pi * k / 80

                    def power(v):
                        return math.copysign(abs(v) ** 0.42, v)

                    f = math.sin(a) ** 0.54
                    ripple = (
                        1
                        + (0.025 * math.sin(t * 8 + sign) + 0.014 * math.sin(19 * t + a * 2))
                        * math.sin(a) ** 4
                    )
                    crease = 0.014 * math.sin(18 * t + sign * a * 2) * math.sin(a) ** 3
                    ring.append(
                        (
                            round(0.258 * f * power(math.cos(t)) * ripple, 5),
                            round((0.121 + crease) * math.cos(a) * (1 - 0.17 * math.sin(a) ** 5), 5),
                            round(0.26 * f * power(math.sin(t)), 5),
                        )
                    )
                loops.append(ring)
            turn = f" | rot({-16 + sign * 4},{sign * 12 + 5},{sign * 12 + 6})"
            pos = (x + sign * 0.973, y - 0.21, 0.741)
            part(
                "pillow",
                f"loft({loops})" + turn + " | smooth(angle=80)",
                pos,
                jade if sign < 0 else "e3c68c",
            )
            part(
                "cord",
                f"tube({loops[11] + [loops[11][0]]},r=.004,segs=6)" + turn,
                pos,
                "294234" if sign < 0 else "af834a",
            )

    box("sofa", (x, y, 0.15), (2.94, 0.96, 0.18), wood, 0.035)
    box("sofa", (x, y + 0.35, 0.6), (2.98, 0.30, 0.84), "bf603b", 0.095)
    for i in (-1, 0, 1):
        if enhanced:
            # 同一组截面决定坐垫表面和包边，受力区下陷、边角轻微起皱。
            rings = []
            for k in range(25):
                angle = math.pi * (k + 0.05) / 24.1
                radius = math.sin(angle) ** 0.32
                z = 0.125 * math.copysign(abs(math.cos(angle)) ** 0.48, math.cos(angle))
                ring = []
                for j in range(80):
                    a = math.tau * j / 80
                    u, v = [math.copysign(abs(d) ** 0.245, d) * radius for d in (math.cos(a), math.sin(a))]
                    sag = (0.015 if i == 0 else 0.008) * math.exp(
                        -3 * ((u + 0.13 * i) ** 2 + (v + 0.21) ** 2)
                    )
                    fold = 0.003 * math.sin(21 * a + angle * 3 + i) * radius**5
                    ring.append(
                        (
                            round(0.411 * u, 5),
                            round(0.43 * v, 5),
                            round(z + fold - sag * max(0, z / 0.125), 5),
                        )
                    )
                rings.append(ring)
            seat = (x + i * 0.83, y - 0.11, 0.365)
            part("sofa", f"loft({rings}) | smooth(angle=75)", seat, "b46d4d")
            for ring in (rings[8], rings[16]):
                part("piping", f"tube({ring + [ring[0]]},r=.003,segs=6) | smooth()", seat, "84432f")
        else:
            box("sofa", (x + i * 0.83, y - 0.11, 0.365), (0.824, 0.86, 0.25), "d5784b", 0.07)
        tilt = (-12 + i * 2, i * 1.2, 0) if enhanced else (-10, 0, 0)
        box(
            "sofa",
            (x + i * 0.83, y + 0.145, 0.735),
            (0.824, 0.225, 0.60),
            "bc714e" if enhanced else "ce6b41",
            0.08,
            tilt,
        )
    for sign in (-1, 1):
        for j in (-1, 1):
            cyl("sofa", (x + sign * 1.32, y + j * 0.37, 0.03), 0.045, 0.06, black)
        box("sofa", (x + sign * 1.375, y - 0.03, 0.478), (0.245, 0.98, 0.53), "bd5b35", 0.078)
        if enhanced:
            pillow(sign)
            continue
        box(
            "sofa",
            (x + sign * 0.994, y - 0.148, 0.695),
            (0.442, 0.196, 0.445),
            jade if sign < 0 else "f4cf89",
            0.085,
            (-12, sign * 14, sign * 12),
        )
    if enhanced:
        # 毛毯沿座面、圆角和前沿连续垂下，横截面的褶深随重力变化。
        rings = []
        path = [(2.43 - i * 0.047, 0.483 - 0.008 * math.sin(math.pi * i / 10), 0) for i in range(11)]
        for i in range(1, 11):
            a = i * math.pi / 20
            path.append((1.96 - 0.075 * math.sin(a), 0.415 + 0.075 * math.cos(a), a))
        path += [(1.885 - i * 0.001, 0.415 - i * 0.03, math.pi / 2) for i in range(1, 11)]
        for i, (v, z, a) in enumerate(path):
            ring = []
            for j in range(55):
                t = j / 54
                fold = 1 + math.sin(29 * t + 0.19 * i + 1.3 * math.sin(8 * t - 0.12 * i))
                depth = fold * (0.009 + 0.008 * math.sin(a)) + 0.005 * math.sin(51 * t + i * 0.08) ** 2
                hem = max(0, (i - 20) / 10) ** 2 * (0.02 * math.sin(11 * t) + 0.061 * t)
                ring.append(
                    (
                        round(0.26 + 0.51 * t + 0.037 * math.sin(i * 0.21), 5),
                        round(v - 2.43 - depth * math.sin(a), 5),
                        round(z + depth * math.cos(a) + hem, 5),
                    )
                )
            rings.append(
                ring
                + [
                    (u, round(v - 0.006 * math.sin(a), 5), round(h + 0.006 * math.cos(a), 5))
                    for u, v, h in reversed(ring)
                ]
            )
        part("throw", f"loft({rings}) | smooth(angle=65)", (x, y, 0), "466362")
    # 后墙三联装饰画。
    for i in (-1, 0, 1):
        u = i * 0.795
        box("art", (u, Y - 0.038, 1.91), (0.74, 0.068, 1.13), black, 0.012)
        box("art", (u, Y - 0.076, 1.91), (0.696, 0.012, 1.086), "f6e8cd")
        if enhanced:
            box("mount", (u, Y - 0.084, 1.91), (0.641, 0.004, 0.959), gold)
            box(
                "print" + str((53681, 55433, 36539)[i + 1]),
                (u, Y - 0.087, 1.91),
                (0.632, 0.002, 0.95),
                "faf5e9",
            )
            continue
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
    box("worktop" if enhanced else "table", (x, y, 0.428), (1.54, 0.84, 0.064), oak, 0.03)
    for i, c in enumerate([black, cream, clay]):
        z = 0.479 + i * 0.038
        turn = (0, 0, i * 6)
        if enhanced:
            # 纸芯相对封面内缩，书脊随书本旋转。
            a = math.radians(i * 6)
            for side in (-1, 1):
                box("binding", (x - 0.32, y, z + side * 0.017), (0.38, 0.28, 0.004), c, 0.0016, turn)
            box("pages", (x - 0.32, y, z), (0.367, 0.267, 0.03), "d5bf97", 0.001, turn)
            box(
                "binding",
                (x - 0.32 - 0.185 * math.cos(a), y - 0.185 * math.sin(a), z),
                (0.011, 0.28, 0.037),
                c,
                0.004,
                turn,
            )
        else:
            box("table", (x - 0.32, y, z), (0.38, 0.28, 0.037), c, 0.006, turn)
    part(
        "table",
        "revolve(spline([(0,.003),(.071,.003),(.084,0),(.088,.003),(.091,.01),(.118,.024),(.146,.058),(.149,.073),(.143,.074),(.137,.061),(.108,.027),(.081,.014),(0,.014)],5),segs=80) | smooth()"
        if enhanced
        else "revolve([(0,0),(.095,0),(.15,.074),(.134,.074),(.086,.014),(0,.014)],segs=64) | smooth()",
        (x + 0.31, y, 0.46),
        jade,
    )
    if enhanced:
        # 茶几上的果碗、陶杯和铜杯垫。
        for u, v, r, c in [
            (0.255, -0.025, 0.047, "df8b22"),
            (0.354, -0.037, 0.05, "c75925"),
            (0.319, 0.055, 0.044, "e1ad31"),
        ]:
            part(
                "citrus",
                f"revolve(spline([(0,.04),(.32,.012),(.79,.26),(1,.87),(.87,1.38),(.46,1.71),(.18,1.72),(0,1.62)],5),segs=48) | scale({r},{r * 0.97},{r}) | smooth()",
                (x + u, y + v, 0.474),
                c,
            )
            part(
                "stem",
                "cone(.004,.002,.011,segs=12) | rot(0,14,0)",
                (x + u, y + v, 0.474 + r * 1.72),
                "52532a",
            )
        cyl("table", (x + 0.013, y - 0.215, 0.465), 0.081, 0.01, gold)
        part(
            "porcelain",
            "revolve(spline([(0,.002),(.028,.002),(.036,0),(.04,.003),(.041,.009),(.048,.025),(.053,.063),(.056,.088),(.054,.089),(.051,.082),(.045,.032),(.035,.012),(0,.008)],5),segs=80) | smooth()",
            (x + 0.013, y - 0.215, 0.47),
            "ece0c4",
        )
        part("infusion", "cyl(.051,.003,segs=80)", (x + 0.013, y - 0.215, 0.545), "432312")
        # 茶壶为独立壶身、壶盖、铜钮、提梁和弯嘴，杯柄朝向座位。
        tx, ty = x + 0.035, y + 0.155
        cyl("table", (tx, ty, 0.468), 0.146, 0.016, wood)
        part(
            "celadon",
            "revolve(spline([(0,.002),(.048,.002),(.061,0),(.066,.008),(.091,.028),(.102,.067),(.091,.101),(.061,.126),(.058,.136),(.052,.136),(.052,.125),(.083,.097),(.093,.067),(.082,.033),(.056,.011),(0,.009)],5),segs=96) | smooth()",
            (tx, ty, 0.476),
            "stoneware",
        )
        part(
            "celadon",
            "revolve(spline([(0,0),(.054,0),(.064,.003),(.063,.007),(.048,.011),(.024,.017),(0,.018)],5),segs=80) | smooth()",
            (tx, ty, 0.612),
            "stoneware",
        )
        cyl("table", (tx, ty, 0.637), 0.015, 0.016, gold)
        part(
            "table",
            "tube([(.083*cos(pi*i/28),0,.102+.124*sin(pi*i/28)) for i in range(29)],r=.006,segs=10) | smooth()",
            (tx, ty, 0.476),
            "bronze",
        )
        part(
            "celadon",
            "tube(spline([(.073,-.032,.054),(.112,-.049,.072),(.134,-.064,.113),(.16,-.071,.127)],6),r=[.012+.021*(1-i/18)**2+.003*(i/18)**9 for i in range(19)],segs=36) | cut(tube([(.136,-.063,.113),(.17,-.075,.132)],r=.009,segs=32)) | smooth()",
            (tx, ty, 0.476),
            "stoneware",
        )
        part(
            "porcelain",
            "tube([(.045+.042*sin(pi*i/20),0,.03*cos(pi*i/20)) for i in range(21)],r=.006,segs=10) | smooth()",
            (x + 0.013, y - 0.215, 0.514),
            "ece0c4",
        )
        part("table", "pipe(.0565,.055,.0025,segs=48)", (x + 0.013, y - 0.215, 0.558), gold)
        # 书签从上册纸芯探出，书页上放置细框眼镜。
        box("table", (x - 0.386, y - 0.154, 0.553), (0.019, 0.103, 0.001), "743c28", rot=(0, 0, 12))
        for entry in spectacles(x-.32, y, z+.019):
            part(*entry)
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
                    f"revolve(spline([(0,0),(.067,0),(.074,.01),(.105,.093),(.091,.15),(.042,.21),(.038,.25),(.044,.258),(.034,.258),(.029,.224),(.09,.115),(.058,.024),(0,.02)],5),segs=64) | scale({0.85 + 0.1 * j},{0.85 + 0.1 * j},{0.86 + 0.06 * i}) | smooth()"
                    if enhanced
                    else "revolve([(0,0),(.07,0),(.104,.12),(.044,.198),(.042,.26),(0,.26)],segs=32) | smooth()",
                    (x, v, z + 0.02),
                    [jade, clay, cream][j],
                )
            else:
                cursor = v - 0.4
                for k in range(rng.randint(5, 10)):
                    ht = rng.uniform(0.20, 0.315)
                    color = rng.choice([cream, clay, jade, "d3a157", black, "758071"])
                    if enhanced:
                        width = 0.039 + 0.035 * (0.5 + 0.5 * math.sin(2.4 * k + i + j))
                        depth = 0.243 + 0.036 * math.cos(i + 2 * k)
                        cy = cursor + width / 2
                        cursor += width + 0.0025
                        # 书脊压纹随封皮贴图一起过滤，不再叠加独立的细金属片。
                        box("spine", (x - 0.025, cy, z + 0.02 + ht / 2), (depth, width, ht), color, 0.003)
                    else:
                        box(
                            "shelf",
                            (x - 0.025, v - 0.35 + k * 0.069, z + 0.02 + ht / 2),
                            (0.255, 0.061, ht),
                            color,
                        )
    x, y = center("lamp")
    cyl("lamp", (x, y, 0.025), 0.22, 0.05, black)
    cyl("lamp", (x, y, 0.77), 0.018, 1.47, gold)
    part("shade" if enhanced else "lamp", "sphere(.233,segs=48,rings=24) | smooth()", (x, y, 1.68), "light")
    if enhanced:
        cyl("lamp", (x, y, 1.46), 0.08, 0.03, gold)
        for n in range(8):
            z = (n - 3.5) * 0.047
            r = math.sqrt(0.234**2 - z * z)
            part("lamp", f"pipe({r + 0.003},{r - 0.002},.006,segs=64)", (x, y, 1.68 + z), gold)
    room["lamp"] = [x, y, 1.68]
    x, y = center("tree")
    if enhanced:
        part(
            "planter",
            "revolve(spline([(0,.009),(.155,.009),(.17,.002),(.177,.012),(.18,.042),(.229,.407),(.237,.43),(.233,.447),(.215,.448),(.206,.425),(.166,.076),(0,.06)],5),segs=80) | smooth()",
            (x, y, 0),
            "985837",
        )
    else:
        part("tree", "cone(.17,.235,.44,segs=48,z0=0) | smooth()", (x, y, 0), "bb7555")
    cyl("tree", (x, y, 0.44), 0.215, 0.015, black)
    for i in range(14):
        a = i * 2.4 + (0.23 * math.sin(i * 5) if enhanced else 0)
        u, v = math.cos(a), math.sin(a)
        r = 0.44 - 0.017 * i
        z = 1.13 + i * 0.081
        branch = "r=[.017,.009,.003],segs=10" if enhanced else "r=.011,segs=8"
        part(
            "tree",
            f"tube([(0,0,.44),(.018,0,{z - 0.41}),({u * r},{v * r},{z})],{branch})",
            (x, y, 0),
            wood,
        )
        for j in range(-2, 3) if enhanced else (-1, 0, 1):
            if enhanced:
                # 叶柄贴着枝条，沿叶脉弯曲，叶尖下垂。
                length = 0.175 + 0.031 * math.sin(7 * i + 2 * j)
                angle = math.degrees(a) + j * 56 + 9 * math.cos(i)
                frac = 1 - 0.165 * abs(j) + 0.032 * math.sin(i + j) if j else 1
                leaf = []
                for k in range(13):
                    f = k / 12
                    width = 0.003 + 0.065 * math.sin(math.pi * f) ** 0.85
                    rise = 0.052 * math.sin(3.5 * f) + 0.04 * f * math.cos(i + j)
                    leaf.append(
                        [
                            (
                                round(length * f, 5),
                                round(b * width, 5),
                                round(rise + width * (0.26 * abs(b) + 0.21 * b * f) + h, 5),
                            )
                            for b, h in [
                                (-1, 0),
                                (-0.5, 0),
                                (0, 0),
                                (0.5, 0),
                                (1, 0),
                                (1, 0.002),
                                (0.5, 0.002),
                                (0, 0.002),
                                (-0.5, 0.002),
                                (-1, 0.002),
                            ]
                        ]
                    )
                part(
                    "leaf",
                    f"loft({leaf}) | smooth() | rot(0,0,{angle})",
                    (x + 0.018 * (1 - frac) + u * r * frac, y + v * r * frac, z - 0.41 * (1 - frac)),
                    rng.choice(["355437", "697843", "4d6838"]),
                )
                continue
            part(
                "tree",
                f"sphere(1,segs=12,rings=8) | scale(.17,.079,.021) | rot(0,-32,{round(math.degrees(a)) + j * 48}) | smooth()",
                (x + u * (r - 0.08 * j * j), y + v * (r - 0.08 * j * j), z - 0.15 * j * j),
                rng.choice(["355437", "697843", "4d6838"]),
            )
    if enhanced:
        lines.append(f'light("point",at=({X - 1.25},0,2.61),color=(1,.86,.68),power=16,radius=.16)')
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
    extras = {
        "tree": ("leaf_", "planter_"),
        "lamp": ("shade_",),
        "shelf": ("spine_",),
        "table": (
            "binding_",
            "pages_",
            "worktop_",
            "citrus_",
            "celadon_",
            "porcelain_",
            "infusion_",
            "stem_",
        ),
    }
    for key, (l, f, r, t) in room["bounds"].items():
        group = [p for n, p in parts.items() if n.startswith((key + "_", *extras.get(key, ())))]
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
    for n, blanket in parts.items():
        if n.startswith("throw_"):
            l, f, r, t = room["bounds"]["sofa"]
            u, v, z = blanket["bbox_min"]
            # 垂毯离开前沿几厘米，仍须落在地毯上方且与茶几留出空隙。
            require(
                l <= u
                and v >= max(f - 0.07, room["bounds"]["table"][3])
                and z > 0.014
                and blanket["bbox_max"][0] <= r
                and blanket["bbox_max"][1] <= t,
                "毛毯越界",
            )
    room["meshes"] = len(parts)
    room["triangles"] = sum(p["tris"] for p in parts.values())
