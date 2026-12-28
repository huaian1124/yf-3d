"""RTX 视频复用已构建网格，仅改变渲染副本中的相机和节点。"""

import copy
import hashlib
import json
import math
from pathlib import Path
import tempfile

from setup_rtx import CONFIG, RTX
from studio import STUDIOS, read_glb, stage, write_glb


def fingerprint(work, args, rig, exposure):
    studio = STUDIOS[args.studio]
    root = Path(CONFIG.read_text("utf8").strip())
    hdr = args.hdr or root / studio["hdr"]
    key = hashlib.sha256((work / "model.glb").read_bytes())
    key.update(hdr.read_bytes())
    key.update(
        json.dumps(
            ["rtx-2.2", RTX, studio, args.angle, args.env_rotation, args.no_floor, exposure, rig], sort_keys=True
        ).encode()
    )
    return key


def pose(shot, t, parts, rig):
    import numpy as np

    lo = np.min([p["bbox_min"] for p in parts.values()], axis=0)
    hi = np.max([p["bbox_max"] for p in parts.values()], axis=0)
    center = (lo + hi) / 2
    sweep = t * t * (3 - 2 * t)
    pulse = (1 - math.cos(math.tau * t)) / 2
    amount = {"explode": sweep, "assemble": 1 - sweep, "showcase": pulse}.get(shot, 0)
    spin = t if shot in ("showcase", "mechanism") else 0
    matrices = {}
    for name, p in parts.items():
        cfg = rig.get(name, {})
        mid = (np.array(p["bbox_min"]) + p["bbox_max"]) / 2
        pivot = np.array(cfg.get("pivot", mid))
        move = np.array(cfg.get("move", (mid - center) * 1.35))
        axis = np.array(cfg.get("axis", [0, 0, 1]), dtype=float)
        axis /= np.linalg.norm(axis)
        x, y, z = axis
        cross = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
        a = math.tau * cfg.get("turns", 0) * spin
        a += math.radians(cfg.get("swing_deg", 0)) * (1 - math.cos(math.tau * spin)) / 2
        rot = np.eye(3) + math.sin(a) * cross + (1 - math.cos(a)) * (cross @ cross)
        m = np.eye(4)
        m[:3, :3] = rot
        m[:3, 3] = pivot - rot @ pivot + move * amount
        matrices[name] = m
    return matrices, center, float(np.linalg.norm(hi - lo)), amount


def motion_bounds(parts, rig):
    """闭合与展开共用机位，避免开盖时越出画幅。"""
    from itertools import product
    try:
        import numpy as np
    except ImportError:
        raise SystemExit("关节运动取景需要 numpy")
    corners = {k: np.array(list(product(*zip(p["bbox_min"], p["bbox_max"])))) for k, p in parts.items()}
    lo = np.min([p["bbox_min"] for p in parts.values()], axis=0)
    hi = np.max([p["bbox_max"] for p in parts.values()], axis=0)
    for i in range(1, 33):
        matrices = pose("mechanism", i/32, parts, rig)[0]
        for name, mat in matrices.items():
            if name in rig:
                points = corners[name] @ mat[:3, :3].T + mat[:3, 3]
                lo = np.minimum(lo, points.min(axis=0))
                hi = np.maximum(hi, points.max(axis=0))
    return [lo.tolist(), hi.tolist()]


