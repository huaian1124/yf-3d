"""只用 Bob 导出的扁平网格和实际棚拍相机测量画面。"""

import math
import struct

from studio import read_glb


def values(scene, data, index):
    a = scene["accessors"][index]
    view = scene["bufferViews"][a["bufferView"]]
    code = {5126: "3f", 5121: "B", 5123: "H", 5125: "I"}[a["componentType"]]
    fmt = struct.Struct("<" + code)
    if view.get("byteStride", fmt.size) != fmt.size or "sparse" in a:
        raise SystemExit("审图需要 Bob 连续缓冲区")
    offset = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    length = a["count"] * fmt.size
    if not (0 <= offset <= len(data) - length):
        raise SystemExit("网格数据超出缓冲区")
    return fmt.iter_unpack(memoryview(data)[offset : offset + length])


def project(model, camera, size):
    from PIL import Image, ImageDraw

    scene, data = read_glb(model)
    eye = camera["translation"]
    x, y, z, w = camera["rotation"]
    right = (1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y))
    up = (2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x))
    back = (2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y))
    ex, ey, ez = (sum(e * t for e, t in zip(eye, axis)) for axis in (right, up, back))
    W, H = size
    v = math.tan(camera["yfov"] / 2)
    h = v * W / H
    mask = Image.new("L", (W, H))
    draw = ImageDraw.Draw(mask)
    low = [math.inf] * 3
    high = [-math.inf] * 3
    vertices = []
    for node in scene["nodes"]:
        if "mesh" not in node:
            continue
        if set(node) & {"matrix", "translation", "rotation", "scale", "children"}:
            raise SystemExit("投影审图仅支持 Bob 已烘焙变换的网格")
        for prim in scene["meshes"][node["mesh"]]["primitives"]:
            pixels = []
            for point in values(scene, data, prim["attributes"]["POSITION"]):
                a, b, c = (sum(q * t for q, t in zip(point, axis)) for axis in (right, up, back))
                vertices.append((a, b, c))
                for i, n in enumerate((a, b, c)):
                    low[i] = min(low[i], n)
                    high[i] = max(high[i], n)
                depth = ez - c
                if depth <= camera["znear"]:
                    return Image.new("L", (W, H)), {"issues": ["near_plane"]}, None
                u = (a - ex) / (depth * h)
                vpos = (b - ey) / (depth * v)
                pixels.append(((1 + u) * W / 2, (1 - vpos) * H / 2))
            indices = (
                (i for (i,) in values(scene, data, prim["indices"]))
                if "indices" in prim
                else iter(range(len(pixels)))
            )
            for i, j, k in zip(indices, indices, indices):
                draw.polygon((pixels[i], pixels[j], pixels[k]), fill=255)
    # 保持镜头朝向，计算所有顶点能装入画幅 80% 区域的最近机位。
    a, b = ((low[i] + high[i]) / 2 for i in (0, 1))
    c = max(z + max(abs(x - a) / h, abs(y - b) / v) / 0.8 for x, y, z in vertices)
    c = max(c, high[2] + camera["znear"] * 1.2)
    position = [a * right[i] + b * up[i] + c * back[i] for i in range(3)]
    box = mask.getbbox()
    if not box:
        return mask, {"issues": ["offscreen"]}, position
    left, top, right_edge, bottom = box
    margin = min(left / W, top / H, 1 - right_edge / W, 1 - bottom / H)
    fill = max((right_edge - left) / W, (bottom - top) / H)
    issues = []
    if margin < 0.023:
        issues.append("edge")
    if fill < 0.55:
        issues.append("small")
    return (
        mask,
        {"issues": issues, "box": box, "margin": round(margin, 4), "fill": round(fill, 4)},
        position,
    )


def review(model, png):
    from PIL import Image

    stage, _ = read_glb(png.with_suffix(".glb"))
    node = next(n for n in stage["nodes"] if n.get("camera") == 0)
    if "perspective" not in stage["cameras"][0] or not {"translation", "rotation"} <= node.keys():
        raise SystemExit("投影审图需要透视相机，请指定 --angle 采用自动取景")
    camera = {**node, **stage["cameras"][0]["perspective"]}
    with Image.open(png) as image:
        image.thumbnail((480, 480))
        mask, stats, position = project(model, camera, image.size)
        if mask.getbbox():
            hist = image.convert("L").histogram(mask)
            total = sum(hist)
            mean = sum(i * n for i, n in enumerate(hist)) / total
            stats.update(
                mean=round(mean, 2),
                black=round(sum(hist[:4]) / total, 5),
                white=round(sum(hist[-3:]) / total, 5),
            )
            if mean < 38 or stats["black"] > 0.65:
                stats["issues"].append("dark")
            elif mean > 235 or stats["white"] > 0.72:
                stats["issues"].append("bright")
    return stats, position
