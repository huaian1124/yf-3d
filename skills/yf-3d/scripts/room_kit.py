"""下载校验 Poly Haven CC0 资产，为山居场景生成共用材质。"""

import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import tempfile
import urllib.request

from studio import ASSETS
from review import values


def prepare(directory, download=False):
    if download:
        directory.mkdir(parents=True, exist_ok=True)
    for url, digest in json.loads((ASSETS / "room-kit.json").read_bytes()):
        path = directory / url.split("/")[-1]
        if not path.exists() and download:
            with tempfile.TemporaryDirectory(dir=directory) as tmp:
                part = Path(tmp) / path.name
                request = urllib.request.Request(
                    url, headers={"User-Agent": "YF-3D/3.5 (https://github.com/huaian1124/yf-3d)"}
                )
                with urllib.request.urlopen(request, timeout=120) as response, part.open("xb") as dest:
                    shutil.copyfileobj(response, dest)
                if hashlib.sha256(part.read_bytes()).hexdigest() != digest:
                    raise SystemExit("下载校验失败 " + path.name)
                part.rename(path)
        if (
            path.is_symlink()
            or not path.is_file()
            or hashlib.sha256(path.read_bytes()).hexdigest() != digest
        ):
            raise SystemExit("缺少或损坏 " + path.name + "，请在空目录运行 room_kit.py")
    return directory / "shudu_lake_4k.hdr"


def panorama(hdr):
    """将线性 HDR 压缩成供离线网页采样的全景纹理。"""
    import cv2
    import numpy as np

    image = cv2.imdecode(np.frombuffer(hdr.read_bytes(), np.uint8), cv2.IMREAD_UNCHANGED)
    rgb = np.clip(image, 0, None)
    mapped = np.rint(255 * (rgb / (0.38 + rgb)) ** (1 / 2.2)).astype("uint8")
    ok, jpg = cv2.imencode(".jpg", mapped, [cv2.IMWRITE_JPEG_QUALITY, 92])
    if not ok:
        raise SystemExit("全景纹理编码失败")
    return jpg.tobytes()


def furnish(root, scene, binary, append, attr):
    import numpy as np
    from PIL import Image

    textures = {}

    def texture(key, layer):
        if (key, layer) in textures:
            return textures[key, layer]
        data = (root / f"{key}_{layer}_1k.jpg").read_bytes()
        if layer == "diff" and key != "oak_wood_planks":
            # 保留扫描纹理的细节，由材质颜色控制布料染色和木材色调。
            with Image.open(io.BytesIO(data)) as src:
                mono = src.convert("L")
                stream = io.BytesIO()
                mono.point(lambda x: min(255, x * 1.42)).convert("RGB").save(stream, "JPEG", quality=93)
                data = stream.getvalue()
        images = scene.setdefault("images", [])
        slots = scene.setdefault("textures", [])
        images.append(dict(bufferView=append(data), mimeType="image/jpeg"))
        slots.append(dict(source=len(images) - 1))
        textures[key, layer] = len(slots) - 1
        return len(slots) - 1

    counts = {}
    for mesh in scene["meshes"]:
        name = mesh["name"].split("_")[0]
        prim = mesh["primitives"][0]
        mat = scene["materials"][prim["material"]]
        pbr = mat["pbrMetallicRoughness"]
        color = pbr["baseColorFactor"]
        if name in ("print53681", "print55433", "print36539"):
            raw = (ASSETS / f"met-{name[5:]}.jpg").read_bytes()
            images = scene.setdefault("images", [])
            slots = scene.setdefault("textures", [])
            images.append(dict(bufferView=append(raw), mimeType="image/jpeg"))
            slots.append(dict(source=len(images) - 1))
            pbr["baseColorTexture"] = dict(index=len(slots) - 1)
            attrs = prim["attributes"]
            xy = np.array(list(values(scene, binary, attrs["POSITION"])))[:, :2]
            uv = (xy - xy.min(0)) / np.ptp(xy, axis=0)
            uv[:, 1] = 1 - uv[:, 1]
            attrs["TEXCOORD_0"] = attr(uv, "VEC2")
            counts[name] = 1
            continue
        if name == "floor":
            key, meters, tint = "oak_wood_planks", 2.5, [0.85, 0.86, 0.88]
        elif name in ("wall", "ceiling", "lintel", "annex"):
            key, meters, tint = "white_plaster_02", 1.85, [1, 0.93, 0.79]
        elif name == "rug":
            key, meters, tint = "wool_boucle", 0.33, color[:3]
        elif mat.get("extras", {}).get("bob_shader") == "wood" and name != "tree":
            key, meters, tint = "american_walnut_veneer", 1.35, [min(1, c * 1.65) for c in color[:3]]
        elif name in ("sofa", "pillow", "curtain") and max(color[:3]) > 0.08:
            key, meters, tint = "rough_linen", 0.37, color[:3]
        else:
            continue
        counts[key] = counts.get(key, 0) + 1
        attrs = prim["attributes"]
        pos = np.array(list(values(scene, binary, attrs["POSITION"])))
        normals = np.array(list(values(scene, binary, attrs["NORMAL"])))
        # 斜投影让倒角和各面保持连续。地板在水平面按实尺铺贴。
        u, v = ([1, 0, 0.48], [0, 1, 0.62]) if name != "floor" else ([1, 0.25, 0], [0, 0.2, 1])
        uv = np.column_stack((pos @ u, pos @ v)) / meters
        tangent = np.cross(v, normals)
        length = np.linalg.norm(tangent, axis=1, keepdims=True)
        if length.min() < 1e-7:
            raise SystemExit("纹理投影退化 " + mesh["name"])
        tangent /= length
        sign = np.where(tangent @ u < 0, -1, 1)
        attrs["TEXCOORD_0"] = attr(uv, "VEC2")
        attrs["TANGENT"] = attr(np.column_stack((tangent * sign[:, None], sign)), "VEC4")
        pbr.update(
            baseColorFactor=[*tint, 1],
            baseColorTexture={"index": texture(key, "diff")},
            metallicRoughnessTexture={"index": texture(key, "arm")},
            roughnessFactor=1,
            metallicFactor=0,
        )
        mat["normalTexture"] = {"index": texture(key, "nor_gl"), "scale": 0.48 if name == "wall" else 0.82}
        mat["occlusionTexture"] = {"index": texture(key, "arm")}
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(prepare(parser.parse_args().directory, True))