def frame_scene(template, parts, rig, args, t):
    import numpy as np

    scene = copy.deepcopy(template)
    if args.shot=="tour":
        track=args.tour
        frames=track["frames"]
        row=frames[round(t*len(frames))%len(frames)]
        cam=next(n for n in scene["nodes"] if n.get("camera")==0)
        cam.update(translation=row[:3], rotation=track["rotation"])
        scene["cameras"][0]["perspective"]["yfov"]=row[3]
        return scene
    matrices, center, span, amount = pose(args.shot, t, parts, rig)
    if args.shot == "mechanism" and getattr(args, "motion_bounds", None):
        lo, hi = np.array(args.motion_bounds)
        center, span = (lo + hi) / 2, np.linalg.norm(hi - lo)
    axes = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]])
    for node in scene["nodes"]:
        name = node.get("name")
        if name not in matrices or "mesh" not in node:
            continue
        node["matrix"] = (axes @ matrices[name] @ axes.T).T.ravel().tolist()
        if args.shot == "showcase" and "color" in rig.get(name, {}):
            color = rig[name]["color"]
            primitive = scene["meshes"][node["mesh"]]["primitives"][0]
            factors = scene["materials"][primitive["material"]]["pbrMetallicRoughness"]["baseColorFactor"]
            for i in range(3):
                c = int(color[1 + i * 2 : 3 + i * 2], 16) / 255
                linear = c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
                factors[i] += amount * (linear - factors[i])
    preset = STUDIOS[args.studio]
    yaw = math.radians(preset["yaw"] if args.angle is None else args.angle)
    pitch = math.radians(max(preset["pitch"], preset["fov"] / 2 + 6))
    smooth = t * t * (3 - 2 * t)
    zoom = 1
    if args.shot == "orbit":
        yaw += math.tau * t
    elif args.shot == "dive":
        pitch = math.radians(78) * (1 - smooth) + pitch * smooth
    elif args.shot in ("push", "pull"):
        zoom = 1.24 - 0.36 * (smooth if args.shot == "push" else 1 - smooth)
    elif args.shot == "showcase":
        yaw += 0.65 * amount
    cam = next(n for n in scene["nodes"] if n.get("camera") == 0)
    lens = scene["cameras"][0]["perspective"]
    fov = lens["yfov"] / 2
    distance = (
        span
        * 0.54
        * zoom
        * (1 + amount)
        / math.sin(min(fov, math.atan(math.tan(fov) * lens["aspectRatio"])))
    )
    cam["translation"] = (
        axes[:3, :3] @ center
        + distance
        * np.array([math.sin(yaw) * math.cos(pitch), math.sin(pitch), math.cos(yaw) * math.cos(pitch)])
    ).tolist()
    sy, cy = math.sin(yaw / 2), math.cos(yaw / 2)
    sp, cp = math.sin(pitch / 2), math.cos(pitch / 2)
    cam["rotation"] = [-cy * sp, sy * cp, sy * sp, cy * cp]
    return scene


def render_frames(work, args, parts, rig, exposure, missing, count, save, trace):
    from video import LOOPS
    base = work / "movie.glb"
    stage(
        work / "model.glb",
        base,
        list(parts.values()),
        STUDIOS[args.studio],
        args.video_size,
        args.angle or 0,
        not args.no_floor and args.shot not in ("assemble", "explode", "showcase"),
    )
    template, binary = read_glb(base)

    def frame(i):
        t = i / (count if args.shot in LOOPS else count - 1)
        scene = frame_scene(template, parts, rig, args, t)
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            png = Path(tmp) / "frame.png"
            write_glb(png.with_suffix(".glb"), scene, binary)
            info = trace(args, png, args.video_size, args.video_spp, exposure, None)
            save(i, png.read_bytes())
            return info["optix_gpu_ms"]

    # Windows 双进程压力测试出现设备丢失，视频帧固定串行提交。
    times = [frame(i) for i in missing]
    return dict(
        workers=1,
        traced=len(times),
        optix_gpu_ms=round(sum(times), 3),
        studio=args.studio,
        exposure=exposure,
    )


def check_path(bodies, args, parts, rig):
    """按实际帧号检查刚体相交。拆开后允许父子脱离。"""
    from assembly import inspect

    count = round(args.fps * args.seconds)
    samples = sorted({round(i * (count - 1) / 16) for i in range(17)})
    if args.shot == "mechanism" and any("swing_deg" in item for item in rig.values()):
        samples = list(range(count))
    issues = []
    for frame in samples:
        t = frame / (count if args.shot in ("mechanism", "showcase") else count - 1)
        matrices = pose(args.shot, t, parts, rig)[0]
        moved = {}
        for name, body in bodies.items():
            affine = matrices[name][:3].copy()
            affine[:, 3] *= 1000
            moved[name] = body.transform(affine)
        findings = inspect(moved, {}, args.tolerance)["issues"]
        if findings:
            issues.append(dict(frame=frame, issues=findings))
            if args.assembly == "strict":
                raise SystemExit("运动采样发现交叠 " + json.dumps(issues))
    return dict(samples=samples, collisions=issues)
