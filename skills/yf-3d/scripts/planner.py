"""将简短中文需求或毫米制零件清单编译成可复查的 Bob 脚本。"""

import json
import math
import random
import re

from products import PRODUCTS, populate
from studio import MATERIALS, STUDIOS, read_glb, write_glb

COLORS = {
    "橙色": "#eb5821",
    "米白": "#f0e4ce",
    "深蓝": "#164773",
    "墨绿": "#146057",
    "红色": "#bd2825",
    "黑色": "#23272d",
    "白色": "#f5f2ed",
    "黄色": "#f4b226",
}
LOOKS = {
    "工业": "industrial",
    "白棚": "white",
    "暗棚": "dark",
    "柔光": "soft",
    "科技": "tech",
    "日光": "daylight",
    "电影": "cinema",
    "论文": "paper",
}
FACES = {
    "top": (2, 1),
    "bottom": (2, -1),
    "front": (1, -1),
    "back": (1, 1),
    "left": (0, -1),
    "right": (0, 1),
}
DIMS = {"vessel": 2, "ellipsoid": 3, "gear": 3, "box": 3, "cylinder": 2, "ring": 3, "sphere": 1, "cone": 3}


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def parse_brief(text):
    """仅接受可准确拆解的属性，避免遗漏用户要求。"""
    fields = {}
    tokens = {
        **dict.fromkeys(PRODUCTS, "product"),
        "音箱": "product",
        "音响": "product",
        "台灯": "product",
        "香水瓶": "product",
        "单单元": "drivers",
        "双单元": "drivers",
        **dict.fromkeys(COLORS, "color"),
        **dict.fromkeys(LOOKS, "studio"),
    }
    rest = re.sub(r"[\s,，、。；;]|请|制作|生成|做|一个|一台|一盏|桌面|的|风格", "", text)
    rest = re.sub(r"(深蓝|米白|墨绿)色", r"\1", rest)
    rest = (
        re.sub("pcb", "PCB", rest, flags=re.IGNORECASE)
        .replace("电路板", "PCB")
        .replace("步进电机", "电机")
        .replace("蓝牙耳机", "无线耳机")
    )
    while rest:
        size = re.match(r"(?:宽度?|直径)?(\d+(?:\.\d+)?)(毫米|厘米|mm|cm)", rest, re.IGNORECASE)
        if size:
            key = "width"
            val = float(size[1]) * (10 if size[2].lower() in ("厘米", "cm") else 1)
            rest = rest[size.end() :]
        else:
            val = next((word for word in tokens if rest.startswith(word)), None)
            require(val is not None, "无法识别需求片段 " + rest + "，请使用零件计划或 .pipe")
            key = tokens[val]
            rest = rest[len(val) :]
            if key == "studio":
                rest = rest.removeprefix("棚")
        require(key not in fields, "同一属性出现多次 " + key)
        fields[key] = val
    product = fields.get("product")
    require(product, "缺少产品名")
    if product == "音响":
        product = "音箱"
    require(product == "音箱" or "drivers" not in fields, "单元数仅用于音箱")
    fields["product"] = product
    return fields


