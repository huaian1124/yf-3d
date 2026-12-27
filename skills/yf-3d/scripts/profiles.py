"""从直立单体的正、侧视轮廓生成可编辑的 Bob 椭圆放样。"""

import json

import numpy as np
from PIL import Image

from image3d import foreground_image
from planner import camera_lines, paint, require
from review import values
from studio import read_glb


def foreground(path):
    try:
        obj, method = foreground_image(path, None)
    except (OSError, Image.DecompressionBombError) as exc:
        raise SystemExit(f"无法读取轮廓图或分割模型，请核实 PNG/JPEG 和安装目录。{exc}") from exc
    obj.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
    box = obj.getchannel("A").point(lambda x: 255 if x >= 128 else 0).getbbox()
    require(box, "图片没有可用前景")
    return np.asarray(obj.crop(box)), method


def outline(path, asymmetric=False):
    rgba, method = foreground(path)
    mask = rgba[:, :, 3] >= 128
    h, w = mask.shape
    require(min(h, w) >= 48 and 0.1 < w / h < 6, "主体过小或过窄")
    left = mask.argmax(1)
    right = w - 1 - mask[:, ::-1].argmax(1)
    spans = right - left + 1
    # 抗锯齿和分割会在上下边缘留下稀疏残片，只允许各裁去最多两行。
    dense = np.flatnonzero(mask.sum(1) >= 0.95 * spans)
    require(len(dense) and dense[0] <= 2 and dense[-1] >= h - 3, "主体存在孔洞或边缘残缺")
    keep = slice(dense[0], dense[-1] + 1)
    rgba, mask, left, right, spans = (a[keep] for a in (rgba, mask, left, right, spans))
    require(
        mask.any(1).all() and spans.min() >= 3 and np.max(spans - mask.sum(1)) <= max(2, 0.015 * w),
        "主体存在断层、孔洞或分离区域，不能用实心放样",
    )
    require(
        asymmetric or np.max(abs(left + right + 1 - w)) <= max(4, 0.08 * w),
        "轮廓明显偏心，请使用无把手、竖直居中的正交视图",
    )
    return rgba[:, :, :3], left, right, method


def sample(view, angles, height):
    rgb, left, right, _ = view
    rows = np.rint(np.linspace(0, len(left) - 1, height)).astype(int)[:, None]
    x = (left[rows] + right[rows] + (right[rows] - left[rows] - 2) * angles) / 2
    return rgb[rows, np.rint(x).astype(int)]


def delight(pixels):
    """按横向亮度中位数估计缓变侧光，保留纵向分色和细节。"""
    from PIL import ImageFilter

    luma = np.asarray(Image.fromarray(pixels).convert("L"))
    columns = np.median(luma, axis=0)
    strip = Image.fromarray(columns.astype("uint8")[None, :])
    light = np.asarray(strip.filter(ImageFilter.GaussianBlur(max(1, len(columns) / 16))), float)
    gain = np.clip((np.median(light) + 8) / (light + 8), 0.65, 1.65)
    return np.clip(np.rint(pixels * gain[:, :, None]), 0, 255).astype("uint8")


def sections(z, edges):
    keep = sorted({0, len(z) - 1, *(int(np.argmax(edge)) for edge in edges)})
    while len(keep) < 128:
        err = np.maximum.reduce([abs(c - np.interp(z, z[keep], c[keep])) for c in edges])
        if err.max() < z[-1] / len(z) * 0.85:
            break
        keep = sorted(keep + [int(err.argmax())])
    return keep


