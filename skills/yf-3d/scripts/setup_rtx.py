"""为 Windows x64 安装固定版本的渲染依赖，保留系统驱动和 PATH。"""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
import urllib.request
import zipfile

RTX = "vk_gltf_renderer-2026.12-windows-x64"
CUDA = "cuda_cudart-windows-x86_64-12.9.79-archive"
HDR = "studio_small_09_1k.hdr"
FILES = [
    (f"https://github.com/nvpro-samples/vk_gltf_renderer/releases/download/v2026.12/{RTX}.zip",
     "75383d5ca25b67d00b77717f7526a5ca85511425c2801cf022f5ebee50eccfc0"),
    (f"https://developer.download.nvidia.com/compute/cuda/redist/cuda_cudart/windows-x86_64/{CUDA}.zip",
     "179e9c43b0735ffe67207b3da556eb5a0c50f3047961882b7657d3b822d34ef8"),
    (f"https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/{HDR}",
     "e7cfda5f4e98e623db12b8bfd0184e048488e4855d9c83e2751fb44a32e80c45"),
]
CONFIG = Path(os.getenv("LOCALAPPDATA", Path.home())) / "yf-3d" / "runtime.txt"


def install(root):
    if os.name != "nt":
        raise SystemExit("自动安装仅支持 Windows x64")
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    for url, digest in FILES:
        name = url.split("/")[-1]
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            package = Path(tmp) / name
            print("校验下载", name, flush=True)
            with urllib.request.urlopen(url, timeout=120) as src, package.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            if hashlib.sha256(package.read_bytes()).hexdigest() != digest:
                raise SystemExit(f"{name} SHA-256 不匹配")
            if name.endswith(".zip"):
                with zipfile.ZipFile(package) as z:
                    z.extractall(tmp)
                package = package.with_suffix("")
            target = root / package.name
            if target.exists():
                for f in ([package] if package.is_file() else package.rglob("*")):
                    if f.is_file() and f.read_bytes() != (root / f.relative_to(tmp)).read_bytes():
                        raise SystemExit(f"已有文件不同，请使用新目录 {f.name}")
            else:
                package.rename(target)
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(str(root), encoding="utf8")
    print("运行目录", root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    install(parser.parse_args().directory)
