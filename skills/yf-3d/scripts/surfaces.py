"""按需获取 Poly Haven CC0 贴图，校验缓存并生成 --pbr 清单。"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
import urllib.request

from studio import ASSETS

hashes = json.loads((ASSETS / "surfaces.json").read_bytes())


def fetch(root, material, part, tile):
    if not re.fullmatch("[a-z][a-z0-9_]{0,47}", part) or not 1 <= tile <= 100000:
        raise SystemExit("请检查英文零件名和重复间距")
    root.mkdir(parents=True, exist_ok=True)
    spec = {"tile_mm": tile}
    for key, layer in (("base", "diff"), ("normal", "nor_gl"), ("arm", "arm")):
        name = f"{material}_{layer}_2k.jpg"
        expected = hashes[name]
        path = root / name
        if not path.exists():
            url = f"https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/{material}/{name}"
            with tempfile.TemporaryDirectory(dir=root) as tmp:
                local = Path(tmp) / name
                with urllib.request.urlopen(url, timeout=90) as res, local.open("xb") as output:
                    shutil.copyfileobj(res, output)
                if hashlib.sha256(local.read_bytes()).hexdigest() != expected:
                    raise SystemExit("贴图校验失败 " + name)
                local.rename(path)
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise SystemExit("已有贴图内容不同，请使用新目录 " + name)
        spec[key] = name
    result = root / f"{part}-{material}-{tile}.json"
    content = json.dumps({part: spec}, indent=2)
    if not result.exists():
        with result.open("x", encoding="utf8") as out:
            out.write(content)
    if result.is_symlink() or result.read_text("utf8") != content:
        raise SystemExit("已有清单不同，请使用新目录")
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("material", choices=["rough_wood", "metal_plate", "rusty_metal_02"])
    parser.add_argument("part")
    parser.add_argument("--tile-mm", type=int, default=400)
    args = parser.parse_args()
    fetch(args.directory, args.material, args.part, args.tile_mm)
