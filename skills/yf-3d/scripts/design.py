"""用已验证的零件计划生成三版 Bob 小样，记录每次改动和选择依据。"""

import copy
import json

from planner import brief, check_parts, compile_plan, parse_brief
from setup_vision import REV
from vision import Vision, identify

PRIMARY = {
    "音箱": "body",
    "台灯": "shade",
    "香水瓶": "bottle",
    "相机": "body",
    "无线耳机": "case_body",
    "智能手表": "strap0",
    "电机": "body",
    "机械支架": "foot",
    "齿轮箱": "plate",
    "PCB": "board",
    "电源模块": "board",
    "开发板": "board",
}


def variant(seed, fields, history, ref):
    step = len(history)
    base = history[0]
    plan = copy.deepcopy(seed)
    product = fields["product"]
    parts = plan["parts"]
    key = PRIMARY[product]
    primary = parts[key]["material"]
    if ref:
        target = ref["summary"]
        ratio = target["aspect"] / base["aspect"]
        color = target["swatch"]
        if step == 2:
            # 第二轮按上轮的比例和颜色残差回调，避免累积改变基准宽度。
            last = history[-1]
            ratio *= max(0.85, min(1.18, target["aspect"] / last["aspect"]))
            channels = []
            for i in (1, 3, 5):
                desired = int(color[i : i + 2], 16)
                residual = desired - int(last["swatch"][i : i + 2], 16)
                channels.append(max(0, min(255, desired + max(-36, min(36, residual)))))
            color = "#%02x%02x%02x" % tuple(channels)
    else:
        ratio = (0.86, 1.16)[step - 1]
        color = ("#184d54", "#b35332")[step - 1]
    if "color" not in fields:
        for part in parts.values():
            if part["material"] == primary:
                part["material"] = color
    # 只调整外观尺寸，不改齿距、孔位、板件、硬件接口和指定宽度。
    if product == "台灯":
        h = parts["stem"]["size"]
        h[1] = round(h[1] * max(0.48, min(1.7, 1 + 2.3 * (ratio - 1))), 5)
    elif product in ("相机", "音箱", "香水瓶"):
        scale = max(0.93, min(1.32, ratio))
        for name in ["body", "panel"] if product == "音箱" else [key]:
            part = parts[name]
            part["size"][2] = round(part["size"][2] * scale, 5)
    if not ref or step == 2 or "color" in fields:
        palette = (
            {
                "gold": "titanium",
                "steel": "aluminum",
                "abs": "#d5c4ab",
                "matte": "#253539",
                "titanium": "steel",
                "aluminum": "titanium",
            },
            {"steel": "gold", "titanium": "gold", "aluminum": "anodized", "matte": "#342326"},
        )[step - 1]
        for part in parts.values():
            part["material"] = palette.get(part["material"], part["material"])
    return plan


def assess(metrics):
    text = metrics["text_cosine"]
    if "image_cosine" in metrics:
        value = (
            0.45 * metrics["image_cosine"]
            + 0.35 * metrics["silhouette_iou"]
            + 0.15 * (1 - metrics["color_error"])
            + 0.05 * text
        )
    else:
        value = text
    return round(float(value), 6)


def choose(work, bob, judge, ref, fields, plan, aspect, args):
    rows = []
    accepted = []
    for i in range(3):
        option = plan if not i else variant(plan, fields, rows, ref)
        label = f"design-{i + 1}"
        src, boxes, fixes = compile_plan(option, aspect)
        png = work / (label + ".png")
        mesh = work / (label + ".glb")
        result = bob(
            src + b"render(transparent=true)\n",
            work,
            "--scene",
            "--out",
            mesh,
            "--render",
            png,
            "--size",
            "400x300",
            "--spp",
            "8",
        )
        check_parts(boxes, result, option)
        verified = all(p["watertight"] and p["volume"] > 0 for p in result["parts"].values())
        issues = []
        if args.assembly:
            from assembly import inspect, solids

            parents = {n: p.get("parent") for n, p in option["parts"].items()}
            issues = inspect(solids(mesh), parents, args.tolerance)["issues"]
        metrics = judge.compare(judge.image(png), fields["product"], ref)
        changes = {
            n: {k: v for k, v in p.items() if v != plan["parts"][n].get(k)}
            for n, p in option["parts"].items()
            if p != plan["parts"][n]
        }
        row = dict(
            name=label,
            changes=changes,
            repairs=fixes,
            closed=verified,
            intersections=issues,
            warnings=result.get("warnings", []),
            score=assess(metrics),
            **metrics,
        )
        rows.append(row)
        (work / (label + ".json")).write_text(
            json.dumps(option, ensure_ascii=False, indent=2), encoding="utf8"
        )
        if verified and not row["warnings"] and not issues:
            accepted.append((row, option))
    if not accepted:
        raise SystemExit("三版均未通过几何检查 " + json.dumps(rows, ensure_ascii=False))
    winner, plan = max(accepted, key=lambda pair: pair[0]["score"])
    return plan, rows, winner["name"]


