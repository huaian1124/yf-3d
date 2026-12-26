"""在本地比较图文语义、轮廓与色彩。分数只用于同任务排序。"""

import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from image3d import foreground_image, session
from setup_tripo import verify
from setup_vision import CONFIG, FILES

LABELS = {
    "音箱": "a desktop loudspeaker with circular speaker drivers",
    "台灯": "a table lamp with a lampshade and a stand",
    "香水瓶": "a perfume bottle",
    "相机": "a camera with a lens",
    "无线耳机": "a pair of wireless earbuds and charging case",
    "智能手表": "a smartwatch with a wrist strap",
    "PCB": "a printed circuit board with chips and gold contacts",
    "电源模块": "a power supply module with capacitors and a copper inductor",
    "开发板": "a microcontroller development board with pin headers",
    "齿轮箱": "two meshing metal gears in a gearbox",
    "电机": "an electric stepper motor with a shaft",
    "机械支架": "an L shaped metal mounting bracket with bolt holes",
}
OTHER = [
    "a person or animal",
    "a landscape with trees and buildings",
    "a car or truck",
    "food and drink",
    "a chair or a sofa",
    "a plant in a pot",
    "a sheet of text",
]


def unit(v):
    norm = np.linalg.norm(v)
    if not np.isfinite(norm) or norm < 1e-8:
        raise SystemExit("图文模型未返回有效特征")
    return v / norm


