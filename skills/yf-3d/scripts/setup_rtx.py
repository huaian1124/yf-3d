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
FILES = [
    (f"https://github.com/nvpro-samples/vk_gltf_renderer/releases/download/v2026.12/{RTX}.zip",
     "75383d5ca25b67d00b77717f7526a5ca85511425c2801cf022f5ebee50eccfc0"),
    (f"https://developer.download.nvidia.com/compute/cuda/redist/cuda_cudart/windows-x86_64/{CUDA}.zip",
     "179e9c43b0735ffe67207b3da556eb5a0c50f3047961882b7657d3b822d34ef8"),
]
ENVIRONMENTS = {
    "brown_photostudio_02_1k.hdr": "469abc5e6035b6c450bae8adbb448f8d1fa7c51d9e384e501516c28352c91b58",
    "photo_studio_01_1k.hdr": "95d36db188b90eabfd103c4cb4ca628c465befd14bb3544c992021e8a9acc9cd",
    "studio_small_02_1k.hdr": "1ec7cfe51434ccd68b559c7bb0e6752678e9bcaefe2fc88ab9e1d9345b60ea14",
    "studio_small_03_1k.hdr": "30933d55e45f0795daf49f3cbefbe0e5ebcb821ee04fb0a2818c02ffc3938817",
    "studio_small_05_1k.hdr": "358d532ee8233f17499830eb512591c1e308ce16ed181e0efc938cb7f0f0e11f",
    "studio_small_07_1k.hdr": "be0771204b07adcf9306af355a1d2e8f4fdfdf801fbc1a08f9f4c13ce621d6d2",
    "studio_small_08_1k.hdr": "f6a989f89432eb4eee3191364a9c1ceed195c4ec3544173a3c04fd96cb91d0ba",
    "studio_small_09_1k.hdr": "e7cfda5f4e98e623db12b8bfd0184e048488e4855d9c83e2751fb44a32e80c45",
}
FILES.extend((f"https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/{name}", sha)
             for name, sha in ENVIRONMENTS.items())
CONFIG = Path(os.getenv("LOCALAPPDATA", Path.home())) / "yf-3d" / "runtime.txt"


def install(root):
    if os.name != "nt":
        raise SystemExit("自动安装仅支持 Windows x64")
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    for url, digest in FILES:
        name = url.split("/")[-1]
        if name.endswith('.hdr') and (root/name).is_file() and hashlib.sha256((root/name).read_bytes()).hexdigest() == digest:
            continue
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
