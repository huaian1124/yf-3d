"""把实拍器物转换成可编辑回转轮廓与外观贴图，检查静置物体的支撑。"""

import json
import re
from pathlib import Path

import numpy as np
from PIL import Image

from planner import number, require
from profiles import delight, outline, sample, sections


def photo_part(part, path, work, name):
    require("profile" not in part, "实拍输入不能同时给出手动轮廓")
    size = part.get("size")
    require(
        isinstance(size, list) and len(size) in (1, 2) and all(number(x) and x >= 1 for x in size),
        "实拍器物请给出直径或直径与高度，单位毫米",
    )
    view = outline(path)
    rgb, left, right, method = view
    h, w = rgb.shape[:2]
    spans = (right - left + 1).astype(float)
    # 正面拍摄时，上下端的椭圆弧会让口、足虚假收尖。只展平端部窄带。
    band = max(3, round(0.06 * h))
    spans[:band] = np.maximum.accumulate(spans[:band][::-1])[::-1]
    spans[-band:] = np.maximum.accumulate(spans[-band:])
    n = max(2, h // 95)
    smooth = np.hanning(2 * n + 3)[1:-1]
    diameter = np.convolve(np.pad(spans, n, mode="edge"), smooth / smooth.sum(), mode="valid")[::-1]
    z = np.linspace(0, h, h)
    keep = sections(z, [diameter / 2])
    approx = np.interp(z, z[keep], diameter[keep])[::-1]
    original = right - left + 1
    iou = np.minimum(approx, original).sum() / np.maximum(approx, original).sum()
    require(iou >= 0.90, "实拍轮廓拟合不足，请核实分割和视角")
    measured = size[0] * h / w
    part.update(
        shape="vessel",
        size=[size[0], size[1] if len(size) == 2 else round(measured, 5)],
        profile=[[round(float(z[i] / h), 7), round(float(diameter[i] / diameter.max()), 7)] for i in keep],
    )
    part.pop("image")
    suppress = part.pop("deglare", False)
    require(type(suppress) is bool, "deglare 必须为布尔值")
    angle = np.linspace(-np.pi / 2, np.pi / 2, min(2048, 2 * w))
    pixels = sample(view, 0.94 * np.sin(angle), h)
    # 对单色釉面才启用。按行识别明显亮斑，保护高度方向的渐变。
    fraction = 0
    if suppress:
        try:
            import cv2
        except ImportError:
            raise SystemExit("实拍高光修补需要 OpenCV，请安装 opencv-python-headless 或关闭 deglare")
        median = np.median(pixels, axis=1, keepdims=True)
        delta = (pixels - median).mean(axis=2)
        hot = (delta > 44).astype("uint8")
        radius = max(3, h // 55)
        mask = cv2.dilate(hot, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (radius * 2 + 1,) * 2))
        fraction = float(mask.mean())
        require(fraction < 0.25, "高光掩膜过大，请更换照片或关闭 deglare")
        if fraction:
            # 同一高度取邻近釉色的细节，亮斑处不参与估算。软边过渡保留原来未遮挡的纹理。
            valid = 1 - mask.astype(float)
            sigma = max(3, h / 27)
            weight = cv2.GaussianBlur(valid, (0, 0), sigma)[:, :, None]
            base = cv2.GaussianBlur(pixels * valid[:, :, None], (0, 0), sigma) / np.maximum(weight, 1e-6)
            detail = (pixels - cv2.GaussianBlur(pixels.astype(float), (0, 0), 2)) * valid[:, :, None]
            row, column = np.nonzero(mask)
            for shift in (1, -1, 2, -2):
                direction = np.where(column < pixels.shape[1] // 2, 1, -1)
                source = (column + direction * shift * pixels.shape[1] // 5) % pixels.shape[1]
                take = valid[row, source] > 0
                base[row[take], column[take]] += detail[row[take], source[take]]
                row, column = row[~take], column[~take]
            blend = np.minimum(1, cv2.GaussianBlur(mask.astype(float), (0, 0), radius) * 1.6)[:, :, None]
            pixels = np.clip(np.rint(pixels * (1 - blend) + base * blend), 0, 255).astype("uint8")
    pixels = delight(pixels)
    if suppress and fraction:
        # 降低亮斑所在处残余的低频色差，保留釉面颗粒。
        blurred = cv2.GaussianBlur(pixels.astype(float), (0, 0), max(3, h / 32))
        baseline = np.median(blurred, axis=1, keepdims=True)
        pixels = np.clip(pixels + 0.55 * (baseline - blurred), 0, 255).astype("uint8")
    color = np.median(pixels.reshape(-1, 3), axis=0).astype(int)
    part.setdefault("material", "#%02x%02x%02x" % tuple(color))
    Image.fromarray(pixels).save(work / f"surface-{name}.png")
    return dict(
        foreground=method,
        estimated_height_mm=round(measured, 3),
        height_supplied=len(size) == 2,
        width_iou=round(float(iou), 5),
        highlight_fraction=round(fraction, 5),
        mirrored_back=True,
    )


def prepare_scene(plan, root, work):
    info, maps, files = {}, {}, []
    for name, part in plan["parts"].items():
        require(isinstance(part, dict) and part.get("face", "top") == "top", "静物场景只支持顶部承托")
        if part.get("shape") != "photo":
            continue
        require(len(info) < 16 and re.fullmatch("[a-z][a-z0-9_]{0,47}", name), "实拍件名称无效或超过 16 件")
        raw = part.get("image")
        require(
            isinstance(raw, str)
            and not Path(raw).anchor
            and ":" not in raw
            and ".." not in Path(raw).parts,
            "需要计划目录内的相对图片路径",
        )
        path = (root / raw).resolve()
        require(
            path.is_relative_to(root)
            and path.is_file()
            and path.suffix.lower() in (".png", ".jpg", ".jpeg"),
            "未找到计划目录内的 PNG 或 JPEG",
        )
        info[name] = photo_part(part, path, work, name)
        files.append(work / f"surface-{name}.png")
        maps[name] = dict(projection="profile", base=files[-1].name)
    if maps:
        files.append(work / "surfaces.json")
        files[-1].write_text(json.dumps(maps, indent=2), encoding="utf8")
    return info, files


def support_check(bodies, parents, assembly):
    """按同一密度累加子树质量矩，检查重心投影到支撑凸包的有符号距离。"""
    mass = {}
    for name, body in bodies.items():
        mesh = body.to_mesh()
        a, b, c = np.asarray(mesh.vert_properties[:, :3], dtype=float)[mesh.tri_verts].transpose(1, 0, 2)
        v = np.einsum("ij,ij->i", a, np.cross(b, c)) / 6
        require(v.sum() > 0 and len(body.decompose()) == 1, name + " 需要一个连通、正体积的刚体")
        mass[name] = np.r_[v.sum(), (v[:, None] * (a + b + c)[:, :2]).sum(0) / 4]
    loads = {name: m.copy() for name, m in mass.items()}
    for name, m in mass.items():
        parent = parents[name]
        while parent:
            loads[parent] += m
            parent = parents[parent]
    contacts = {}
    for name, body in bodies.items():
        box = body.bounding_box()
        parent = parents[name]
        foot = body.slice(box[2] + min(0.001, (box[5] - box[2]) / 10))
        if parent:
            base = bodies[parent]
            bounds = base.bounding_box()
            foot = foot ^ base.slice(bounds[5] - min(0.001, (bounds[5] - bounds[2]) / 10))
        area = foot.area()
        center = loads[name][1:] / loads[name][0]
        margin = None
        if area > 1e-6:
            hull = foot.hull().to_polygons()[0]
            edge = np.roll(hull, -1, axis=0) - hull
            delta = center - hull
            margin = float(
                np.min((edge[:, 0] * delta[:, 1] - edge[:, 1] * delta[:, 0]) / np.linalg.norm(edge, axis=1))
            )
        contacts[name] = dict(
            on=parent,
            contact_mm2=round(area, 4),
            center_mm=center.round(4).tolist(),
            margin_mm=round(margin, 4) if margin is not None else None,
        )
        if margin is None or margin <= 0:
            assembly["issues"].append(dict(part=name, type="unsupported" if margin is None else "tipping"))
    assembly["supports"] = contacts