def build_profile(
    front, side, width, aspect, work, texture, *, asymmetric=False, wall=None, handle=None, flatten=False,
    height_mm=None, depth_mm=None,
):
    views = [outline(front, asymmetric)]
    if side:
        views.append(outline(side, asymmetric))
    rgb = views[0][0]
    estimated_height = width * rgb.shape[0] / rgb.shape[1]
    height = estimated_height if height_mm is None else height_mm
    calibration = dict(
        width="provided",
        height="front_ratio" if height_mm is None else "provided",
        depth="provided" if depth_mm is not None else ("side_ratio" if side else "assumed"),
        side_shape="right_view" if side else "scaled_front",
        front_height_mm=round(estimated_height, 5),
        height_factor=round(height / estimated_height, 6),
    )
    if side:
        side_rgb = views[1][0]
        estimated_depth = height * side_rgb.shape[1] / side_rgb.shape[0]
        calibration["side_depth_mm"] = round(estimated_depth, 5)
    count = max(len(v[1]) for v in views)
    z = np.linspace(0, height, count)
    curves = []
    offsets = []
    for image, left, right, _ in views:
        spans = right - left + 1
        # 滤去像素台阶，但保留宽度突变的瓶口和底座。
        n = max(3, len(spans) // 80)
        kernel = np.hanning(2 * n + 3)[1:-1]
        avg = np.convolve(np.pad(spans, n, mode="edge"), kernel / kernel.sum(), mode="valid")
        smoothed = np.where(abs(avg - spans) < 2.5, avg, spans)
        radii = np.interp(z, np.linspace(0, height, len(left)), smoothed[::-1]) * height / (2 * len(left))
        target = width if not curves else (depth_mm if depth_mm is not None else estimated_depth)
        center = np.zeros_like(z)
        if asymmetric:
            mid = (left + right + 1 - image.shape[1]) / 2
            mid = np.convolve(np.pad(mid, n, mode="edge"), kernel / kernel.sum(), mode="valid")
            center = np.interp(z, np.linspace(0, height, len(left)), mid[::-1]) * height / len(left)
        lo, hi = (center - radii).min(), (center + radii).max()
        scale = target / (hi - lo)
        curves.append(radii * scale)
        offsets.append((center - (lo + hi) / 2) * scale)
    rx, ry = curves[0], curves[-1]
    cx, cy = offsets[0], offsets[1] if side else np.zeros_like(z)
    if not side and depth_mm is not None:
        ry = rx * (depth_mm / (2 * rx.max()))
    depth = (cy + ry).max() - (cy - ry).min()
    if side:
        calibration["depth_factor"] = round(float(depth / estimated_depth), 6)
    edges = [cx - rx, cx + rx, cy - ry, cy + ry]
    keep = sections(z, [-edges[0], edges[1], -edges[2], edges[3]])
    swatch = np.median(sample(views[0], np.array([0]), count)[:, 0], axis=0).astype(int)
    color = "#%02x%02x%02x" % tuple(swatch)
    lines = [
        "def ring(z,x,y,u,v) = [((u+x*cos(2*pi*i/96))/1000,(v+y*sin(2*pi*i/96))/1000,z/1000) for i in range(96)]"
    ]

    def ring(i, inset=0):
        return f"ring({z[i]:.6f},{rx[i] - inset:.6f},{ry[i] - inset:.6f},{cx[i]:.6f},{cy[i]:.6f})"

    names = []
    for j, i in enumerate(keep):
        names.append(f"section{j}")
        lines.append(f"{names[-1]} = {ring(i)}")
    if wall is not None:
        require(
            0 < wall < min(height * 0.45, rx.min() * 0.85, ry.min() * 0.85), "壁厚须为正，且不能封住内腔"
        )
        # 顶部水平连接内外壁，底部按实际底厚插值，避免内底悬空。
        for i in reversed(keep):
            if z[i] > wall + 1e-5:
                names.append(ring(i, wall))
        x, y, u, v = [np.interp(wall, z[keep], c[keep]) for c in (rx, ry, cx, cy)]
        names.append(f"ring({wall:.6f},{x - wall:.6f},{y - wall:.6f},{u:.6f},{v:.6f})")
    join = ""
    extent = 0
    if handle:
        sign = 1 if handle == "right" else -1
        a, b = np.interp([height * 0.22, height * 0.78], z[keep], rx[keep]) - wall * 0.45
        radius = min(width * 0.064, height * 0.064)
        extent = min(width * 0.36, height * 0.33)
        require(min(a, b) > radius and extent > radius * 2 and abs(a - b) < extent, "把手要求较直的杯身")
        lines.extend(
            [
                f"def grip(q) = ({sign}*({a:.6f}+({b - a:.6f})*q+{extent:.6f}*sin(pi*q))/1000,0,{height:.6f}*(0.5-0.28*cos(pi*q))/1000)",
                f"_grip = tube([grip(i/48) for i in range(49)],r={radius / 1000:.9f},segs=24)",
            ]
        )
        join = " | add(_grip)"
        extent += radius
    lines.append(f"body = loft([{','.join(names)}]){join} | smooth(angle=45) | mat({paint(color)})")
    xlo = -width / 2 - (extent if handle == "left" else 0)
    xhi = width / 2 + (extent if handle == "right" else 0)
    lines.extend(
        camera_lines([xlo / 1000, -depth / 2000, 0], [xhi / 1000, depth / 2000, height / 1000], aspect)
    )
    if texture:
        angle = np.linspace(-np.pi / 2, np.pi / 2, min(2048, 2 * rgb.shape[1]))
        pixels = sample(views[0], np.sin(angle), count)
        if side:
            blend = np.clip((abs(angle) - 0.55) / 0.55, 0, 1)[None, :, None]
            flank = sample(views[1], -np.cos(angle), count)
            pixels = np.rint(pixels * (1 - blend) + flank * blend).astype("uint8")
        if flatten:
            pixels = delight(pixels)
        Image.fromarray(pixels).save(work / "surface.png")
        (work / "surface.json").write_text(
            json.dumps({"body": {"projection": "profile", "base": "surface.png"}}), encoding="utf8"
        )
    meta = dict(
        size_mm=[round(float(v), 5) for v in (width, depth, height)],
        rings=len(keep),
        wall_mm=wall,
        handle=handle,
        delighted=flatten,
        center_travel_mm=[round(float(np.ptp(c[keep])), 4) for c in (cx, cy)],
        foreground=[v[3] for v in views],
        depth_assumed=not side and depth_mm is None,
        calibration=calibration,
        mirrored_color=texture,
    )
    return ("\n".join(lines) + "\n").encode(), meta, views


def validate_profile(model, meta, views, report):
    part = report["parts"]["body"]
    require(
        not report.get("warnings")
        and part["components"] == 1
        and part["genus"] == int(bool(meta["handle"])),
        "放样几何检查失败",
    )
    scene, data = read_glb(model)
    attr = scene["meshes"][0]["primitives"][0]["attributes"]
    xyz = np.array(list(values(scene, data, attr["POSITION"])))
    size = np.ptp(xyz, axis=0)[[0, 2, 1]] * 1000
    handle = meta["handle"]
    if handle:
        meta["overall_mm"] = size.round(5).tolist()
        require(size[0] > meta["size_mm"][0], "把手未伸出主体")
    start = int(bool(handle))
    require(np.allclose(size[start:], meta["size_mm"][start:], atol=0.001), "实际 GLB 尺寸异常")
    if handle:
        # 新增的把手不在原图中，杯身对称，用无把手侧的实际半径验证。
        xyz = xyz[xyz[:, 0] * (1 if handle == "right" else -1) < 0]
    # 内底有独立截面，做外形对照时只保留外环层。
    if meta["wall_mm"]:
        inner = np.isclose(xyz[:, 1] * 1000, meta["wall_mm"], atol=0.00001, rtol=0)
        if len(np.unique(xyz[:, 1])) > meta["rings"]:
            xyz = xyz[~inner]
    levels, row = np.unique(xyz[:, 1], return_inverse=True)
    meta["silhouette_iou"] = {}
    meta["edge_p95_mm"] = {}
    meta["glb_size_mm"] = size.round(5).tolist()
    for axis, name, view in zip((0, 2), ("front", "side"), views):
        rgb, left, right, _ = view
        h, w = rgb.shape[:2]
        lo, hi = np.full(len(levels), np.inf), np.full(len(levels), -np.inf)
        np.minimum.at(lo, row, xyz[:, axis])
        np.maximum.at(hi, row, xyz[:, axis])
        if handle and axis == 0:
            hi = np.maximum(-lo, hi)
            lo = -hi
        if axis == 2:
            lo, hi = -hi, -lo
        rows = np.linspace(levels[-1], levels[0], h)
        # 标定后水平、竖直方向的每像素毫米数可能不同。
        mm_per_px = meta["size_mm"][0 if axis == 0 else 1] / w
        lpx, rpx = [w / 2 + np.interp(rows, levels, bound) * 1000 / mm_per_px for bound in (lo, hi)]
        errors = np.concatenate((abs(lpx - left), abs(rpx - right - 1)))
        meta["edge_p95_mm"][name] = round(float(np.percentile(errors, 95) * mm_per_px), 5)
        overlap = np.maximum(0, np.minimum(rpx, right + 1) - np.maximum(lpx, left)).sum()
        iou = overlap / ((right - left + 1).sum() + (rpx - lpx).sum() - overlap)
        require(iou >= 0.9, f"{name} 轮廓重合度仅 {iou:.3f}，请核实视角与主体形状")
        meta["silhouette_iou"][name] = round(float(iou), 5)
    report["profile"] = meta


def extrude_mask(path, width, thickness, aspect):
    """保留一块板的外轮廓和全部可辨识的贯穿孔。"""
    try:
        import cv2
    except ImportError:
        raise SystemExit("平面挤出需要 opencv-python 或 opencv-python-headless")
    image, method = foreground(path)
    mask = (image[:, :, 3] >= 128).astype("uint8")
    h, w = mask.shape
    require(min(w, h) >= 48, "轮廓分辨率过低")
    contours, hierarchy = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    roots = [i for i, node in enumerate(hierarchy[0]) if node[3] < 0]
    require(len(roots) == 1 and len(contours) <= 129, "请提供单块连续板件，最多支持 128 个孔")
    loops = []
    round_holes = 0
    for i in [roots[0]] + [j for j in range(len(contours)) if j != roots[0]]:
        c = cv2.approxPolyDP(contours[i], 1.2, True)
        require(3 <= len(c) <= 1024 and cv2.contourArea(c) >= 9, "轮廓太复杂或孔过小，请换用清晰剪影")
        # 仅当整圈像素都距拟合圆不足一像素时细分圆孔，长孔和异形孔保留轮廓。
        p = contours[i][:, 0].astype(float)
        center = (p.min(0) + p.max(0)) / 2
        radius = np.linalg.norm(p - center, axis=1)
        median = np.median(radius)
        if loops and median >= 8 and abs(radius - median).max() < 0.9:
            t = np.arange(64) * np.pi / 32
            loops.append(center + (median - 0.5) * np.column_stack((np.cos(t), np.sin(t))))
            round_holes += 1
        else:
            loops.append(c[:, 0].astype(float))
    lo = loops[0].min(axis=0)
    span = np.ptp(loops[0], axis=0)
    height = width * span[1] / span[0]

    def points(loop):
        coords = (loop - lo) * width / span[0]
        return (
            "["
            + ",".join(f"({(x - width / 2) / 1000:.9f},{(height - y) / 1000:.9f})" for x, y in coords)
            + "]"
        )

    holes = ",".join(points(loop) for loop in loops[1:])
    color = "#%02x%02x%02x" % tuple(np.median(image[mask > 0, :3], axis=0).astype(int))
    half = thickness / 2000
    lines = [
        f"body = extrude2d({points(loops[0])},{-half:.9f},{half:.9f},holes=[{holes}]) | rot(90,0,0) | smooth(angle=50) | mat({paint(color)})"
    ]
    lines.extend(camera_lines([-width / 2000, -half, 0], [width / 2000, half, height / 1000], aspect))
    return ("\n".join(lines) + "\n").encode(), dict(
        size_mm=[width, thickness, float(height)],
        holes=len(loops) - 1,
        round_holes=round_holes,
        foreground=method,
    )
