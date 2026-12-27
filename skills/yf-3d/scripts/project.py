"""把多份毫米制计划组合为一份可独立重建的 Bob 工程。"""

from copy import deepcopy
import json
import math
from pathlib import Path
import re

from planner import (
    brief,
    camera_lines,
    check_parts,
    compile_plan,
    edit_plan,
    expand_layout,
    number,
    plan_input,
    require,
)
from studio import STUDIOS


def compose(path, edits, aspect, bob):
    try:
        project = json.loads(path.read_text("utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"工程 JSON 错误 {exc}")
    require(
        isinstance(project, dict)
        and {"models", "objects"} <= project.keys() <= {"models", "objects", "studio", "pbr"},
        "需要 models 和 objects",
    )
    if "pbr" in project:
        require(isinstance(project["pbr"],dict) and project["pbr"],"pbr 需要零件贴图配置")
    models, objects = project["models"], project["objects"]
    require(
        all(isinstance(v, dict) and 0 < len(v) <= 128 for v in (models, objects)), "需要 1–128 个模型和物件"
    )
    require(
        isinstance(project.get("studio", "industrial"), str)
        and project.get("studio", "industrial") in STUDIOS,
        "未知摄影棚",
    )
    for key, v in models.items():
        require(isinstance(v, dict), "模型需要计划、file 或 brief")
        if set(v) == {"file"}:
            f = v["file"]
            require(
                isinstance(f, str) and not Path(f).anchor and ":" not in f and ".." not in Path(f).parts,
                "仅允许工程内的相对路径",
            )
            src = (path.parent / f).resolve()
            require(
                src.is_relative_to(path.parent) and src.is_file() and src.suffix.lower() in (".txt", ".json"),
                "缺少本地模型计划 " + key,
            )
            models[key] = plan_input(src, [])[0]
        elif set(v) == {"brief"}:
            require(isinstance(v["brief"], str), "brief 需要文字")
            models[key] = brief(v["brief"])
        else:
            edit_plan(v, [])
    for key, obj in objects.items():
        require(
            re.fullmatch("[a-z][a-z0-9_]{0,31}", key) and "__" not in key and not key.endswith("_"),
            "物件名无效 " + key,
        )
        require(
            isinstance(obj, dict)
            and obj.keys() <= {"model", "xy_mm", "yaw", "scale", "on", "edits"}
            and isinstance(obj.get("model"), str)
            and obj["model"] in models,
            key + " 模型或字段无效",
        )
        require(
            isinstance(obj.get("edits", []), list) and all(isinstance(x, str) for x in obj.get("edits", [])),
            "edits 需要修改表达式列表",
        )
    for change in edits:
        key, _, expr = change.partition(".")
        field, sep, val = expr.partition("=")
        require(key in objects and sep, "修改须以物件名开头 " + change)
        if field in ("xy_mm", "yaw", "scale"):
            try:
                objects[key][field] = json.loads(val)
            except json.JSONDecodeError:
                raise SystemExit("位姿数值无效 " + change)
        else:
            objects[key].setdefault("edits", []).append(expr)

    specs, local, probe = {}, {}, ["smooth(36)"]
    for key, obj in objects.items():
        plan, changes = edit_plan(deepcopy(models[obj["model"]]), obj.get("edits", []))
        flat = expand_layout(plan)
        expr, bounds, repairs = compile_plan(flat, aspect, parts_only=True)
        require(len(specs) + len(expr) <= 512, "工程展开后至多 512 件")
        prefix = key + "__"
        for n, part in flat["parts"].items():
            name = prefix + n
            require(len(name) <= 64, "组合零件名称过长 " + name)
            specs[name] = dict(
                parent=prefix + part["parent"] if part.get("parent") else None,
                contacts=[prefix + x for x in part.get("contacts", [])],
            )
            probe.append(f"{name} = {expr[n]}")
        local[key] = (flat, expr, bounds, repairs, changes)
    measured = bob(("\n".join(probe) + "\n").encode(), path.parent)["parts"]
    pending = dict(objects)
    placed, instances = {}, {}
    lines = ["smooth(36)"]
    while pending:
        before = len(pending)
        for key, obj in list(pending.items()):
            prefix = key + "__"
            target = obj.get("on")
            x = y = z = rotation = 0
            factor = 1
            if target is not None:
                require(isinstance(target, str) and target.count(".") == 1, "on 需要物件名.零件名")
                parent, part = target.split(".")
                require(parent in objects and part in local[parent][0]["parts"], "支撑件不存在 " + target)
                require(local[parent][0]["parts"][part]["shape"] == "box", "支撑件需要水平盒体顶面")
                if parent in pending:
                    continue
                x, y, z = placed[parent + "__" + part]
                rotation = instances[parent]["yaw"]
                factor = instances[parent]["scale"]
            pos = obj.get("xy_mm", [0, 0])
            yaw, scale = obj.get("yaw", 0), obj.get("scale", 1)
            require(
                isinstance(pos, list)
                and len(pos) == 2
                and all(map(number, pos))
                and number(yaw)
                and number(scale)
                and 0.001 <= factor * scale <= 1000,
                key + " 位姿无效",
            )

            def turn(x, y, a):
                c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
                return c * x - s * y, s * x + c * y

            dx, dy = turn(*pos, rotation)
            x += dx * factor / 1000
            y += dy * factor / 1000
            yaw += rotation
            scale *= factor
            flat, expr, bounds, repairs, changes = local[key]
            parts = {n: measured[prefix + n] for n in expr}
            check_parts(bounds, {"parts": parts}, flat)
            floor = min(v["bbox_min"][2] for v in parts.values())
            shift = z - scale * floor
            instances[key] = dict(
                model=obj["model"],
                on=target,
                origin_mm=[round(v * 1000, 6) for v in (x, y, z)],
                yaw=yaw,
                scale=scale,
                parts=len(expr),
                repairs=repairs,
                edits=changes,
            )
            for n, value in expr.items():
                name = prefix + n
                p = parts[n]
                a, b = p["bbox_min"], p["bbox_max"]
                if target and abs(a[2] - floor) < 1e-7:
                    specs[name]["contacts"].append(parent + "__" + part)
                cx, cy = turn((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, yaw)
                placed[name] = (x + scale * cx, y + scale * cy, shift + scale * b[2])
                lines.append(
                    f"{name} = {value} | scale({scale:.12g}) | rot(0,0,{yaw:.12g}) | move({x:.12f},{y:.12f},{shift:.12f})"
                )
            del pending[key]
        require(len(pending) < before, "物件支撑关系存在环路")
    # 旋转后的实测边界用于相机，避免把外接盒的空角一起放大。
    actual = bob(("\n".join(lines) + "\n").encode(), path.parent)["parts"]
    lo = [min(p["bbox_min"][i] for p in actual.values()) for i in range(3)]
    hi = [max(p["bbox_max"][i] for p in actual.values()) for i in range(3)]
    lines.extend(camera_lines(lo, hi, aspect))
    return ("\n".join(lines) + "\n").encode(), project, instances, specs
