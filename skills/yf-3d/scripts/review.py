"""只用 Bob 导出的扁平网格和实际棚拍相机测量画面。"""

import math
import struct

from studio import glb_reader, read_glb, write_glb


def layout(scene, size, index):
    a = scene["accessors"][index]
    view = scene["bufferViews"][a["bufferView"]]
    code = {
        (5126, "VEC4"): "4f",
        (5126, "VEC3"): "3f",
        (5126, "VEC2"): "2f",
        (5121, "SCALAR"): "B",
        (5123, "SCALAR"): "H",
        (5125, "SCALAR"): "I",
    }.get((a["componentType"], a["type"]))
    if not code:
        raise SystemExit("不支持的 Bob 网格属性类型")
    fmt = struct.Struct("<" + code)
    if view.get("byteStride", fmt.size) != fmt.size or "sparse" in a:
        raise SystemExit("审图需要 Bob 连续缓冲区")
    offset = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    length = a["count"] * fmt.size
    if not (length >= 0 and 0 <= offset <= size - length and 0 <= a.get("byteOffset", 0) <= view["byteLength"] - length):
        raise SystemExit("网格数据超出缓冲区")
    return fmt, offset, length


def values(scene, data, index):
    fmt, offset, length = layout(scene, len(data), index)
    return fmt.iter_unpack(memoryview(data)[offset : offset + length])


def array_view(fmt, buffer):
    """按 GLB 的小端连续布局读取，避免逐顶点构造 Python 元组。"""
    import numpy as np

    code = fmt.format[-1]
    cols = fmt.size // struct.calcsize("<" + code)
    return np.frombuffer(buffer, dtype="<" + code).reshape(-1, cols)


def mesh_array(scene, data, index):
    fmt, offset, length = layout(scene, len(data), index)
    return array_view(fmt, memoryview(data)[offset:offset+length])


def center_tiles(uv):
    """按整件平移整数周期，保留平铺纹理相位和跨面连续性。"""
    uv -= ((uv.min(axis=0) + uv.max(axis=0)) * 0.5).round()


def file_uv(path):
    with path.open("rb") as f:
        scene, block = glb_reader(f)
        return uv_precision(scene, block)


def uv_precision(scene, data):
    """对 Bob 连续缓冲区的主 UV 模拟半精度存储，报告风险零件。"""
    result = dict(checked=0, max_error=0.0, risk=[])
    half = struct.Struct("<ee")
    size = scene["buffers"][0]["byteLength"] if callable(data) else len(data)
    np = None
    if size >= 1024 * 1024:
        try:
            import numpy as np
        except ImportError:
            pass
    for mesh in scene["meshes"]:
        worst = 0.0
        for prim in mesh["primitives"]:
            key = prim["attributes"].get("TEXCOORD_0")
            if key is None:
                continue
            result["checked"] += 1
            fmt, offset, length = layout(scene, size, key)
            raw = data(offset, length) if callable(data) else memoryview(data)[offset:offset+length]
            if fmt.format != "<2f":
                raise SystemExit("纹理坐标需要 VEC2")
            if np is not None and length:
                uv = array_view(fmt, raw)
                if not np.isfinite(uv).all() or abs(uv).max() > 65504:
                    raise SystemExit("UV 非有限或超出半精度范围 " + mesh.get("name", ""))
                worst = max(worst, float(abs(uv - uv.astype(np.float16)).max()))
                continue
            for u, v in fmt.iter_unpack(raw):
                if not (math.isfinite(u) and math.isfinite(v) and max(abs(u), abs(v)) <= 65504):
                    raise SystemExit("UV 非有限或超出半精度范围 " + mesh.get("name", ""))
                a, b = half.unpack(half.pack(u, v))
                worst = max(worst, abs(u - a), abs(v - b))
        result["max_error"] = max(result["max_error"], worst)
        if worst >= 0.001:
            result["risk"].append(mesh.get("name", ""))
    return result


