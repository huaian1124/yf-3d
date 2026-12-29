"""用 Bob 搭建临湖木台，将校验过的 Poly Haven 几何和纹理合入同一 GLB。"""

import io
import json
import math
import random

from planner import sweep


def bank_profile(x, depth, y):
    """返回同一条起伏的水岸剖面，供放样和植被落点共用。"""
    beyond = max(0, abs(y) - depth / 2 - (2.95 if y < 0 else 0))
    inland = min(1, max(0, beyond - 0.32) / 4)
    edge = (
        x
        - 1.65
        + inland * (0.30 + 2.25 * math.sin(0.47 * beyond - 0.29) + 0.57 * math.cos(y * 0.89))
        - 0.23 * math.sin(y * 1.87)
    )
    crest = inland * (1.55 + 0.34 * math.cos(0.55 * y) + 0.18 * math.sin(y * 1.4))
    return [
        (edge - 0.9, -1.56),
        (edge, -0.82),
        (edge + 0.63, -0.47),
        (edge + 1.5, -0.23 + 0.22 * crest),
        (edge + 3.0, -0.19 + 0.48 * crest),
        (edge + 6, -0.18 + 0.87 * crest),
        (edge + 12, -0.18 + 1.43 * crest),
        (edge + 16, 1.8 + 0.68 * crest),
        (edge + 23, 3.1 + crest),
        (38, 2.85 + inland),
    ]


