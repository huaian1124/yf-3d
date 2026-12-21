"""把本地材质贴图和按米计算的 UV 嵌入 Bob 导出的 GLB。"""

import io
import json
from pathlib import Path

from review import values
from studio import read_glb, write_glb


def apply_maps(path, config):
    import numpy as np
    from PIL import Image

    scene, binary = read_glb(path)
    buf = bytearray(binary)
    maps = json.loads(config.read_text("utf-8-sig"))
    by_name = {mesh["name"]: mesh for mesh in scene["meshes"]}
    if not isinstance(maps, dict) or not maps or not maps.keys() <= by_name.keys():
        raise SystemExit("贴图配置需匹配 GLB 零件名")
    root = config.resolve().parent

    def append(raw):
        idx = len(scene["bufferViews"])
        scene["bufferViews"].append(dict(buffer=0, byteOffset=len(buf), byteLength=len(raw)))
        buf.extend(raw)
        buf.extend(b"\0" * (-len(buf) % 4))
        return idx

    def attr(array, kind):
        i = len(scene["accessors"])
        scene["accessors"].append(
            dict(
                bufferView=append(array.astype("<f4").tobytes()),
                type=kind,
                componentType=5126,
                count=len(array),
            )
        )
        scene["bufferViews"][-1]["target"] = 34962
        return i

    def texture(image):
        stream = io.BytesIO()
        image.info.clear()
        image.save(stream, format="PNG")
        images = scene.setdefault("images", [])
        textures = scene.setdefault("textures", [])
        images.append(dict(bufferView=append(stream.getvalue()), mimeType="image/png"))
        textures.append(dict(source=len(images) - 1))
        return {"index": len(textures) - 1}

    report = {}
    for name, spec in maps.items():
        allowed = {"base", "normal", "height", "arm", "roughness", "metallic", "ao", "tile_mm"}
        if not isinstance(spec, dict) or not set(spec) <= allowed or not set(spec) - {"tile_mm"}:
            raise SystemExit("无效 PBR 字段 " + name)
        if ("height" in spec and "normal" in spec) or (
            "arm" in spec and set(spec) & {"ao", "roughness", "metallic"}
        ):
            raise SystemExit("请勿提供重复的法线或 ARM 数据")
        tile = spec.get("tile_mm", 100)
        if type(tile) not in (int, float) or not 0.01 <= tile <= 100000:
            raise SystemExit("纹理尺寸超出范围")
        loaded = {}
        for key, file in spec.items():
            if key == "tile_mm":
                continue
            if not isinstance(file, str) or Path(file).anchor or ":" in file or ".." in Path(file).parts:
                raise SystemExit("仅允许材质目录下的相对路径")
            src = (root / file).resolve(strict=True)
            if not src.is_relative_to(root) or not src.is_file():
                raise SystemExit("贴图路径越界")
            with Image.open(src) as im:
                if im.format not in ("JPEG", "PNG") or not 2 <= min(im.size) <= max(im.size) <= 4096:
                    raise SystemExit("仅支持每边 2–4096 像素的 PNG/JPEG")
                loaded[key] = im.convert("RGB" if key in ("base", "normal", "arm") else "L")
        (prim,) = by_name[name]["primitives"]
        attrs = prim["attributes"]
        if "TEXCOORD_0" in attrs:
            raise SystemExit("该模型已有 UV，请从无贴图源稿生成")
        xyz = np.array(list(values(scene, binary, attrs["POSITION"])))
        normals = np.array(list(values(scene, binary, attrs["NORMAL"])))
        # 取主法向对应的平面做投影。复杂曲面在轴切换处可能产生接缝。
        axis = np.abs(normals).argmax(axis=1)
        u = np.eye(3)[(axis + 1) % 3]
        v = np.eye(3)[(axis + 2) % 3]
        uv = np.column_stack(((xyz * u).sum(1), (xyz * v).sum(1))) * 1000 / tile
        attrs["TEXCOORD_0"] = attr(uv, "VEC2")
        if sum(q.get("material")==prim["material"] for m in scene["meshes"] for q in m["primitives"])!=1:
            raise SystemExit("共用材质请先按零件拆分")
        mat = scene["materials"][prim["material"]]
        pbr = mat["pbrMetallicRoughness"]
        if "base" in loaded:
            pbr.update(
                baseColorTexture=texture(loaded["base"]),
                baseColorFactor=[1, 1, 1, pbr.get("baseColorFactor", [1] * 4)[3]],
            )
        if "height" in loaded:
            gy, gx = np.gradient(np.asarray(loaded["height"], dtype=float) / 255)
            n = np.dstack((-gx * 6, -gy * 6, np.ones_like(gx)))
            n /= np.linalg.norm(n, axis=2, keepdims=True)
            loaded["normal"] = Image.fromarray(np.rint((n + 1) * 127.5).astype("uint8"))
        if "normal" in loaded:
            tangent = u - normals * (normals * u).sum(1)[:, None]
            tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
            sign = np.sign((np.cross(normals, tangent) * v).sum(1))
            attrs["TANGENT"] = attr(np.column_stack((tangent, sign)), "VEC4")
            mat["normalTexture"] = texture(loaded["normal"])
        if "arm" in loaded:
            for key, channel in zip(("ao", "roughness", "metallic"), loaded["arm"].split()):
                loaded[key] = channel
        if set(loaded) & {"ao", "roughness", "metallic"}:
            size = next(loaded[k].size for k in ("ao", "roughness", "metallic") if k in loaded)
            channels = [
                loaded[k].resize(size) if k in loaded else Image.new("L", size, 255)
                for k in ("ao", "roughness", "metallic")
            ]
            packed = texture(Image.merge("RGB", channels))
            if "ao" in loaded:
                mat["occlusionTexture"] = packed
            if "metallic" in loaded or "roughness" in loaded:
                pbr["metallicRoughnessTexture"] = packed
                for key in ("metallic", "roughness"):
                    if key in loaded:
                        pbr[key + "Factor"] = 1
        report[name] = {"tile_mm": tile, "maps": sorted(set(spec) - {"tile_mm"})}
    scene["buffers"][0]["byteLength"] = len(buf)
    write_glb(path, scene, buf)
    return report