def brief(text):
    fields = parse_brief(text)
    product = fields["product"]
    width, paint, look = {
        **PRODUCTS,
        "音箱": (200, "橙色", "industrial"),
        "台灯": (240, "墨绿", "dark"),
        "香水瓶": (84, "深蓝", "soft"),
    }[product]
    color = COLORS[fields.get("color", paint)]
    parts = {}

    def put(name, kind, dim, material, parent=None, face="top", offset=(0, 0), bevel=0):
        p = {"shape": kind, "size": dim, "material": material}
        if parent:
            p.update(parent=parent, face=face, offset=list(offset))
        elif any(offset):
            p["offset"] = list(offset)
        if bevel:
            p["bevel"] = bevel
        parts[name] = p

    if product in PRODUCTS:
        populate(product, color, put, parts)
    elif product == "音箱":
        put("body", "box", [200, 78, 108], color, bevel=9)
        put("panel", "box", [188, 4, 96], "matte", "body", "front", bevel=1.8)
        dual = fields.get("drivers") != "单单元"
        for i, x in enumerate([-45, 45] if dual else [0]):
            rim = f"rim{i}"
            put(rim, "cylinder", [79, 3], "gold", "panel", "front", (x, 0), 1)
            put(f"cone{i}", "cylinder", [75, 3], "rubber", rim, "front", bevel=1.3)
            put(f"roll{i}", "ring", [68, 53, 6], "matte", f"cone{i}", "front")
            put(f"cap{i}", "cylinder", [33, 7], "titanium", f"cone{i}", "front", bevel=3)
        for i, x in enumerate([-68, 68]):
            put(f"foot{i}", "box", [24, 54, 6], "rubber", "body", "bottom", (x, 0), 2)
        for i, x in enumerate([42, 68]):
            put(f"knob{i}", "cylinder", [21, 10], "gold", "body", "top", (x, 0), 1.5)
        for i in range(8):
            put(f"slot{i}", "box", [2, 33, 0.8], "matte", "body", "top", (-68 + 6 * i, 0), 0.3)
    elif product == "台灯":
        put("base", "cylinder", [160, 23], "stone", bevel=7)
        put("collar", "cylinder", [50, 15], "gold", "base", bevel=3)
        put("stem", "cylinder", [14, 170], "gold", "collar")
        put("globe", "sphere", [86], "opal", "stem")
        put("shade", "cone", [240, 104, 100], color, "globe")
        put("crown", "cylinder", [104, 7], "gold", "shade", bevel=2)
        put("switch", "cylinder", [16, 9], color, "base", offset=(50, 0), bevel=3)
    else:
        put("bottle", "box", [84, 52, 108], color, bevel=10)
        put("shoulder", "box", [72, 40, 4], "gold", "bottle", bevel=1.5)
        put("neck", "cylinder", [23, 13], "gold", "shoulder")
        put("stopper", "cylinder", [41, 33], "matte", "neck", bevel=4)
        put("coin", "cylinder", [28, 1], "gold", "stopper")
        put("badge", "box", [43, 2, 46], "abs", "bottle", "front", bevel=0.8)
        for i, h in enumerate([13, 25, 19]):
            put(f"bar{i}", "box", [3, 1, h], "gold", "badge", "front", ((i - 1) * 7, 0))
    factor = fields.get("width", width) / width
    require(0.2 <= factor <= 5, "宽度超出当前产品的参数范围")
    for p in parts.values():
        for field in ("size", "offset"):
            if field in p:
                p[field] = [round(x * factor, 6) for x in p[field]]
        if "holes" in p:
            p["holes"] = [[round(v * factor, 6) for v in row] for row in p["holes"]]
        if "bevel" in p:
            p["bevel"] *= factor
    return {"studio": LOOKS.get(fields.get("studio"), look), "parts": parts}


def number(x):
    return type(x) in (float, int) and abs(x) <= 100000


def paint(value):
    require(isinstance(value, str), "材质必须是名称或十六进制颜色")
    if value in MATERIALS:
        return MATERIALS[value]
    require(re.fullmatch("#[0-9a-fA-F]{6}", value), "未知材质 " + value)
    rgb = ",".join(f"{int(value[i : i + 2], 16) / 255:.8f}" for i in (1, 3, 5))
    return f"color=({rgb}),roughness=0.34"


def plan_input(path, edits):
    text = path.read_text("utf-8-sig")
    try:
        plan = brief(text) if path.suffix.lower() == ".txt" else json.loads(text)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"零件清单 JSON 错误 {exc}")
    return edit_plan(plan, edits)


