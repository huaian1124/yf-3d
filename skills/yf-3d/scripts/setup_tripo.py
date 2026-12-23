"""安装固定版本的可选 TripoSR 运行环境。运行时不联网。"""

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import urllib.request

CONFIG = Path(os.getenv("LOCALAPPDATA", Path.home())) / "yf-3d" / "triposr.txt"
COMMIT = "107cefdc244c39106fa830359024f6a2f1c78871"
MODEL = "https://huggingface.co/stabilityai/TripoSR/resolve/5b521936b01fbe1890f6f9baed0254ab6351c04a/"
FILES = {
    "u2netp.onnx": (
        "https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx",
        "309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8",
    ),
    "config.yaml": (
        MODEL + "config.yaml",
        "74ca708ce086bf68e97709ea6b3d91f14717921c04691e84043f0eb8fcc68e62",
    ),
    "model.ckpt": (
        MODEL + "model.ckpt",
        "429e2c6b22a0923967459de24d67f05962b235f79cde6b032aa7ed2ffcd970ee",
    ),
    "dino.json": (
        "https://huggingface.co/facebook/dino-vitb16/resolve/f205d5d8e640a89a2b8ef0369670dfc37cc07fc2/config.json",
        "b87c0270b97db085fd82cf114a761fd0f62ae7914fbd407c752a2260646b689c",
    ),
}


def verify(path, digest):
    with path.open("rb") as f:
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
        if h.hexdigest() != digest:
            raise SystemExit(f"{path.name} 的 SHA-256 不匹配")


def prepare(root):
    src = root / "source"
    if not src.exists():
        subprocess.run(
            ["git", "clone", "--no-checkout", "https://github.com/VAST-AI-Research/TripoSR.git", src],
            check=True,
        )
        subprocess.run(["git", "-C", src, "checkout", "--detach", COMMIT], check=True)
    if subprocess.check_output(
        ["git", "-C", src, "rev-parse", "HEAD"], text=True
    ).strip() != COMMIT or subprocess.check_output(
        ["git", "-C", src, "status", "--porcelain", "--", "tsr"]
    ):
        raise SystemExit("TripoSR 源码版本或内容不同，请选用新目录")
    (root / "model").mkdir(exist_ok=True)
    for name, (url, digest) in FILES.items():
        file = root / "model" / name
        if not file.exists():
            with tempfile.TemporaryDirectory(dir=root) as tmp:
                part = Path(tmp) / name
                with urllib.request.urlopen(url, timeout=300) as response, part.open("xb") as fp:
                    shutil.copyfileobj(response, fp)
                verify(part, digest)
                part.rename(file)
        verify(file, digest)
    python = root / "env/Scripts/python.exe"
    if not python.exists():
        subprocess.run(["uv", "venv", "--python", "3.12", root / "env"], check=True)
    subprocess.run(
        [
            "uv",
            "pip",
            "install",
            "--python",
            python,
            "torch==2.8.0",
            "transformers==4.48.3",
            "omegaconf==2.3.0",
            "einops==0.8.1",
            "trimesh==4.6.13",
            "imageio",
            "scikit-image==0.26.0",
            "numpy<2.3",
            "pillow",
            "onnxruntime==1.32.0",
        ],
        check=True,
    )
    # 保留原始仓库，生成独立副本以适配无 CUDA 编译器的 Windows。
    runtime = root / "runtime"
    if not runtime.exists():
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            dst = Path(tmp) / "tsr"
            shutil.copytree(src / "tsr", dst)
            shutil.copyfile(src / "LICENSE", Path(tmp) / "LICENSE")
            p = dst / "utils.py"
            p.write_text(
                p.read_text("utf8")
                .replace("import rembg\n", "")
                .replace(
                    "        image = rembg.remove", "        import rembg\n        image = rembg.remove"
                ),
                encoding="utf8",
            )
            p = dst / "models/isosurface.py"
            p.write_text(
                p.read_text("utf8").replace(
                    "from torchmcubes import marching_cubes",
                    """from skimage.measure import marching_cubes as surface

def marching_cubes(grid,level):
    vertices,faces,_,_=surface(grid.detach().cpu().numpy(),level=level,allow_degenerate=False)
    return torch.from_numpy(vertices[:,::-1].copy()),torch.from_numpy(faces.astype("int64"))
""",
                ),
                encoding="utf8",
            )
            p = dst / "models/tokenizers/image.py"
            text = p.read_text("utf8")
            start = text.index("                hf_hub_download(")
            end = text.index("            )\n        )", start)
            p.write_text(
                text[:start] + "                self.cfg.pretrained_model_name_or_path\n" + text[end:],
                encoding="utf8",
            )
            runtime.mkdir()
            dst.rename(runtime / "tsr")
            (Path(tmp) / "LICENSE").rename(runtime / "LICENSE")
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(str(root), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    prepare(args.directory.resolve())