def rgb_profile(img):
    pixels = np.asarray(img)
    sample = pixels[pixels[:, :, 3] > 127, :3].astype(float)
    if len(sample) < 100:
        raise SystemExit("前景像素不足，请提供清晰的单物体参考图")
    hue = np.ptp(sample, axis=1)
    vivid = sample[(hue > 45) & (sample.max(axis=1) > 80)]
    swatch = vivid if len(vivid) > 0.07 * len(sample) else sample
    # 用主色簇中值，避免灯泡黄光和绿色灯罩混成灰色。
    groups = (swatch // 48).astype(int)
    labels = groups @ np.array([36, 6, 1])
    rgb = np.median(swatch[labels == np.bincount(labels).argmax()], axis=0).round().astype(int)
    # 分位数保留明暗分布，比全图均值更不易受背景左右。
    return "#%02x%02x%02x" % tuple(rgb), np.percentile(sample, [10, 30, 50, 70, 90], axis=0)


class Vision:
    def __init__(self, root=None):
        self.templates = {}
        if root is None and not CONFIG.is_file():
            raise SystemExit("请先运行 scripts/setup_vision.py 安装本地视觉模型")
        self.root = root or Path(CONFIG.read_text("utf8").strip())
        for file, (_, digest) in FILES.items():
            if not (self.root / file).is_file():
                raise SystemExit(f"缺少 {file}，请重新运行 setup_vision.py")
            verify(self.root / file, digest)
        if root is None:
            bank = self.root / "templates.npz"
            if not bank.is_file():
                raise SystemExit("模板索引缺失，请重新运行 setup_vision.py")
            with np.load(bank, allow_pickle=False) as index:
                self.templates = dict(index)
            if set(self.templates) != set(LABELS) or any(
                x.shape != (2, 512) or not np.isfinite(x).all() for x in self.templates.values()
            ):
                raise SystemExit("模板索引无效")
        sys.path.append(str(self.root / "libs"))
        from tokenizers import Tokenizer

        self.encoder = session(self.root / "vision_model_quantized.onnx")
        text = session(self.root / "text_model_quantized.onnx")
        tokenizer = Tokenizer.from_file(str(self.root / "tokenizer.json"))
        self.labels = {}
        for key, label in list(LABELS.items()) + [(x, x) for x in OTHER]:
            ids = np.array([tokenizer.encode("a product photo of " + label).ids], dtype=np.int64)
            self.labels[key] = unit(text.run(["text_embeds"], {"input_ids": ids})[0][0])
        self.preprocessing = json.loads((self.root / "preprocessor_config.json").read_bytes())

    def image(self, path, model=None):
        obj = None
        if model:
            from review import project
            from studio import read_glb

            sibling = path.with_suffix(".glb")
            scene, _ = read_glb(sibling if sibling.is_file() else model)
            node = next((n for n in scene["nodes"] if n.get("camera") == 0), None)
            if (
                node
                and "rotation" in node
                and "translation" in node
                and "perspective" in scene["cameras"][0]
            ):
                with Image.open(path) as im:
                    im.thumbnail((640, 640))
                    mask, _, _ = project(model, {**node, **scene["cameras"][0]["perspective"]}, im.size)
                    if mask.getbbox():
                        im = im.convert("RGBA")
                        im.putalpha(mask)
                        obj = im.crop(mask.getbbox())
                        method = "projection"
        if obj is None:
            obj, method = foreground_image(path, self.root)
        aspect = obj.height / obj.width
        if obj.width * obj.height < 256 or not 0.08 < aspect < 12:
            raise SystemExit("参考图主体过小或过窄")
        obj = obj.resize(
            (max(1, round(200 / max(1, aspect))), max(1, round(200 * min(1, aspect)))),
            Image.Resampling.LANCZOS,
        )
        aligned = Image.new("RGBA", (224, 224))
        aligned.paste(obj, ((224 - obj.width) // 2, (224 - obj.height) // 2))
        flat = Image.new("RGB", aligned.size, (128, 128, 128))
        flat.paste(aligned, mask=aligned.getchannel("A"))
        px = np.asarray(flat, dtype=np.float32) / 255
        px = (px - self.preprocessing["image_mean"]) / self.preprocessing["image_std"]
        vec = unit(
            self.encoder.run(
                ["image_embeds"], {"pixel_values": px.transpose(2, 0, 1)[None].astype("float32")}
            )[0][0]
        )
        colors, profile = rgb_profile(aligned)
        mask = np.asarray(aligned.getchannel("A")) > 127
        if np.std(np.asarray(flat)[mask]) < 1:
            raise SystemExit("参考图前景缺少可用细节")
        ranking = sorted(
            ((k, round(float(v @ vec), 5)) for k, v in self.labels.items()), key=lambda x: -x[1]
        )
        matches = []
        for label, views in self.templates.items():
            shape = float(max(views @ vec))
            text = float(self.labels[label] @ vec)
            matches.append(
                dict(
                    product=label,
                    score=round(0.7 * shape + 0.3 * text, 5),
                    exemplar=round(shape, 5),
                    text=round(text, 5),
                )
            )
        matches.sort(key=lambda row: -row["score"])
        return dict(
            vector=vec,
            mask=mask,
            profile=profile,
            summary=dict(
                swatch=colors,
                aspect=round(aspect, 4),
                foreground=method,
                text_top=ranking[:3],
                matches=matches[:3],
            ),
        )

    def compare(self, item, product, reference):
        result = dict(item["summary"])
        if product:
            result["text_cosine"] = round(float(self.labels[product] @ item["vector"]), 5)
        if reference:
            a, b = reference["mask"], item["mask"]
            result.update(
                image_cosine=round(float(reference["vector"] @ item["vector"]), 5),
                silhouette_iou=round(float((a & b).sum() / (a | b).sum()), 5),
                color_error=round(float(np.mean(abs(reference["profile"] - item["profile"])) / 255), 5),
            )
        return result


def identify(reference):
    summary = reference["summary"]
    first, second = summary["matches"][:2]
    label, score = summary["text_top"][0]
    if (
        first["exemplar"] < 0.84
        or first["score"] - second["score"] < 0.02
        or (label in OTHER and score > first["text"] + 0.05)
    ):
        raise SystemExit(
            "类别不确定，请改用中文 .txt 指定产品并加 --reference。候选 " + str(summary["matches"])
        )
    return first["product"]


def make_index(root):
    """根据本机 Bob 默认产品渲染中性背景样图，独立于用户参考图。"""
    import tempfile
    from render import bob
    from planner import brief, compile_plan

    judge = Vision(root)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        folder = Path(tmp)
        vectors = {}
        for i, key in enumerate(LABELS):
            source = compile_plan(brief(key), 4 / 3)[0].replace(b"24+360*frame/frames", b"-24+48*frame")
            if b"-24+48*frame" not in source:
                raise SystemExit("未找到模板环绕相机，请检查视角")
            dest = folder / f"{i}.png"
            bob(
                source + b"render(transparent=true)\n",
                folder,
                "--frames",
                "2",
                "--spp",
                "6",
                "--size",
                "320x240",
                "--render",
                dest,
            )
            views = sorted(folder.glob(f"{i}_*.png"))
            if len(views) != 2:
                raise SystemExit("Bob 未生成双视角样图")
            vectors[key] = np.stack([judge.image(v)["vector"] for v in views])
            print(key, flush=True)
        np.savez(folder / "templates.npz", **vectors)
        (folder / "templates.npz").replace(root / "templates.npz")