def edit_plan(plan, edits):
    require(isinstance(plan, dict) and set(plan) <= {"studio", "parts"}, "计划仅接受 studio 和 parts")
    parts = plan.get("parts")
    require(isinstance(parts, dict) and 1 <= len(parts) <= 256, "需要 1 至 256 组零件")
    require(
        isinstance(plan.get("studio", "industrial"), str) and plan.get("studio", "industrial") in STUDIOS,
        "未知摄影棚",
    )
    changes = []
    for expr in edits:
        key, sep, value = expr.partition("=")
        name, _, field = key.partition(".")
        require(
            sep
            and name in parts
            and isinstance(parts[name], dict)
            and field
            in (
                "size",
                "offset",
                "bevel",
                "material",
                "holes",
                "teeth",
                "angle",
                "repeat",
                "path",
                "bend",
            ),
            "无效修改 " + expr,
        )
        if field != "material":
            try:
                value = json.loads(value)
            except json.JSONDecodeError:
                raise SystemExit("数值或数组不合法 " + expr)
        changes.append({"field": key, "before": parts[name].get(field), "after": value})
        parts[name][field] = value
    return plan, changes


def placements(pattern):
    """在安装面内生成毫米偏移。限额先于分配和散布搜索。"""
    require(isinstance(pattern, dict), "repeat 需要一个排布对象")

    def pair(v):
        return isinstance(v, list) and len(v) == 2 and all(map(number, v))

    def count(n):
        return type(n) is int and 1 <= n <= 256

    if set(pattern) == {"grid", "pitch"}:
        grid, step = pattern["grid"], pattern["pitch"]
        require(pair(grid) and all(map(count, grid)) and math.prod(grid) <= 256, "网格总数须在 1–256 之间")
        require(
            pair(step) and all(s >= 0 and (n == 1 or s > 0) for s, n in zip(step, grid)), "网格间距无效"
        )
        nx, ny = grid
        return [
            ((x - (nx - 1) / 2) * step[0], (y - (ny - 1) / 2) * step[1])
            for y in range(ny)
            for x in range(nx)
        ]
    if "circle" in pattern and {"circle", "radius"} <= pattern.keys() <= {"circle", "radius", "start"}:
        n, r, start = pattern["circle"], pattern["radius"], pattern.get("start", 0)
        require(count(n) and number(r) and r > 0 and number(start), "圆周参数无效")
        angles = (math.radians(start + i * 360 / n) for i in range(n))
        return [(r * math.cos(a), r * math.sin(a)) for a in angles]
    if set(pattern) == {"points"}:
        pts = pattern["points"]
        require(
            isinstance(pts, list) and 1 <= len(pts) <= 256 and all(map(pair, pts)),
            "点位需要 1–256 组二维坐标",
        )
        require(len(set(map(tuple, pts))) == len(pts), "点位不能重复")
        return pts
    if set(pattern) == {"scatter", "area", "spacing", "seed"}:
        n, area, spacing, seed = (pattern[k] for k in ("scatter", "area", "spacing", "seed"))
        require(
            count(n)
            and pair(area)
            and min(area) > 0
            and number(spacing)
            and spacing > 0
            and type(seed) is int
            and number(seed),
            "散布参数无效",
        )
        rng = random.Random(seed)
        pts = []
        for _ in range(100 * n):
            p = tuple(rng.uniform(-s / 2, s / 2) for s in area)
            if all(math.dist(p, q) >= spacing for q in pts):
                pts.append(p)
                if len(pts) == n:
                    return pts
        raise SystemExit(f"散布仅找到 {len(pts)}/{n} 个点，请减小间距、减少数量或扩大区域")
    raise SystemExit("未知排布或多余字段，请检查 repeat")


