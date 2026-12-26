"""从直立单体的正、侧视轮廓生成可编辑的 Bob 椭圆放样。"""

import json

import numpy as np
from PIL import Image

from image3d import foreground_image
from planner import camera_lines, paint, require
from review import values
from studio import read_glb


def outline(path):
    try:
        obj, method = foreground_image(path, None)
    except (OSError, Image.DecompressionBombError) as exc:
        raise SystemExit(f"无法读取轮廓图或分割模型，请核实 PNG/JPEG 和安装目录。{exc}") from exc
    obj.thumbnail((2048, 2048), Image.Resampling.LANCZOS)
    box = obj.getchannel("A").point(lambda x: 255 if x >= 128 else 0).getbbox()
    require(box, "图片没有可用前景")
    rgba = np.asarray(obj.crop(box))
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
        np.max(abs(left + right + 1 - w)) <= max(4, 0.08 * w),
        "轮廓明显偏心，请使用无把手、竖直居中的正交视图",
    )
    return rgba[:, :, :3], left, right, method


def sample(view, angles, height):
    rgb, left, right, _ = view
    rows = np.rint(np.linspace(0, len(left) - 1, height)).astype(int)[:, None]
    x = (left[rows] + right[rows] + (right[rows] - left[rows] - 2) * angles) / 2
    return rgb[rows, np.rint(x).astype(int)]


def build_profile(front, side, width, aspect, work, texture):
    views = [outline(front)]
    if side:
        views.append(outline(side))
    rgb = views[0][0]
    height = width * rgb.shape[0] / rgb.shape[1]
    count = max(len(v[1]) for v in views)
    z = np.linspace(0, height, count)
    curves = []
    for _, left, right, _ in views:
        spans = right - left + 1
        # 滤去像素台阶，但保留宽度突变的瓶口和底座。
        n = max(3, len(spans) // 80)
        kernel = np.hanning(2 * n + 3)[1:-1]
        avg = np.convolve(np.pad(spans, n, mode="edge"), kernel / kernel.sum(), mode="valid")
        smoothed = np.where(abs(avg - spans) < 2.5, avg, spans)
        radii = np.interp(z, np.linspace(0, height, len(left)), smoothed[::-1]) * height / (2 * len(left))
        target = width if not curves else height * views[1][0].shape[1] / len(left)
        curves.append(radii * (target / (2 * radii.max())))
    rx, ry = curves[0], curves[-1]
    depth = 2 * ry.max()
    # 在变化最大的地方添加截面，同时保留两个方向的极值。
    keep = sorted({0, count - 1, int(rx.argmax()), int(ry.argmax())})
    while len(keep) < 128:
        err = np.maximum.reduce([abs(curve - np.interp(z, z[keep], curve[keep])) for curve in curves])
        if err.max() < height / count * 0.85:
            break
        keep = sorted(keep + [int(err.argmax())])
    swatch = np.median(rgb[:, rgb.shape[1] // 2], axis=0).astype(int)
    color = "#%02x%02x%02x" % tuple(swatch)
    lines = ["def ring(z,x,y) = [(x*cos(2*pi*i/96)/1000,y*sin(2*pi*i/96)/1000,z/1000) for i in range(96)]"]
    for j, i in enumerate(keep):
        lines.append(f"section{j} = ring({z[i]:.6f},{rx[i]:.6f},{ry[i]:.6f})")
    names = ",".join(f"section{i}" for i in range(len(keep)))
    lines.append(f"body = loft([{names}]) | smooth(angle=60) | mat({paint(color)})")
    lines.extend(
        camera_lines([-width / 2000, -depth / 2000, 0], [width / 2000, depth / 2000, height / 1000], aspect)
    )
    if texture:
        angle = np.linspace(-np.pi / 2, np.pi / 2, min(2048, 2 * rgb.shape[1]))
        pixels = sample(views[0], np.sin(angle), count)
        if side:
            blend = np.clip((abs(angle) - 0.55) / 0.55, 0, 1)[None, :, None]
            flank = sample(views[1], -np.cos(angle), count)
            pixels = np.rint(pixels * (1 - blend) + flank * blend).astype("uint8")
        Image.fromarray(pixels).save(work / "surface.png")
        (work / "surface.json").write_text(
            json.dumps({"body": {"projection": "profile", "base": "surface.png"}}), encoding="utf8"
        )
    meta = dict(
        size_mm=[round(float(v), 5) for v in (width, depth, height)],
        rings=len(keep),
        foreground=[v[3] for v in views],
        depth_assumed=not side,
        mirrored_color=texture,
    )
    return ("\n".join(lines) + "\n").encode(), meta, views


def validate_profile(model, meta, views, report):
    part = report["parts"]["body"]
    require(
        not report.get("warnings") and part["components"] == 1 and part["genus"] == 0, "放样几何检查失败"
    )
    scene, data = read_glb(model)
    attr = scene["meshes"][0]["primitives"][0]["attributes"]
    xyz = np.array(list(values(scene, data, attr["POSITION"])))
    size = np.ptp(xyz, axis=0)[[0, 2, 1]] * 1000
    require(np.allclose(size, meta["size_mm"], atol=0.001), "实际 GLB 尺寸异常")
    levels, row = np.unique(xyz[:, 1], return_inverse=True)
    meta["silhouette_iou"] = {}
    for axis, name, view in zip((0, 2), ("front", "side"), views):
        rgb, left, right, _ = view
        h, w = rgb.shape[:2]
        radius = np.zeros(len(levels))
        np.maximum.at(radius, row, np.abs(xyz[:, axis]))
        # 对放样网格的实际水平环做正交投影，按原始图像每行的覆盖区间计算交并比。
        projected = np.interp(np.linspace(levels[-1], levels[0], h), levels, radius) * h / np.ptp(levels)
        overlap = np.maximum(
            0, np.minimum(w / 2 + projected, right + 1) - np.maximum(w / 2 - projected, left)
        ).sum()
        iou = overlap / ((right - left + 1).sum() + 2 * projected.sum() - overlap)
        require(iou >= 0.9, f"{name} 轮廓重合度仅 {iou:.3f}，请核实视角与主体形状")
        meta["silhouette_iou"][name] = round(float(iou), 5)
    report["profile"] = meta