def prepare(args, photo, work, bob):
    judge = Vision()
    ref = judge.image(args.source if photo else args.reference) if photo or args.reference else None
    fields = {}
    plan = None
    if photo:
        name = identify(ref)
        text = f"{name}宽{args.width_mm:.6f}mm"
    elif args.source.suffix.lower() == ".txt":
        text = args.source.read_text("utf-8-sig")
    else:
        text = None
    if text is not None:
        fields = parse_brief(text)
        if args.design:
            plan = brief(text)
    info = dict(
        model="CLIP ViT-B/32",
        revision=REV,
        request=fields,
        reference=ref["summary"] if ref else None,
        advisories=[],
    )
    if ref and fields:
        try:
            inferred = identify(ref)
        except SystemExit:
            info["advisories"].append("reference_uncertain")
        else:
            if inferred != fields["product"]:
                info["advisories"].append("category_conflict")
                if args.design:
                    raise SystemExit(
                        f"参考图更接近{inferred}，文字指定{fields['product']}。请核对，或去掉 --design 只做对照。"
                    )
    if plan:
        plan, info["options"], info["winner"] = choose(
            work, bob, judge, ref, fields, plan, args.size[0] / args.size[1], args
        )
    return plan, judge, ref, info


def finish(work, report, judge, ref, info):
    files = []
    product = info["request"].get("product")
    lines = [
        "# 设计复核",
        "",
        "图像与文本使用本地 CLIP。相似度只供同任务比较，不能证明尺寸与背面正确。",
        "",
    ]
    if info["reference"]:
        lines.extend(
            ["参考图候选类别  " + "、".join(x["product"] for x in info["reference"]["matches"]), ""]
        )
    if "options" in info:
        reason = (
            "按图像相似度 45%、轮廓 35%、颜色接近度 15% 与品类文本 5% 综合排序"
            if ref
            else "按小样与目标品类的文本相似度排序，分数接近时请按造型偏好选用"
        )
        lines.extend(
            ["## 参数方案", "", f"通过几何检查的方案中，{reason}。选中 **{info['winner']}**。", ""]
        )
        base = json.loads((work / "design-1.json").read_bytes())["parts"]
        for option in info["options"]:
            label = option["name"]
            files.extend([work / (label + ".png"), work / (label + ".json")])
            lines.extend(
                [
                    f"### [{label}]({label}.json) · {option['score']:.4f}",
                    f"![小样]({label}.png)",
                    "",
                ]
            )
            changes = option["changes"]
            materials = set()
            for part, delta in changes.items():
                if "size" in delta:
                    lines.append(
                        f"- {part} 高度由 {base[part]['size'][-1]:g} 变为 {delta['size'][-1]:g} 毫米"
                    )
                if "material" in delta:
                    materials.add(f"{base[part]['material']} → {delta['material']}")
            if materials:
                lines.append("- 材质改动 " + "、".join(sorted(materials)))
            if not changes:
                lines.append("- 基线方案" if label == "design-1" else "- 与基线相同")
            if not option["closed"] or option["warnings"] or option["intersections"]:
                lines.append("- 未入选，几何或装配检查有异常，详见 report.json")
            lines.append("")
            lines.append(
                f"文本余弦 {option['text_cosine']:.3f}，几何封闭 {option['closed']}，Bob 警告 {len(option['warnings'])} 条"
            )
            if ref:
                lines.append(
                    f"图像余弦 {option['image_cosine']:.3f}，轮廓 IoU {option['silhouette_iou']:.3f}，颜色误差 {option['color_error']:.3f}"
                )
            lines.append("")
    info["final"] = []
    lines += ["## 成片复核", ""]
    for entry in report["images"]:
        name = entry["file"]
        try:
            metrics = judge.compare(judge.image(work / name, work / "model.glb"), product, ref)
        except SystemExit as err:
            info["advisories"].append("segmentation_failed")
            metrics = {"error": str(err)}
        info["final"].append(dict(file=name, **metrics))
        lines.append(f"![成片]({name})")
        if "error" in metrics:
            lines.append(metrics["error"])
        else:
            if product:
                lines.append(f"品类文本余弦 {metrics['text_cosine']:.3f}")
                if metrics["matches"][0]["product"] != product:
                    info["advisories"].append("check_product")
            if ref:
                lines.append(
                    f"图像余弦 {metrics['image_cosine']:.3f}，对齐轮廓 IoU {metrics['silhouette_iou']:.3f}，颜色误差 {metrics['color_error']:.3f}"
                )
                if metrics["silhouette_iou"] < 0.60:
                    info["advisories"].append("check_silhouette")
                if metrics["color_error"] > 0.20:
                    info["advisories"].append("check_color")
        lines.append("")
    notes = {
        "reference_uncertain": "参考图类别不明确，沿用文字要求",
        "category_conflict": "参考图与文字品类冲突",
        "check_product": "复查成片品类",
        "check_silhouette": "复查轮廓或视角",
        "check_color": "复查颜色或光照",
        "segmentation_failed": "分割失败，需人工检查",
    }
    info["advisories"] = sorted(set(info["advisories"]))
    lines.extend(
        ["## 待复查", "", *[notes[k] for k in info["advisories"]], "核对材质、尺度、遮挡、背面和真实装配。"]
    )
    report["vision"] = info
    (work / "review.md").write_text("\n".join(lines) + "\n", encoding="utf8")
    return files + [work / "review.md"]