def expand_layout(plan):
    """父件先展开。子件继承同一编号，独立的子阵列追加编号。"""
    parts = plan["parts"]
    if not any(isinstance(p, dict) and "repeat" in p for p in parts.values()):
        return plan
    pending = dict(parts)
    copies = {None: [("", None)]}
    result = {}
    while pending:
        size = len(pending)
        for key, p in list(pending.items()):
            require(isinstance(p, dict), key + " 的零件定义无效")
            parent = p.get("parent")
            require(parent is None or isinstance(parent, str) and parent in parts, key + " 缺少父件")
            if parent not in copies:
                continue
            locations = placements(p["repeat"]) if "repeat" in p else [(0, 0)]
            require(len(result) + len(copies[parent]) * len(locations) <= 256, "展开后超过 256 个零件")
            base = p.get("offset", [0, 0])
            require(isinstance(base, list) and len(base) == 2 and all(map(number, base)), key + " 偏移无效")
            copies[key] = []
            for prefix, attached in copies[parent]:
                for i, (x, y) in enumerate(locations, 1):
                    suffix = prefix + (f"_{i:03}" if "repeat" in p else "")
                    name = key + suffix
                    require(
                        name not in result and (not suffix or name not in parts) and len(name) <= 48,
                        "展开名称冲突或过长 " + name,
                    )
                    spec = dict(p)
                    if attached is not None:
                        spec["parent"] = attached
                    if "repeat" in spec:
                        del spec["repeat"]
                        spec["offset"] = [round(base[0] + x, 7), round(base[1] + y, 7)]
                    result[name] = spec
                    copies[key].append((suffix, name))
            del pending[key]
        require(len(pending) < size, "排布中的零件依赖存在环路")
    return {**plan, "parts": result}


def vessel(part, d):
    """归一化的高度和直径可随零件尺寸缩放，底厚和径向壁厚独立以毫米计。"""
    rows = part.get("profile")
    require(
        isinstance(rows, list)
        and 2 <= len(rows) <= 128
        and all(
            isinstance(row, list) and len(row) == 2 and all(map(number, row)) and 0 < row[1] <= 1
            for row in rows
        ),
        "器物轮廓需要 2–128 行高度与直径比例",
    )
    require(
        rows[0][0] == 0
        and rows[-1][0] == 1
        and max(r for z, r in rows) == 1
        and all(a[0] < b[0] for a, b in zip(rows, rows[1:])),
        "轮廓须覆盖 0–1，按高度递增并达到指定直径",
    )
    wall = part.get("wall_mm", 0)
    require(
        number(wall) and 0 <= wall < min(d[1] * 450, min(r for z, r in rows) * d[0] * 500),
        "壁厚超出器物尺寸",
    )
    points = [(r * d[0] / 2, z * d[1]) for z, r in rows]
    edge = [(0, 0), *points]
    if wall:
        t = wall / 1000
        for (r, z), (a, b) in reversed(list(zip(points, points[1:]))):
            edge.append((a - t, b))
            if z <= t:
                edge.append((r + (a - r) * (t - z) / (b - z) - t, t))
                break
    edge.append((0, edge[-1][1]))
    coords = ",".join(f"({r:.10f},{z - d[1] / 2:.10f})" for r, z in edge)
    return f"revolve([{coords}],segs=128) | smooth(angle=42)"