def raster(zbuf, points, depth, ids, size):
    # 每三个像素采样一次，使用逆深度插值。极小零件需要人工复查。
    (x, y), (u, v), (m, n) = [(points[i][0] / 3, points[i][1] / 3) for i in ids]
    det = (v - n) * (x - m) + (m - u) * (y - n)
    if abs(det) < 1e-10:
        return
    a, b, c = [1 / depth[i] for i in ids]
    for j in range(max(0, int(min(y, v, n))), min(size[1] // 3, int(max(y, v, n)) + 1)):
        for i in range(max(0, int(min(x, u, m))), min(size[0] // 3, int(max(x, u, m)) + 1)):
            l = ((v - n) * (i + 0.5 - m) + (m - u) * (j + 0.5 - n)) / det
            r = ((n - y) * (i + 0.5 - m) + (x - m) * (j + 0.5 - n)) / det
            if min(l, r, 1 - l - r) >= -1e-8:
                zbuf[i, j] = max(zbuf.get((i, j), 0), l * a + r * b + (1 - l - r) * c)


def camera_axes(camera):
    x, y, z, w = camera["rotation"]
    right = (1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y))
    up = (2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x))
    back = (2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y))
    return right, up, back


def aim(source, target, names):
    """移动真实相机并调整视场角。保留地面、遮挡物及其他网格。"""
    import numpy as np

    scene, binary = read_glb(source)
    camera = next(node for node in scene["nodes"] if node.get("camera") == 0)
    axes = np.array(camera_axes(camera))
    lens = scene["cameras"][0]["perspective"]
    points = np.array(
        [
            p
            for node in scene["nodes"]
            if node.get("name") in names and "mesh" in node
            for prim in scene["meshes"][node["mesh"]]["primitives"]
            for p in values(scene, binary, prim["attributes"]["POSITION"])
        ]
    )
    if not len(points):
        raise SystemExit("特写对象没有顶点")
    view = points @ axes.T
    eye = axes @ np.array(camera["translation"])
    eye[:2] = ((view.max(axis=0) + view.min(axis=0)) / 2)[:2]
    distance = eye[2] - view[:, 2]
    if distance.min() <= lens["znear"]:
        raise SystemExit("特写对象穿过近裁剪面，请改用 --angle")
    xy = abs(view[:, :2] - eye[:2]) / distance[:, None]
    span = max(xy[:, 0].max() / lens["aspectRatio"], xy[:, 1].max())
    if not span > 0:
        raise SystemExit("特写对象没有可见宽度")
    lens["yfov"] = 2 * math.atan(span / 0.78)
    camera["translation"] = (axes.T @ eye).tolist()
    write_glb(target, scene, binary)
    return dict(position=camera["translation"], rotation=camera["rotation"], yfov=lens["yfov"])


def project(model, camera, size, focus=None, framed=None):
    from PIL import Image, ImageDraw

    scene, data = read_glb(model)
    eye = camera["translation"]
    right, up, back = camera_axes(camera)
    ex, ey, ez = (sum(e * t for e, t in zip(eye, axis)) for axis in (right, up, back))
    W, H = size
    v = math.tan(camera["yfov"] / 2)
    h = v * W / H
    mask = Image.new("L", (W, H))
    draw = ImageDraw.Draw(mask)
    low = [math.inf] * 3
    high = [-math.inf] * 3
    vertices = []
    selected, others = {}, {}
    for node in scene["nodes"]:
        if "mesh" not in node:
            continue
        if set(node) & {"matrix", "translation", "rotation", "scale", "children"}:
            raise SystemExit("投影审图仅支持 Bob 已烘焙变换的网格")
        chosen = node.get("name") in framed if framed else node.get("name") == focus
        for prim in scene["meshes"][node["mesh"]]["primitives"]:
            pixels = []
            depths = []
            for point in values(scene, data, prim["attributes"]["POSITION"]):
                a, b, c = (sum(q * t for q, t in zip(point, axis)) for axis in (right, up, back))
                vertices.append((a, b, c))
                for i, n in enumerate((a, b, c)):
                    low[i] = min(low[i], n)
                    high[i] = max(high[i], n)
                depth = ez - c
                if depth <= camera["znear"]:
                    return Image.new("L", (W, H)), {"issues": ["near_plane"]}, None
                depths.append(depth)
                u = (a - ex) / (depth * h)
                vpos = (b - ey) / (depth * v)
                pixels.append(((1 + u) * W / 2, (1 - vpos) * H / 2))
            indices = (
                (i for (i,) in values(scene, data, prim["indices"]))
                if "indices" in prim
                else iter(range(len(pixels)))
            )
            for i, j, k in zip(indices, indices, indices):
                if focus:
                    raster(selected if chosen else others, pixels, depths, (i, j, k), size)
                if not framed or chosen:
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
    stats = {"issues": issues, "box": box, "margin": round(margin, 4), "fill": round(fill, 4)}
    if focus:
        visible = sum(z >= others.get(pt, 0) - 1e-7 for pt, z in selected.items())
        stats.update(focus=focus, visible=round(visible / max(1, len(selected)), 4), samples=len(selected))
    return mask, stats, position


def detail(image, mask, stats):
    from PIL import ImageFilter, ImageChops, ImageStat

    gray = image.convert("L")
    border = ImageChops.subtract(mask, mask.filter(ImageFilter.MinFilter(3)))
    contrast = ImageChops.subtract(
        gray.filter(ImageFilter.MaxFilter(7)), gray.filter(ImageFilter.MinFilter(7))
    )
    hist = contrast.histogram(border)
    weak = sum(hist[:14]) / max(1, sum(hist))
    texture = ImageStat.Stat(
        ImageChops.difference(gray, gray.filter(ImageFilter.GaussianBlur(1))), mask
    ).mean[0]
    stats.update(weak_outline=round(weak, 4), detail=round(texture, 3), advisories=[])
    if weak > 0.36:
        stats["advisories"].append("weak_outline")
    if texture < 0.45:
        stats["advisories"].append("low_detail")
    if stats.get("visible", 1) < 0.55:
        stats["advisories"].append("occluded")


def score(stats):
    if stats["issues"] or stats.get("visible", 1) < 0.55:
        return None
    return round(
        100
        - 40 * stats["weak_outline"]
        - 20 * abs(stats["fill"] - 0.78)
        - 15 * (stats["white"] + stats["black"])
        - 20 * (1 - stats.get("visible", 1))
        - 5 * max(0, 1 - stats["detail"]),
        3,
    )


def review(model, png, focus=None, framed=None):
    from PIL import Image

    stage, _ = read_glb(png.with_suffix(".glb"))
    node = next(n for n in stage["nodes"] if n.get("camera") == 0)
    if "perspective" not in stage["cameras"][0] or not {"translation", "rotation"} <= node.keys():
        raise SystemExit("投影审图需要透视相机，请指定 --angle 采用自动取景")
    camera = {**node, **stage["cameras"][0]["perspective"]}
    with Image.open(png) as image:
        image.thumbnail((480, 480))
        mask, stats, position = project(model, camera, image.size, focus, framed)
        if mask.getbbox():
            detail(image, mask, stats)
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
