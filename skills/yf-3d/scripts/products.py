"""按毫米定义电子、机械和消费产品的可编辑外观方案。"""

PRODUCTS = {
    "相机": (142, "橙色", "cinema"),
    "无线耳机": (88, "米白", "daylight"),
    "智能手表": (46, "深蓝", "industrial"),
    "PCB": (106, "墨绿", "tech"),
    "电源模块": (84, "深蓝", "industrial"),
    "开发板": (94, "墨绿", "industrial"),
    "齿轮箱": (124, "深蓝", "industrial"),
    "电机": (52, "黑色", "industrial"),
    "机械支架": (108, "橙色", "soft"),
}


def populate(product, color, put, parts):
    if product == "相机":
        put("body", "box", [142, 48, 80], color, bevel=7)
        put("top_cover", "box", [141, 47, 17], "abs", "body", bevel=4)
        put("foot", "box", [132, 41, 4], "rubber", "body", "bottom", bevel=1)
        put("mount", "cylinder", [71, 4], "aluminum", "body", "front", (9, 0), 1)
        parent = "mount"
        for key, d, h, mat in [
            ("barrel", 66, 17, "matte"),
            ("stripe", 65, 2, "aluminum"),
            ("hood", 64, 4, "matte"),
        ]:
            put(key, "cylinder", [d, h], mat, parent, "front", bevel=0.8)
            parent = key
        put("rim_a", "ring", [60, 47, 4], "rubber", "hood", "front")
        put("lens", "cylinder", [46, 3], "#164864", "hood", "front", bevel=1.3)
        put("finder", "box", [30, 3, 11], "matte", "top_cover", "front", (39, 0), 1)
        put("viewer", "box", [22, 1, 7], "#215762", "finder", "front", bevel=0.4)
        put("dial", "cylinder", [24, 6], "titanium", "top_cover", offset=(-43, 0), bevel=1)
        put("shutter", "cylinder", [18, 5], "matte", "top_cover", offset=(42, 0), bevel=1)
        put("trigger", "cylinder", [12, 2], color, "shutter", bevel=0.6)
        for n in range(5):
            put(f"grip{n}", "box", [1.6, 2, 42], "rubber", "body", "front", (-55 + n * 5, 0), 0.6)
    elif product == "无线耳机":
        put("case_body", "box", [88, 44, 28], color, bevel=9)
        put("band", "box", [80, 38, 1], "titanium", "case_body", bevel=0.4)
        put("lid", "box", [88, 44, 18], color, "band", bevel=8)
        put("led", "cylinder", [3, 1], "#34d6ac", "case_body", "front", (0, 2), 0.3)
        for i, x in enumerate((-20, 20)):
            p = f"pod{i}"
            put(p, "ellipsoid", [27, 24, 24], color, offset=(x, -43))
            put(f"vent{i}", "cylinder", [10, 1], "matte", p, bevel=0.4)
            put(f"tip{i}", "cylinder", [15, 6], "rubber", p, "right" if not i else "left", bevel=2)
            put(f"stem{i}", "cylinder", [10, 25], color, p, "front", bevel=2)
            put(f"pin{i}", "cylinder", [8, 1], "gold", f"stem{i}", "front", bevel=0.4)
    elif product == "智能手表":
        put("case_body", "cylinder", [42, 11], "titanium", bevel=2)
        put("crown", "cylinder", [7, 4], "aluminum", "case_body", "right", bevel=1)
        put("bezel", "ring", [41, 36, 2], "matte", "case_body")
        put("screen", "cylinder", [35.8, 1.5], "#111925", "case_body", bevel=0.6)
        for k, (face, length) in enumerate([("front", 61), ("back", 55)]):
            name = f"strap{k}"
            put(name, "box", [21, length, 4], color, "case_body", face, bevel=1.8)
            if k == 0:
                parts[name]["holes"] = [[0, y, 3] for y in range(-21, 22, 7)]
            else:
                put("clasp", "box", [23, 8, 6], "steel", name, "back", bevel=1)
        for i, (x, y) in enumerate([(0, 14), (14, 0), (0, -14), (-14, 0)]):
            put(f"tick{i}", "cylinder", [1.8, 0.4], "abs", "screen", offset=(x, y))
        put("hour", "box", [1.8, 10, 0.5], "abs", "screen", offset=(0, 4))
        put("minute", "box", [12, 1, 0.4], color, "hour", offset=(5, -4))
        put("hub", "cylinder", [2, 0.3], "gold", "minute", offset=(-5, 0))
    elif product in ("PCB", "电源模块", "开发板"):
        w = PRODUCTS[product][0]
        put("board", "box", [w, 64, 1.6], color, bevel=0.55)
        holes = [[x, y, 3.2] for x in (-w / 2 + 5, w / 2 - 5) for y in (-27, 27)]
        parts["board"]["holes"] = holes
        for i, (x, y, d) in enumerate(holes):
            put(f"plating{i}", "ring", [6, d, 0.15], "gold", "board", offset=(x, y))
        if product == "电源模块":
            for i, x in enumerate((-33, 33)):
                k = f"terminal{i}"
                put(k, "box", [13, 28, 12], "#166db5", "board", offset=(x, 0), bevel=0.8)
                for j, y in enumerate((-7, 7)):
                    put(f"screw{i}_{j}", "cylinder", [6, 1], "steel", k, offset=(0, y), bevel=0.3)
            put("core", "cylinder", [25, 7], "matte", "board", offset=(-9, 3), bevel=1)
            for i in range(4):
                put(f"coil{i}", "ring", [23 - i * 3.2, 21 - i * 3.2, 1.4], "gold", "core")
            for i, y in enumerate((-11, 10)):
                k = f"cap{i}"
                put(k, "cylinder", [14, 17], "rubber", "board", offset=(15, y), bevel=1)
                put(f"can{i}", "cylinder", [12, 0.6], "aluminum", k, bevel=0.2)
                put(f"line{i}", "box", [8, 0.6, 0.15], "steel", f"can{i}")
            put("sink", "box", [28, 9, 2], "steel", "board", offset=(-8, -20))
            for i in range(10):
                put(f"fin{i}", "box", [1, 9, 6], "aluminum", "sink", offset=(-12 + i * 2.6, 0))
        else:
            put("chip", "box", [23, 23, 3], "matte", "board", bevel=0.55)
            put("die", "box", [14, 14, 0.4], "steel", "chip", bevel=0.18)
            for i in range(12):
                pos = (i - 5.5) * 1.65
                for j, sign in enumerate((-1, 1)):
                    put(
                        f"solder{i}_{j}",
                        "box",
                        [0.85, 4, 0.5],
                        "solder",
                        "board",
                        offset=(pos, sign * 13.5),
                    )
                    put(f"leg{i}_{j}", "box", [4, 0.85, 0.5], "solder", "board", offset=(sign * 13.5, pos))
                    put(f"track{i}_{j}", "box", [0.4, 5, 0.12], "#59b99d", "board", offset=(pos, sign * 18))
            for i in range(5):
                put(
                    f"resistor{i}",
                    "box",
                    [8, 3, 1.4],
                    "matte",
                    "board",
                    offset=(-25, (i - 2) * 6),
                    bevel=0.2,
                )
            if product == "开发板":
                for j, y in enumerate((-25, 25)):
                    k = f"header{j}"
                    put(k, "box", [68, 5, 4], "rubber", "board", offset=(0, y), bevel=0.3)
                    for i in range(24):
                        put(f"post{j}_{i}", "box", [0.8, 0.8, 5], "gold", k, offset=((i - 11.5) * 2.54, 0))
                put("port", "box", [12, 15, 7], "aluminum", "board", offset=(-40, 0), bevel=0.7)
                put("insert", "box", [1, 11, 4], "matte", "port", "left")
                put("radio", "box", [21, 24, 3], "aluminum", "board", offset=(30, 0), bevel=0.6)
                put("reset", "cylinder", [5, 2], "#902315", "board", offset=(30, -17))
            else:
                for i in range(22):
                    put(f"edge{i}", "box", [2, 7, 0.15], "gold", "board", offset=((i - 10.5) * 3, -28))
                for i in range(3):
                    put(f"ic{i}", "box", [14, 8, 2], "matte", "board", offset=(30, (i - 1) * 14), bevel=0.4)
    elif product == "电机":
        put("rear", "box", [52, 52, 8], "aluminum", bevel=2)
        put("body", "box", [51, 51, 41], color, "rear", bevel=4)
        put("plate", "box", [52, 52, 8], "aluminum", "body", bevel=2)
        parts["plate"]["holes"] = [[x, y, 3] for x in (-20, 20) for y in (-20, 20)]
        put("boss", "cylinder", [27, 4], "steel", "plate", bevel=1)
        put("bearing", "ring", [17, 9, 2], "matte", "boss")
        put("shaft", "cylinder", [8, 25], "steel", "boss", bevel=0.7)
        put("plug", "box", [18, 5, 8], "abs", "body", "back", (0, -9), 0.5)
        for i in range(6):
            put(f"contact{i}", "box", [0.8, 2, 1.3], "gold", "plug", "back", ((i - 2.5) * 2.54, 0))
    elif product == "齿轮箱":
        put("plate", "box", [124, 86, 10], color, bevel=4)
        for i, (x, teeth) in enumerate([(-21, 32), (31.1, 20)]):
            k = f"wheel{i}"
            put(k, "gear", [2 * (teeth + 2), 10, 10], "gold" if not i else "steel", "plate", offset=(x, 0))
            holes = (
                [[18, 0, 13], [-18, 0, 13], [0, 18, 13], [0, -18, 13]]
                if not i
                else [[11, 0, 6], [-5.5, 9.53, 6], [-5.5, -9.53, 6]]
            )
            parts[k].update(teeth=teeth, angle=0 if not i else 9, holes=holes)
            put(f"shaft{i}", "cylinder", [9.6, 17], "titanium", "plate", offset=(x, 0), bevel=0.6)
        for i, x in enumerate((-54, 54)):
            for j, y in enumerate((-35, 35)):
                put(f"bolt{i}_{j}", "ring", [8, 4, 2], "aluminum", "plate", offset=(x, y))
    elif product == "机械支架":
        put("foot", "box", [108, 68, 8], color, bevel=2)
        parts["foot"]["holes"] = [[x, y, 8] for x in (-41, 41) for y in (-22, 18)]
        put("upright", "box", [96, 9, 72], color, "foot", offset=(0, 26), bevel=2)
        parts["upright"].update(holes=[[0, 7, 12]], hole_axis="y")
        for i, x in enumerate((-31, 31)):
            put(f"rib{i}", "box", [8, 36, 29], "titanium", "foot", offset=(x, 3.5), bevel=2)
        put("bearing", "ring", [38, 20, 10], "steel", "upright", "front", (0, 7))
        put("insert", "ring", [20, 12, 10], "gold", "upright", "front", (0, 7))