def sweep(part):
    """把毫米中心线的折点换成相切圆弧，截面由 Bob 平行传输。"""
    require(
        set(part) <= {"shape", "path", "size", "bend", "offset", "material", "contacts"},
        "扫掠件使用独立世界坐标",
    )
    pts, size = part.get("path"), part.get("size")
    require(
        isinstance(pts, list)
        and 2 <= len(pts) <= 64
        and all(isinstance(p, list) and len(p) == 3 and all(map(number, p)) for p in pts),
        "扫掠路径需要 2–64 个 XYZ 点",
    )
    require(
        isinstance(size, list) and len(size) in (1, 2) and all(number(x) and x >= 0.05 for x in size),
        "截面需要直径或宽高",
    )
    shift = part.get("offset", [0, 0])
    require(
        isinstance(shift, list) and len(shift) == 2 and all(map(number, shift)),
        "扫掠偏移无效",
    )
    radius = math.hypot(*size) / 2
    bend = part.get("bend", 0)
    require(
        number(bend) and (bend > radius if len(pts) > 2 else bend == 0),
        "折点的弯曲半径须大于截面外接半径，直线不设弯曲",
    )
    require(len(set(map(tuple, pts))) == len(pts), "开放路径不允许重复点")
    lengths = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    require(min(lengths) >= 0.05, "路径线段过短")
    line = [pts[0]]
    previous = 0
    for i, p in enumerate(pts[1:-1], 1):
        u = [(b - a) / lengths[i - 1] for a, b in zip(pts[i - 1], p)]
        v = [(b - a) / lengths[i] for a, b in zip(p, pts[i + 1])]
        cos = sum(a * b for a, b in zip(u, v))
        require(-0.999999 < cos < 0.999999, "折点回折或共线，请调整路径")
        angle = math.acos(cos)
        trim = bend * math.tan(angle / 2)
        require(
            previous + trim < lengths[i - 1] - 0.01 and trim < lengths[i] - 0.01,
            "相邻弯头没有足够的直段",
        )
        previous = trim
        normal = [(b - a * cos) / math.sin(angle) for a, b in zip(u, v)]
        steps = math.ceil(angle / math.radians(5))
        for j in range(steps + 1):
            t = angle * j / steps
            line.append(
                [
                    x + a * (bend * math.sin(t) - trim) + n * bend * (1 - math.cos(t))
                    for x, a, n in zip(p, u, normal)
                ]
            )
    line.append(pts[-1])
    path = [tuple(round((x + d) / 1000, 10) for x, d in zip(p, [*shift, 0])) for p in line]
    if len(size) == 1:
        expr = f"tube({path},r={radius / 1000:.10f},segs=32) | smooth()"
    else:
        a, b = (x / 2000 for x in size)
        expr = f"sweep({[(-a, -b), (a, -b), (a, b), (-a, b)]},{path})"
    # 仅用于取景，真实边界由导出网格复核。
    center = [(max(row) + min(row)) / 2 for row in zip(*path)]
    extent = [max(row) - min(row) + radius / 500 for row in zip(*path)]
    return expr, (center, extent), sum(math.dist(a, b) for a, b in zip(line, line[1:]))