def bank_plants():
    """标准湖岸的分层植被。坐标采用 UE 的厘米制，横向落在放样截线上。"""
    rng = random.Random(490)
    for side in (-1, 1):
        for species, count, low, high, size in (
            ("grass_medium_02", 760, 0.38, 4.65, 2.95),
            ("periwinkle_plant", 92, 0.7, 3.2, 1.62),
            ("fern_02", 96, 0.84, 5.1, 1.34),
            ("shrub_03", 98, 3.6, 11.5, 4.25),
        ):
            patches = [
                (rng.uniform(0.6, 13.6), rng.uniform(low, high)) for _ in range(max(12, count // 14))
            ]
            # 靠水段以低矮地被为主，疏密错开，远端保留草坡空隙。
            if species == "grass_medium_02":
                patches.extend((i * 0.39 + 0.7, 1.15 + 0.47 * math.sin(i * 1.16)) for i in range(24))
            elif species == "fern_02":
                patches.extend(((1.45, 1.25), (2.9, 1.8), (4.2, 2.55), (5.7, 1.45)))
            transforms = []
            while len(transforms) < count:
                along, offset = rng.choice(patches)
                y = side * round(4 * ((3.2 if side > 0 else 6.15) + along + rng.gauss(0, 0.59))) / 4
                if abs(y) < (3.75 if side > 0 else 6.75) or abs(y) > 21:
                    continue
                profile = bank_profile(-3.3, 6.4, y)
                dx = offset + rng.gauss(0, 0.41)
                if not low <= dx <= high:
                    continue
                x = profile[1][0] + dx
                for (left, a), (right, b) in zip(profile, profile[1:]):
                    if left <= x <= right:
                        z = a + (b - a) * (x - left) / (right - left)
                        break
                scale = size * rng.uniform(0.65, 1.45)
                transforms.append(
                    ((x * 100, -y * 100, z * 100 - 1.7 * scale), rng.uniform(-180, 180), scale)
                )
            yield species, side, transforms


def bank_rings():
    """与 Bob 岸坡放样共用截线，远处截线之间的坡面是线性连接。"""
    return [-73., -51.75, -40.25, *[i/4 for i in range(-124, 125)], 40.25, 51.75, 73.]


def waterline():
    """沿实际水线与岸坡截线放置远景岩石和灌丛，坐标为 UE 厘米。"""
    rng = random.Random(524)
    rings = bank_rings()
    from bisect import bisect_left

    profiles = {y: bank_profile(-3.3, 6.4, y) for y in rings}

    def point(y, segment):
        j = bisect_left(rings, y)
        a, b = rings[j-1:j+1]
        x0, z0 = profiles[a][segment]
        x1, z1 = profiles[b][segment]
        f = (y-a)/(b-a)
        return (x0+(x1-x0)*f)*100, -y*100, (z0+(z1-z0)*f)*100

    for side in (-1, 1):
        rocks, shrubs = [], []
        for i in range(18):
            y = side * (15.5 + i * 1.86 + rng.uniform(-.63, .63))
            x, py, z = point(y, 1)
            scale = rng.uniform(.32, .94)
            rocks.append(((x, py, z-15*scale), rng.uniform(-180, 180), scale))
            # 沿同一条放样棱线落根，避开坡面四边形剖分对高度插值的影响。
            for _ in range(rng.randint(2, 5)):
                yp = y + rng.uniform(-.74, .74)
                x, py, z = point(yp, rng.choice((2, 3, 4, 5)))
                size = rng.uniform(1.6, 4.6)
                shrubs.append(((x, py, z-2*size), rng.uniform(-180, 180), size))
        yield "rock_moss_set_01", side, rocks
        yield "shrub_03", side, shrubs


def boardwalk(room, box, cyl, part):
    w, d, h = room["size"]
    x = -w / 2
    gap = (d - 0.1) / 4
    # 与网页相同的平滑入门路径，每厘米复核并保留采样余量。
    for i in range(math.ceil((0.65 - x) * 100) + 1):
        px = 0.65 - i * 0.01
        t = min(1, max(0, (-px + 0.65) / (0.25 - x)))
        py = room["path"][0][1] * (1 - t * t * (3 - 2 * t))
        margin = room["radius"] + 0.02
        for name, (lo, front, hi, back) in room["bounds"].items():
            if lo - margin < px < hi + margin and front - margin < py < back + margin:
                raise SystemExit(name + " 遮挡露台通道，请调整家具位置")
        if px < x + margin and abs(py) > gap / 2 - margin:
            raise SystemExit("移门净宽不足")
    room["shore"] = dict(deck=3.8, length=10.4, half_width=1.0, opening=gap)
    walnut = "885a3c"
    brass = "bd8547"
    # 落地移门，左右固定玻璃。门槛与室内地坪齐平。
    for s in (-1, 1):
        y = s * (d + gap) / 4
        box("sill", (x - 0.05, y, 0.16), (0.10, (d - gap) / 2, 0.32), walnut)
        box("pane", (x - 0.05, y, h / 2), (0.009, (d - gap) / 2, h - 0.64), "glass")
    box("slider", (x - 0.145, 0, (h - 0.32) / 2), (0.01, gap - 0.04, h - 0.36), "glass")
    box("threshold", (x - 0.08, 0, -0.015), (0.18, gap, 0.03), brass)
    # 可行走区域四周都要留出完整的远水渐隐区，陆侧水面延伸到岸坡下方。
    box("lake", (x - 5, 0, -0.87), (164, 164, 0.10), "lake")
    rings = []
    for y in bank_rings():
        profile = bank_profile(x, d, y)
        ring = [(round(u, 5), y, round(z, 5)) for u, z in profile]
        rings.append(ring + [(38, y, -2.0), (round(profile[0][0], 5), y, -2.0)])
    part("bank", f"loft({rings}) | smooth(angle=55)", (0, 0, 0), "605343")
    # 潮湿的石基延伸到水下，封闭露台侧面。
    box("pierstone", (0, -1.44, -0.64), (w + 0.18, d + 2.88, 1.04), "695f50", 0.014)
    # 两侧种植槽之间留出两米宽通行区。板缝下另设承托梁。
    for i in range(52):
        u = x - (i + 0.5) * 0.2
        width = d if i < 19 else 2
        box("deck", (u, 0, -0.045), (0.195, width, 0.09), "b49272", 0.004)
        for s in (-1, 1):
            cyl("bolt", (u, s * 0.83, 0.0008), 0.011, 0.002, "544635")
    for s in (-1, 1):
        box("rail", (x - 5.2, s * 0.84, -0.18), (10.4, 0.136, 0.18), walnut)
        box(
            "earth",
            (x - 4.85, s * (d / 4 + 0.55), -0.59),
            (4.7, d / 2 - 1.05, 0.80),
            "554a37",
        )
        box(
            "earth",
            (x - 3.34, s * (d / 4 + 0.55), 0.105),
            (1.04, d / 2 - 1.12, 0.21),
            "544938",
        )
        box(
            "rail",
            (x - 2.77, s * (d / 4 + 0.55), 0.115),
            (0.096, d / 2 - 1.08, 0.23),
            walnut,
        )
        # 柱顶为 480 毫米。扶手两端在柱外回弯，底面与柱顶相接。
        rail, _, _ = sweep(
            dict(
                size=[80, 32],
                bend=45,
                path=[[-125, 0, 390], [-125, 0, 496], [-3770, 0, 496], [-3770, 0, 390]],
            )
        )
        part("rail", rail, (x, s * (d / 2 - 0.05), 0), walnut)
        for i in range(4):
            box(
                "rail",
                (x - 0.23 - i * 1.14, s * (d / 2 - 0.05), -0.18),
                (0.10, 0.10, 1.32),
                walnut,
            )
        for i in range(5):
            u = x - 3.95 - i * 1.56
            cyl("post", (u, s * 0.935, -0.215), 0.081, 1.78, walnut)
            cyl("cap", (u, s * 0.935, 0.693), 0.087, 0.04, brass)
            cyl("beacon", (u, s * 0.935, 0.768), 0.057, 0.11, "light")
            cyl("cap", (u, s * 0.935, 0.837), 0.076, 0.028, "443830")
            # 防护笼、灯帽、柱脚铸件与钢索穿孔套。
            part(
                "hood",
                "revolve([(0,0),(.089,0),(.088,.008),(.026,.042),(0,.042)],segs=40) | smooth()",
                (u, s * 0.935, 0.851),
                "bronze",
            )
            cyl("cap", (u, s * 0.935, 0.898), 0.014, 0.01, brass)
            for j in range(6):
                a = j * math.pi / 3
                cyl(
                    "cage",
                    (u + 0.061 * math.cos(a), s * 0.935 + 0.061 * math.sin(a), 0.768),
                    0.0038,
                    0.112,
                    "bronze",
                )
            for z in (0.041, 0.544, 0.594):
                part("collar", "pipe(.086,.079,.027,segs=48)", (u, s * 0.935, z), "bronze")
            for j in (-1, 1):
                part(
                    "rivet",
                    "cyl(.012,.01,segs=12) | rot(90,0,0)",
                    (u, s * 0.853, 0.544 if j < 0 else 0.594),
                    brass,
                )
            if i < 4:
                # 三股绳以相差 120 度的相位沿下垂中心线缠绕。
                for strand, c in enumerate(("ab9067", "a68558", "b99c70")):
                    twist = f"2*pi*(i/9+{strand}/3)"
                    part(
                        "rope",
                        f"tube([(-1.56*i/189,.009*cos({twist}),.56-.18*sin(pi*i/189)+.009*sin({twist})) for i in range(190)],r=.0088,segs=6) | smooth()",
                        (u, s * 0.935, 0),
                        c,
                    )
        # 末端系缆桩，两端锚固，避让通行中心线。
        q = x - 9.39
        box("cleat", (q, s * 0.855, 0.014), (0.258, 0.117, 0.028), "bronze", 0.01)
        for side in (-1, 1):
            cyl("cleat", (q + side * 0.061, s * 0.855, 0.052), 0.023, 0.05, "bronze")
            for offset in (-1, 1):
                cyl("bolt", (q + side * 0.096, s * 0.855 + offset * 0.034, 0.032), 0.008, 0.008, brass)
        box("cleat", (q, s * 0.855, 0.091), (0.326, 0.05, 0.04), "bronze", 0.016)
    # 湖景立面。屋顶向外出挑，檐下露出椽尾，靠湖一侧布置滴水边。
    half = d / 2
    box("roof", (-0.37, 0, h + 0.226), (w + 1.6, d + 0.92, 0.15), "zinc", 0.018)
    box("eave", (x - 0.53, 0, h + 0.119), (1.06, d + 0.83, 0.061), walnut, 0.007)
    box("fascia", (x - 1.09, 0, h + 0.13), (0.095, d + 0.86, 0.24), walnut, 0.008)
    box("drip", (x - 1.167, 0, h + 0.225), (0.034, d + 0.945, 0.096), "zinc", 0.007)
    box("ledger", (x - 0.196, 0, h - 0.112), (0.17, d + 0.22, 0.215), walnut, 0.01)
    for i in range(15):
        v = (i - 7) * (d + 0.64) / 14
        box("rafter", (x - 0.632, v, h + 0.016), (0.88, 0.099, 0.143), walnut, 0.007)
    for sign in (-1, 1):
        v = sign * (half - 0.065)
        box("pierstone", (x - 0.24, v, 0.218), (0.365, 0.36, 0.436), "695f50", 0.012)
        box("column", (x - 0.24, v, h / 2 + 0.105), (0.209, 0.213, h - 0.65), walnut, 0.011)
        box("shoe", (x - 0.24, v, 0.488), (0.23, 0.233, 0.11), "zinc", 0.008)
        # 门廊灯罩、底板和端盖彼此咬合，避开活动门的轨道。
        box("lightbase", (x - 0.359, v, 1.89), (0.04, 0.166, 0.50), "zinc", 0.009)
        box("porch", (x - 0.407, v, 1.89), (0.075, 0.108, 0.345), "light", 0.009)
        for t in (-1, 1):
            box("lampcap", (x - 0.41, v, 1.89 + 0.19 * t), (0.107, 0.15, 0.04), "zinc", 0.005)
        # 固定窗下方分层石台，滑门外侧留出净空。
        box(
            "pierstone",
            (x - 0.076, sign * (d + gap) / 4, 0.145),
            (0.079, (d - gap) / 2 - 0.012, 0.281),
            "695f50",
            0.007,
        )
        box(
            "flashing",
            (x - 0.077, sign * (d + gap) / 4, 0.301),
            (0.078, (d - gap) / 2, 0.022),
            "zinc",
            0.003,
        )
        side = sign * (half + 0.15)
        box("pierstone", (0, side, 0.373), (w, 0.066, 0.75), "695f50", 0.008)
        for i in range(27):
            box(
                "siding",
                (x + (i + 0.5) * w / 27, side, h / 2 + 0.378),
                (w / 27 - 0.009, 0.07, h - 0.75),
                walnut,
                0.006,
            )
    # 玄关侧翼用高低错开的屋面、竖向挂板及石基替代裸墙。
    y = -half - 1.445
    box("roof", (0, y, h + 0.164), (w + 0.94, 3.105, 0.104), "zinc", 0.015)
    for sx in (x - 0.153, -x + 0.153):
        box("pierstone", (sx, y, 0.40), (0.067, 2.65, 0.80), "695f50", 0.007)
        for i in range(15):
            box("siding", (sx, y + (i - 7) * 0.176, h / 2 + 0.4), (0.068, 0.167, h - 0.80), walnut, 0.005)
    box("pierstone", (0, -half - 2.93, 0.40), (w + 0.31, 0.07, 0.80), "695f50", 0.007)
    for i in range(32):
        box(
            "siding",
            (x + (i + 0.5) * w / 32, -half - 2.931, h / 2 + 0.4),
            (w / 32 - 0.009, 0.07, h - 0.8),
            walnut,
            0.005,
        )


def scatter(root, scene, append, attr, room):
    """共用网格，实例只存变换。限定为素材清单中的静态三角网格。"""
    import numpy as np
    from PIL import Image

    w, d, _ = room["size"]
    rng = random.Random(361)
    x = -w / 2
    counts = {}
    triangles = 0
    originals = {}

    def instance(asset, meshes, xyz, scale, yaw):
        nonlocal triangles
        for m, n in meshes:
            scene["scenes"][scene.get("scene", 0)]["nodes"].append(len(scene["nodes"]))
            scene["nodes"].append(
                dict(
                    name=f"shore_{asset}_{counts[asset]}_{m}",
                    mesh=m,
                    translation=xyz,
                    rotation=[0, math.sin(yaw), 0, math.cos(yaw)],
                    scale=scale,
                )
            )
            triangles += n
        counts[asset] += 1

    for key in (
        "fern_02",
        "grass_medium_02",
        "rock_moss_set_01",
        "shrub_03",
        "periwinkle_plant",
        "pine_sapling_small",
    ):
        pine = key == "pine_sapling_small"
        rock = key == "rock_moss_set_01"
        data = json.loads((root / f"{key}_1k.gltf").read_bytes())
        binary = (root / f"{key}.bin").read_bytes()

        def texture(layer):
            raw = (root / f"{name}_{layer}_1k.jpg").read_bytes()
            mime = "image/jpeg"
            if layer == "diff" and not rock and suffix != "_bark":
                alpha = "opacity" if key == "periwinkle_plant" else "alpha"
                with (
                    Image.open(io.BytesIO(raw)) as source,
                    Image.open(root / f"{name}_{alpha}_1k.png") as mask,
                ):
                    rgba = source.convert("RGB")
                    rgba.info.clear()
                    rgba.putalpha(mask.convert("L"))
                    stream = io.BytesIO()
                    rgba.save(stream, format="PNG")
                    raw = stream.getvalue()
                    mime = "image/png"
            scene["images"].append(dict(bufferView=append(raw), mimeType=mime))
            scene["textures"].append(dict(source=len(scene["images"]) - 1))
            return dict(index=len(scene["textures"]) - 1)

        mat = len(scene["materials"])
        for suffix in ["_bark", "_twig"] if pine else [""]:
            name = key + suffix
            pbr = dict(baseColorTexture=texture("diff"), metallicFactor=0, roughnessFactor=0.87)
            material = dict(
                name=name, pbrMetallicRoughness=pbr, normalTexture=texture("nor_gl"), doubleSided=True
            )
            if not rock:
                pbr["metallicRoughnessTexture"] = texture("arm")
                if suffix != "_bark":
                    material.update(alphaMode="MASK", alphaCutoff=0.47)
            scene["materials"].append(material)

        def array(index):
            a = data["accessors"][index]
            v = data["bufferViews"][a["bufferView"]]
            return np.frombuffer(
                binary,
                dtype={5126: "<f4", 5123: "<u2", 5125: "<u4"}[a["componentType"]],
                offset=v.get("byteOffset", 0) + a.get("byteOffset", 0),
                count=a["count"] * {"VEC3": 3, "VEC2": 2, "SCALAR": 1}[a["type"]],
            ).reshape(a["count"], -1)

        meshes = []
        for mesh in data["meshes"][:1] if pine else data["meshes"]:
            for prim in mesh["primitives"]:
                pos, nor, uv = [array(prim["attributes"][k]) for k in ("POSITION", "NORMAL", "TEXCOORD_0")]
                idx = array(prim["indices"]).ravel()
                # 按 UV 梯度累加三角形切线，避开退化坐标。
                faces = idx.reshape(-1, 3)
                i, j, k = faces.T
                du, dv = uv[j] - uv[i], uv[k] - uv[i]
                det = du[:, 0] * dv[:, 1] - du[:, 1] * dv[:, 0]
                tangent = np.zeros_like(pos)
                delta = ((pos[j] - pos[i]) * dv[:, 1:2] - (pos[k] - pos[i]) * du[:, 1:2]) * np.sign(
                    det[:, None]
                )
                for col in faces.T:
                    np.add.at(tangent, col, delta)
                tangent -= nor * (tangent * nor).sum(1, keepdims=True)
                bad = np.linalg.norm(tangent, axis=1) < 1e-7
                tangent[bad] = np.cross(nor[bad], np.eye(3)[abs(nor[bad]).argmin(1)])
                tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
                attrs = dict(
                    POSITION=attr(pos, "VEC3"),
                    NORMAL=attr(nor, "VEC3"),
                    TEXCOORD_0=attr(uv, "VEC2"),
                    TANGENT=attr(np.column_stack((tangent, np.ones(len(pos)))), "VEC4"),
                )
                scene["accessors"][attrs["POSITION"]].update(
                    min=pos.min(0).tolist(), max=pos.max(0).tolist()
                )
                view = append(idx.tobytes())
                scene["bufferViews"][view]["target"] = 34963
                scene["accessors"].append(
                    dict(
                        bufferView=view,
                        componentType=5123 if idx.itemsize == 2 else 5125,
                        count=len(idx),
                        type="SCALAR",
                    )
                )
                meshes.append((len(scene["meshes"]), len(idx) // 3))
                scene["meshes"].append(
                    dict(
                        name=mesh["name"],
                        primitives=[
                            dict(
                                attributes=attrs,
                                material=mat + prim["material"],
                                indices=len(scene["accessors"]) - 1,
                            )
                        ],
                    )
                )
        counts[key] = 0
        originals[key] = meshes if pine else meshes[:1]

        def place(u, v, z, scale):
            yaw = rng.random() * math.pi
            chosen = (
                meshes
                if pine
                else [meshes[counts[key]] if counts[key] < len(meshes) else rng.choice(meshes)]
            )
            height = scale * (0.75 + 0.25 * math.sin(u * 5)) if rock else scale
            instance(key, chosen, [u, z, -v], [scale, height, scale], yaw)

        for s in (-1, 1):
            if pine:
                place(x - 4.24 + s * 0.16, s * (d / 2 - 0.54), -0.24, 4.25 + s * 0.54)
                place(x - 6.38 - s * 0.19, s * (d / 2 - 0.24), -0.27, 3.38 - s * 0.48)
                continue
            for i in range(
                {
                    "fern_02": 19,
                    "grass_medium_02": 48,
                    "rock_moss_set_01": 12,
                    "shrub_03": 21,
                    "periwinkle_plant": 8,
                }[key]
            ):
                near = i % 3 == 0 and not rock
                u = x - (rng.uniform(2.94, 3.72) if near else rng.uniform(4, 7))
                v = s * rng.uniform(1.36 if not rock else 1.92, d / 2 - 0.09)
                scale = rng.uniform(0.42, 0.76) if rock else rng.uniform(0.95, 1.75)
                place(u, v, 0.202 if near else -0.21, scale)

    # 复用近岸网格，在视线两侧错开岩礁和植被。输入坐标采用 glTF 的 Y 轴向上。
    # 当前校验过的首块苔石在中心垂线上表面高 0.503 米。更换模型时重新测定。
    for side, (cx, cy) in enumerate(((-25.6, 7.5), (-33.8, -11.5))):
        for i, (dx, dy, width, height) in enumerate(
            (
                (0, 0, 1.72, 1.54),
                (0.48, -1.96, 0.99, 0.91),
                (-0.9, 2.1, 1.21, 1.18),
                (0.84, 3.13, 0.62, 0.64),
                (1.85, -0.12, 0.72, 0.59),
                (-1.78, -1.76, 1.17, 0.95),
                (-1.9, 4.36, 0.63, 0.77),
                (1.31, -3.66, 0.51, 0.61),
            )
        ):
            px = cx + dx
            py = cy + dy * (1 if side == 0 else -1)
            yaw = i * 2.4 + side * 0.94
            instance(
                "rock_moss_set_01",
                originals["rock_moss_set_01"],
                [px, -0.94, py],
                [width, height, width],
                yaw / 2,
            )
            if i < 6:
                pine = i == 0
                plant = "pine_sapling_small" if pine else "shrub_03"
                size = (3.75 if side == 0 else 2.62) if pine else (2.18 + 1.1 * math.sin(yaw))
                instance(
                    plant,
                    originals[plant],
                    [px, -0.94 + height * 0.503 - 0.085, py],
                    [size] * 3,
                    (yaw + 0.32) / 2,
                )
    # 样点沿实际剖面的折线插值，避免草丛悬在水面上。
    for side in (-1, 1):
        limit = d / 2 + (2.95 if side < 0 else 0.0)
        for i in range(29):
            y = side * (limit + 0.5 + 0.5 * i)
            profile = bank_profile(x, d, y)
            for key, segment, size in (
                ("rock_moss_set_01", 1, rng.uniform(0.34, 0.74)),
                ("grass_medium_02", 2, rng.uniform(1.1, 2.45)),
                ("shrub_03", 3, rng.uniform(1.3, 3.65)),
                ("fern_02", 4, rng.uniform(0.84, 1.86)),
            ):
                if i > 8 and i % 2 and segment != 3:
                    continue
                a, z = profile[segment]
                b, h = profile[segment + 1]
                t = rng.uniform(0.08, 0.9)
                scale = [size] * 3
                if segment == 1:
                    scale[1] *= 0.72
                instance(
                    key,
                    originals[key],
                    [a + (b - a) * t, z + (h - z) * t - (0.12 if segment == 1 else 0.045), -y],
                    scale,
                    rng.random() * math.pi,
                )
            # 按坡面剖面成簇布置，不在坡上重复铺满同一种植物。
            if i < 23 and i % 3 != 1:
                for j, (key, size) in enumerate(
                    (
                        ("grass_medium_02", 2.7),
                        ("fern_02", 1.2),
                        ("rock_moss_set_01", 0.46),
                        ("shrub_03", 3.9),
                    )
                ):
                    segment = 2 + (i + j) % 4
                    a, z = profile[segment]
                    b, h = profile[segment + 1]
                    t = rng.uniform(0.1, 0.91)
                    size *= rng.uniform(0.58, 1.35)
                    sink = 0.19 if j == 2 else 0.08
                    instance(
                        key,
                        originals[key],
                        [a + (b - a) * t, z + (h - z) * t - sink, -y],
                        [size] * 3,
                        rng.random() * math.pi,
                    )
            if i in (6, 19):
                px, pz = profile[5]
                instance(
                    "pine_sapling_small",
                    originals["pine_sapling_small"],
                    [px, pz - 0.14, -y],
                    [4.7 + 0.4 * side + i * 0.08] * 3,
                    rng.random() * math.pi,
                )
    room["shore"].update(instances=counts, triangles=triangles)


def lookout(model, dest, room):
    """用同一场景拍摄栈桥。相机沿负 X，略微俯视。"""
    from studio import read_glb, write_glb

    scene, data = read_glb(model)
    camera = next(node for node in scene["nodes"] if node.get("camera") == 0)
    a, b = math.radians(84) / 2, math.radians(-9) / 2
    camera.update(
        translation=[-room["size"][0] / 2 - 1.65, 1.52, 0.51],
        rotation=[
            math.cos(a) * math.sin(b),
            math.sin(a) * math.cos(b),
            -math.sin(a) * math.sin(b),
            math.cos(a) * math.cos(b),
        ],
    )
    write_glb(dest, scene, data)
