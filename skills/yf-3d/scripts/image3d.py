"""隔离运行 TripoSR，生成顶点色代理和 Bob 可复用的网格。"""

import json
import os
from pathlib import Path
import sys


def session(path):
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = 4
    return ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


def foreground_image(source, src):
    import numpy as np
    from PIL import Image, ImageOps

    with Image.open(source) as im:
        if im.format not in ("PNG", "JPEG") or im.width * im.height > 24000000:
            raise SystemExit("需要不超过 2400 万像素的 PNG 或 JPEG")
        rgba = ImageOps.exif_transpose(im).convert("RGBA")
        foreground = "alpha"
        if rgba.getchannel("A").getextrema() == (255, 255):
            if src is None:
                from importlib.util import find_spec

                if find_spec("onnxruntime") is None:
                    raise SystemExit("非透明图片需要 onnxruntime 或改用透明背景 PNG")
                from setup_vision import CONFIG, FILES
                from setup_tripo import verify

                if not CONFIG.is_file():
                    raise SystemExit("非透明图片需先运行 setup_vision.py，或提供透明背景 PNG")
                src = Path(CONFIG.read_text("utf8").strip())
                verify(src / "u2netp.onnx", FILES["u2netp.onnx"][1])
            foreground = "u2netp"
            net = session(src / "u2netp.onnx")
            rgb = np.asarray(rgba.convert("RGB").resize((320, 320)), dtype=np.float32)
            norm = (rgb / max(1.0, float(rgb.max())) - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]
            mask = net.run(
                None, {net.get_inputs()[0].name: norm.transpose(2, 0, 1)[None].astype("float32")}
            )[0][0, 0]
            if not np.isfinite(mask).all() or np.ptp(mask) < 0.1:
                raise SystemExit("前景不明确，请使用透明背景 PNG")
            alpha = np.clip(((mask - mask.min()) / np.ptp(mask) - 0.1) / 0.8, 0, 1)
            rgba.putalpha(Image.fromarray((alpha * 255).astype("uint8")).resize(rgba.size))
        box = rgba.getchannel("A").getbbox()
        if not box:
            raise SystemExit("输入图完全透明")
        return rgba.crop(box), foreground


def infer(root, source, dest, width):
    os.environ.update(
        HF_HOME=str(root / "hf-cache"),
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        HF_HUB_DISABLE_TELEMETRY="1",
    )
    sys.path.insert(0, str(root / "runtime"))
    sys.path.append(str(Path(__file__).resolve().parent))
    from setup_tripo import FILES, verify
    import torch
    import numpy as np
    from PIL import Image
    from omegaconf import OmegaConf
    from tsr.system import TSR

    src = root / "model"
    for name, (_, digest) in FILES.items():
        verify(src / name, digest)
    obj, foreground = foreground_image(source, src)
    obj.thumbnail((436, 436), Image.Resampling.LANCZOS)
    bg = Image.new("RGB", (512, 512), (128, 128, 128))
    bg.paste(obj, ((512 - obj.width) // 2, (512 - obj.height) // 2), obj)
    cfg = OmegaConf.load(src / "config.yaml")
    cfg.image_tokenizer.pretrained_model_name_or_path = str(src / "dino.json")
    OmegaConf.resolve(cfg)
    torch.set_num_threads(min(8, os.cpu_count() or 1))
    # 固定版本的 DINO 把归一化常量注册为非持久缓冲，权重文件不包含它们。
    with torch.device("meta"):
        model = TSR(cfg)
    tokenizer = model.image_tokenizer
    tokenizer.image_mean = torch.tensor([0.485, 0.456, 0.406]).reshape(1, 1, 3, 1, 1)
    tokenizer.image_std = torch.tensor([0.229, 0.224, 0.225]).reshape(1, 1, 3, 1, 1)
    weights = torch.load(src / "model.ckpt", map_location="cpu", weights_only=True, mmap=True)
    model.load_state_dict(weights, assign=True)
    del weights
    model.eval()
    model.renderer.set_chunk_size(8192)
    with torch.inference_mode():
        codes = model([bg], device="cpu")
        mesh = model.extract_mesh(codes, True, resolution=128)[0]
    if mesh.is_empty or not np.isfinite(mesh.vertices).all() or mesh.extents[0] < 1e-6:
        raise SystemExit("未生成有效网格，请换用主体清楚的单物体图片")
    mesh.fix_normals(multibody=True)
    mesh.apply_scale(width / 1000 / mesh.extents[0])
    mesh.apply_translation([-mesh.bounds[:, 0].mean(), -mesh.bounds[:, 1].mean(), -mesh.bounds[0, 2]])
    mesh.export(dest / "mesh.obj", include_color=False, include_normals=False)
    colored = mesh.copy()
    colored.vertices = mesh.vertices[:, [0, 2, 1]] * [1, 1, -1]
    colored.export(dest / "colored.glb")
    meta = dict(
        engine="TripoSR",
        foreground=foreground,
        resolution=128,
        width_mm=width,
        faces=len(mesh.faces),
        watertight=bool(mesh.is_watertight),
        components=int(mesh.body_count),
        size_m=mesh.extents.tolist(),
    )
    (dest / "reconstruction.json").write_text(json.dumps(meta, indent=2), encoding="utf8")


if __name__ == "__main__":
    infer(*(Path(v) for v in sys.argv[1:4]), float(sys.argv[4]))