def compile_plan(plan, aspect, *, parts_only=False):
    parts = plan["parts"]
    bounds = {}
    expressions = {}
    repairs = []
    pending = dict(parts)
    for name in parts:
        require(
            name not in {"rim", "all", "top_rim", "bottom_rim", "frames", "frame", "t", "pi"}
            and re.fullmatch("[a-z][a-z0-9_]{0,47}", name),
            "零件名格式错误或使用保留字 " + name,
        )
    while pending:
        start = len(pending)
        for name, p in list(pending.items()):
            if isinstance(p, dict) and p.get("shape") == "sweep":
                contacts = p.get("contacts", [])
                require(
                    isinstance(contacts, list)
                    and all(isinstance(k, str) and k in parts and k != name for k in contacts)
                    and len(contacts) == len(set(contacts)),
                    name + " 需要不同的目标接触件名称",
                )
                expr, bounds[name], _ = sweep(p)
                expressions[name] = f"{expr} | mat({paint(p.get('material'))})"
                del pending[name]
                continue
            require(
                isinstance(p, dict)
                and set(p)
                <= {
                    "shape",
                    "size",
                    "material",
                    "bevel",
                    "face",
                    "parent",
                    "offset",
                    "holes",
                    "teeth",
                    "angle",
                    "hole_axis",
                    "profile",
                    "wall_mm",
                },
                name + " 含未知属性",
            )
            parent = p.get("parent")
            require(
                parent is None or (isinstance(parent, str) and parent in parts),
                name + " 缺少父件",
            )
            if parent and isinstance(parts[parent], dict):
                require(parts[parent].get("shape") != "sweep", "请把接头单独定位到扫掠端点")
            if parent in pending:
                continue
            shape = p.get("shape")
            dims = p.get("size")
            require(
                isinstance(shape, str)
                and shape in DIMS
                and isinstance(dims, list)
                and len(dims) == DIMS[shape]
                and all(number(v) and v >= 0.05 for v in dims),
                name + " 的形状或毫米尺寸无效",
            )
            face = p.get("face", "top")
            require(
                isinstance(face, str) and face in FACES and (parent or face == "top"), name + " 安装面无效"
            )
            axis, sign = FACES[face]
            offset = p.get("offset", [0, 0])
            require(
                isinstance(offset, list) and len(offset) == 2 and all(map(number, offset)),
                name + " 需要两个偏移值",
            )
            d = [x / 1000 for x in dims]
            require("holes" not in p or shape in ("box", "gear"), name + " 只有盒体或齿轮支持通孔")
            require(
                "hole_axis" not in p or ("holes" in p and p["hole_axis"] in ("x", "y", "z")),
                name + " 请选择孔轴 x、y 或 z",
            )
            require(
                not ({"teeth", "angle"} & p.keys()) or shape == "gear",
                name + " 只有齿轮支持 teeth 和 angle",
            )
            if shape != "vessel":
                require("profile" not in p and "wall_mm" not in p, name + " 轮廓和壁厚只用于回转器物")
            if shape == "vessel":
                require(face == "top", name + " 仅支持竖直摆放")
                extent = [d[0], d[0], d[1]]
                expr = vessel(p, d)
            elif shape == "ellipsoid":
                extent = d[:]
                expr = f"sphere(0.5,segs=64,rings=40) | scale({d[0]:.10f},{d[1]:.10f},{d[2]:.10f})"
            elif shape == "gear":
                teeth = p.get("teeth")
                angle = p.get("angle", 0)
                require(
                    type(teeth) is int
                    and 12 <= teeth <= 160
                    and teeth % 4 == 0
                    and number(angle)
                    and axis == 2
                    and d[2] < d[0] * (teeth - 2.5) / (teeth + 2),
                    name + " 齿轮参数错误",
                )
                extent = [d[0], d[0], d[1]]
                expr = f"gear({teeth},module={d[0] / (teeth + 2):.10f},h={d[1]:.10f},bore={d[2] / 2:.10f}) | rot(0,0,{angle})"
            elif shape == "box":
                extent = d[:]
                expr = f"box({d[0]:.10f},{d[1]:.10f},{d[2]:.10f})"
            elif shape == "sphere":
                extent = [d[0]] * 3
                expr = f"sphere({d[0] / 2:.10f},segs=64,rings=40)"
            else:
                extent = [max(d[:-1])] * 3
                extent[axis] = d[-1]
                if shape == "ring":
                    require(d[0] > d[1], name + " 外径须大于内径")
                    expr = f"pipe({d[0] / 2:.10f},{d[1] / 2:.10f},{d[2]:.10f},segs=96)"
                elif shape == "cone":
                    expr = f"cone({d[0] / 2:.10f},{d[1] / 2:.10f},{d[2]:.10f},segs=96)"
                else:
                    expr = f"cyl({d[0] / 2:.10f},{d[1]:.10f},segs=96)"
            bevel = p.get("bevel", 0)
            require(
                number(bevel) and bevel >= 0 and (not bevel or shape in ("box", "cylinder")),
                name + " 倒角参数无效",
            )
            if bevel:
                safe = min(bevel, min(dims) * 0.45)
                if safe < bevel - 1e-9:
                    repairs.append({"part": name, "field": "bevel", "before": bevel, "after": safe})
                    p["bevel"] = safe
                edge = "all" if shape == "box" else "rim"
                expr += f" | bevel({edge},{safe / 1000:.10f},segs=6)"
            if "holes" in p:
                holes = p["holes"]
                hole_axis = p.get("hole_axis", "z")
                line = "xyz".index(hole_axis)
                plane = [i for i in range(3) if i != line]
                require(isinstance(holes, list) and 1 <= len(holes) <= 64, name + " 需提供 1–64 个孔位")
                for j, row in enumerate(holes):
                    require(
                        isinstance(row, list) and len(row) == 3 and all(number(v) for v in row),
                        name + " 孔位格式错误",
                    )
                    x, y, diameter = row
                    require(diameter >= 0.05, name + " 孔径不能低于 0.05 毫米")
                    if shape == "gear":
                        root_radius = dims[0] * (teeth - 2.5) / (teeth + 2) / 2
                        require(
                            line == 2
                            and dims[2] / 2 + diameter / 2 < math.hypot(x, y) < root_radius - diameter / 2,
                            name + " 孔位须在轴孔与齿根之间",
                        )
                    else:
                        require(
                            all(
                                abs(a) + diameter / 2 + (safe if bevel else 0) < b / 2
                                for a, b in zip(row[:2], [dims[i] for i in plane])
                            ),
                            name + " 孔位超出平面",
                        )
                    require(
                        all(math.hypot(x - u, y - v) > (diameter + r) / 2 for u, v, r in holes[:j]),
                        name + " 孔位重叠",
                    )
                    at = [0, 0, 0]
                    at[plane[0]], at[plane[1]] = x / 1000, y / 1000
                    location = ",".join(f"{u:.10f}" for u in at)
                    expr += f" | cut(cyl({diameter / 2000:.10f},{extent[line] * 2:.10f},segs=48,axis={hole_axis}),at=({location}))"
            if shape not in ("box", "sphere", "ellipsoid") and axis != 2:
                expr += " | rot(" + (f"0,{sign * 90},0" if axis == 0 else f"{-sign * 90},0,0") + ")"
            pos = [0, 0, 0]
            if parent:
                base, span = bounds[parent]
                pos = base[:]
                pos[axis] += sign * (span[axis] + extent[axis]) / 2
            else:
                pos[2] = extent[2] / 2
            for k, delta in zip([k for k in range(3) if k != axis], offset):
                if parent:
                    require(abs(delta / 1000) < (span[k] + extent[k]) / 2, name + " 偏移导致与父件完全分离")
                pos[k] += delta / 1000
            bounds[name] = (pos, extent)
            move = ",".join(f"{x:.10f}" for x in pos)
            expressions[name] = f"{expr} | move({move}) | mat({paint(p.get('material'))})"
            del pending[name]
        require(start != len(pending), "零件依赖存在环路 " + str(list(pending)))
    if parts_only:
        return expressions, bounds, repairs
    lines = ["# 尺寸源自 plan.json，Bob 脚本使用米", "smooth(36)"]
    lines.extend(f"{k} = {v}" for k, v in expressions.items())
    lo = [min(c[i] - s[i] / 2 for c, s in bounds.values()) for i in range(3)]
    hi = [max(c[i] + s[i] / 2 for c, s in bounds.values()) for i in range(3)]
    lines.extend(camera_lines(lo, hi, aspect))
    if "a" in parts:
        lines[-3:] = [re.sub(r"\ba\b", "_yf_angle", line) for line in lines[-3:]]
    return ("\n".join(lines) + "\n").encode(), bounds, repairs


