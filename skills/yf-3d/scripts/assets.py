"""将本地 OBJ/STL 的直立高度和落脚位置统一到 Bob 米制场景。"""

import hashlib
import json
from pathlib import Path
import re
import shutil

from planner import camera_lines, number, paint, require


def place_assets(source, work, aspect, bob):
    items = json.loads(source.read_text("utf-8-sig"))
    require(isinstance(items, dict) and 1 <= len(items) <= 128, "需要 1–128 组静态资产")
    files = {}
    parts = {}
    records = {}
    for name, spec in items.items():
        require(
            re.fullmatch("[a-z][a-z0-9_]{0,47}", name) and name not in ("a", "t", "pi", "frame", "frames"),
            "资产名请用小写英文开头的短标识",
        )
        require(
            isinstance(spec, dict)
            and set(spec)
            <= {"file", "height_mm", "at_mm", "yaw", "up", "material", "source", "license", "contacts"},
            name + " 资产字段错误",
        )
        file = spec.get("file")
        require(
            isinstance(file, str)
            and not Path(file).anchor
            and ":" not in file
            and ".." not in Path(file).parts,
            "请提供清单目录中的相对路径",
        )
        path = (source.parent / file).resolve()
        suffix = path.suffix.lower()
        require(
            path.is_relative_to(source.parent) and suffix in (".obj", ".stl") and path.is_file(),
            "需要清单目录内的 OBJ 或 STL",
        )
        height = spec.get("height_mm")
        at = spec.get("at_mm", [0, 0, 0])
        up, yaw = spec.get("up", "z"), spec.get("yaw", 0)
        require(
            number(height)
            and height >= 1
            and isinstance(at, list)
            and len(at) == 3
            and all(map(number, at))
            and up in ("z", "y")
            and number(yaw),
            name + " 高度、坐标、朝向或角度无效",
        )
        require(
            all(isinstance(spec.get(k, ""), str) for k in ("source", "license")), name + " 来源和许可需为文字"
        )
        contacts = spec.get("contacts", [])
        require(
            isinstance(contacts, list)
            and all(isinstance(c, str) and c in items and c != name for c in contacts),
            name + " 接触件名称无效",
        )
        material = paint(spec.get("material", "matte"))
        if path not in files:
            copy = work / f"asset{len(files):03}{suffix}"
            shutil.copyfile(path, copy)
            files[path] = copy, hashlib.sha256(copy.read_bytes()).hexdigest()
        copy, digest = files[path]
        spec["file"] = copy.name
        parts[name] = f'load("{copy.name}",yup={str(up == "y").lower()}) | rot(0,0,{yaw})'
        records[name] = dict(
            height_mm=height,
            contacts=contacts,
            at_mm=at,
            source=spec.get("source"),
            license=spec.get("license"),
            sha256=digest,
        )
        parts[name] += f" | mat({material})"
    probe = bob("\n".join(f"{n} = {expr}" for n, expr in parts.items()).encode(), work)["parts"]
    lines = []
    low, high = [], []
    for name, expr in parts.items():
        body = probe[name]
        lo, hi = body["bbox_min"], body["bbox_max"]
        require(
            body["watertight"] and body["volume"] > 0 and hi[2] > lo[2],
            name + " 需要封闭且有高度的正体积模型",
        )
        rec = records[name]
        scale = rec["height_mm"] / 1000 / (hi[2] - lo[2])
        center = [(a + b) / 2 for a, b in zip(lo, hi)]
        center[2] = lo[2]
        delta = [x / 1000 - c * scale for x, c in zip(rec["at_mm"], center)]
        low.append([x * scale + d for x, d in zip(lo, delta)])
        high.append([x * scale + d for x, d in zip(hi, delta)])
        move = ",".join(f"{x:.12f}" for x in delta)
        lines.append(f"{name} = {expr} | scale({scale:.14g}) | move({move})")
        rec.update(scale=scale, triangles=body["tris"])
    lines.extend(camera_lines(list(map(min, zip(*low))), list(map(max, zip(*high))), aspect))
    manifest = work / "assets.json"
    manifest.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf8")
    return ("\n".join(lines) + "\n").encode(), records, [*(copy for copy, _ in files.values()), manifest]


def check_assets(records, report):
    require(records.keys() == report["parts"].keys(), "交付资产数量或名称不一致")
    for name, rec in records.items():
        p = report["parts"][name]
        lo, hi = p["bbox_min"], p["bbox_max"]
        target = [*rec["at_mm"], rec["height_mm"]]
        actual = [(lo[i] + hi[i]) * 500 for i in (0, 1)] + [lo[2] * 1000, (hi[2] - lo[2]) * 1000]
        require(
            max(abs(a - b) for a, b in zip(actual, target)) < 0.01, name + " 高度或接地位置偏差超出 0.01 毫米"
        )
        rec["measured_mm"] = [round(x, 5) for x in actual]
    report["assets"] = records
