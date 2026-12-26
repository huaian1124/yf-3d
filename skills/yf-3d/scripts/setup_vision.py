"""安装本地图文审查模型，按固定版本和 SHA-256 校验。"""

import argparse
import os
import re
import subprocess
import sys
import tempfile
import shutil
import urllib.request
from pathlib import Path

from setup_tripo import CONFIG as TRIPO, FILES as TSR_FILES, verify

CONFIG = TRIPO.with_name("vision.txt")
REV = "6b7c523703ae26e39be4b03774966f8571c7f523"
URL = f"https://huggingface.co/Xenova/clip-vit-base-patch32/resolve/{REV}/"
FILES = {
    "u2netp.onnx": TSR_FILES["u2netp.onnx"],
    "tokenizer.json": (
        URL + "tokenizer.json",
        "f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd",
    ),
    "preprocessor_config.json": (
        URL + "preprocessor_config.json",
        "6f638fb9401a6d6296feff533ee7efe657b787c49f954f82f5906b36ef2a1b1f",
    ),
    "text_model_quantized.onnx": (
        URL + "onnx/text_model_quantized.onnx",
        "73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a",
    ),
    "vision_model_quantized.onnx": (
        URL + "onnx/vision_model_quantized.onnx",
        "583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299",
    ),
}


def prepare(root):
    if os.name == "nt" and re.search(r'[&|<>^%!"()]', str(root.resolve())):
        raise SystemExit("安装目录不能包含批处理元字符")
    root.mkdir(parents=True, exist_ok=True)
    for name, (url, digest) in FILES.items():
        path = root / name
        if not path.exists():
            with tempfile.TemporaryDirectory(dir=root) as tmp:
                part = Path(tmp) / name
                with urllib.request.urlopen(url, timeout=180) as response, part.open("xb") as out:
                    shutil.copyfileobj(response, out)
                verify(part, digest)
                part.rename(path)
        verify(path, digest)
    if not (root / "libs/tokenizers").is_dir():
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--only-binary=:all:",
                "--no-deps",
                "--target",
                root / "libs",
                "tokenizers==0.21.4",
            ],
            check=True,
        )
    sys.path.append(str(root / "libs"))
    from tokenizers import Tokenizer

    Tokenizer.from_file(str(root / "tokenizer.json"))
    from vision import make_index

    make_index(root.resolve())
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(str(root.resolve()), encoding="utf8")
    print("已校验本地视觉模型", root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    prepare(parser.parse_args().directory)