def camera_lines(lo, hi, aspect):
    x, y, z = [(a + b) / 2 for a, b in zip(lo, hi)]
    flat = hi[2] - lo[2] < 0.43 * max(hi[0] - lo[0], hi[1] - lo[1])
    radius = math.dist(lo, hi) * (1.25 if flat else 1.78) / min(1, aspect)
    return [
        "a = radians(24+360*frame/frames)",
        f"camera(({x:.9f}+{radius:.9f}*sin(a),{y:.9f}-{radius:.9f}*cos(a),{z + radius * (0.93 if flat else 0.37):.9f}),({x:.9f},{y:.9f},{z:.9f}),fov=34)",
        "render(size=(960,720),spp=32)",
    ]


def check_parts(bounds, report, plan=None):
    require(set(bounds) == set(report["parts"]), "导出零件与计划不符")
    for name, (center, size) in bounds.items():
        p = report["parts"][name]
        if plan and plan["parts"][name]["shape"] == "sweep":
            spec = plan["parts"][name]
            _, _, length = sweep(spec)
            section = spec["size"]
            area = math.prod(section) if len(section) == 2 else math.pi * (section[0] / 2) ** 2
            require(
                p.get("components", 1) == 1
                and p.get("genus", 0) == 0
                and math.isclose(p["volume"] * 1e9, area * length, rel_tol=0.012),
                name + " 扫掠截面体积异常",
            )
            allowance = math.hypot(*section) / 2000 + 1e-6
            for side, sign in (("bbox_min", -1), ("bbox_max", 1)):
                for x, c, d in zip(p[side], center, size):
                    require(
                        -1e-6 <= d / 2 - sign * (x - c) <= allowance,
                        name + " 扫掠边界异常",
                    )
            report.setdefault("sweeps", {})[name] = dict(length_mm=round(length, 4), section_mm=section)
            continue
        if plan and "holes" in plan["parts"][name]:
            require(
                p.get("genus", 0)
                == len(plan["parts"][name]["holes"]) + (plan["parts"][name]["shape"] == "gear"),
                name + " 实际通孔数量不符",
            )
        for side, sign in (("bbox_min", -1), ("bbox_max", 1)):
            expected = [a + sign * b / 2 for a, b in zip(center, size)]
            # 齿轮外径是齿顶圆直径，旋转后外接盒小于齿顶圆。
            if plan and plan["parts"][name]["shape"] == "gear":
                teeth = plan["parts"][name]["teeth"]
                for i, actual in enumerate(p[side][:2]):
                    radius = size[i] / 2
                    require(
                        radius * math.cos(math.pi / teeth) - 0.00006
                        <= sign * (actual - center[i])
                        <= radius + 0.00006,
                        name + " 齿顶圆不符",
                    )
                expected[:2] = p[side][:2]
            require(
                all(math.isclose(a, b, abs_tol=0.00006, rel_tol=0.001) for a, b in zip(expected, p[side])),
                name + " 实际包围盒与计划不符",
            )


def recolor(previous, plan, aspect, old_source, model, target):
    """仅在材料类型不变、源脚本与原计划完全相符时更新 GLB 颜色。"""
    old, _ = plan_input(previous / "plan.json", [])
    require(compile_plan(old, aspect)[0] == old_source, "旧计划与原始脚本不匹配")
    require(old["parts"].keys() == plan["parts"].keys(), "增减零件需要重新建模")
    scene, data = read_glb(model)
    meshes = {m["name"]: m for m in scene["meshes"]}
    for name, spec in plan["parts"].items():
        before = old["parts"][name]
        if spec == before:
            continue
        color = spec["material"]
        require(
            {**before, "material": color} == spec
            and color.startswith("#")
            and before["material"].startswith("#"),
            "仅纯色到纯色的修改可复用网格，其他改动请去掉 --reuse",
        )
        factor = []
        for i in (1, 3, 5):
            v = int(color[i : i + 2], 16) / 255
            factor.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
        for primitive in meshes[name]["primitives"]:
            idx = primitive["material"]
            require(
                sum(p.get("material") == idx for m in meshes.values() for p in m["primitives"]) == 1,
                "材质被多个零件共享，请重新建模",
            )
            scene["materials"][idx]["pbrMetallicRoughness"]["baseColorFactor"] = factor + [1]
    write_glb(target, scene, data)
