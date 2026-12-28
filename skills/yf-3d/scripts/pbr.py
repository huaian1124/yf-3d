"""把本地材质贴图和按米计算的 UV 嵌入 Bob 导出的 GLB。"""

import hashlib
import io
import json
from pathlib import Path

from review import center_tiles, values
from studio import read_glb, write_glb


def project_maps(glb, config, project, instances, work):
    """将工程的图片依赖转存为无元数据 PNG。共享通道只存一份。"""
    maps = project.get("pbr")
    if maps is None:
        maps = json.loads(config.read_text("utf-8-sig"))
    dest = work / "maps"
    dest.mkdir()
    report = apply_maps(glb, config, project_maps=maps, instances=instances, snapshot=dest)
    project["pbr"] = maps
    return report


def apply_maps(
    path,
    config,
    wrap=False,
    *,
    room_kit=False,
    terrace=None,
    project_maps=None,
    instances=None,
    snapshot=None,
):
    import numpy as np
    from PIL import Image

    scene, binary = read_glb(path)
    buf = bytearray(binary)
    maps = project_maps
    if maps is None and not room_kit:
        maps = json.loads(config.read_text("utf-8-sig"))
    by_name = {mesh["name"]: mesh for mesh in scene["meshes"]}
    if not room_kit and (not isinstance(maps, dict) or not maps or not maps.keys() <= by_name.keys()):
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

    if room_kit:
        from room_kit import furnish

        report = furnish(config, scene, binary, append, attr)
        if terrace:
            from shore import scatter

            scatter(config, scene, append, attr, terrace)
        scene["buffers"][0]["byteLength"] = len(buf)
        write_glb(path, scene, buf)
        return report

    images_by_content = {}

    def encode(image):
        stream = io.BytesIO()
        image.info.clear()
        image.save(stream, format="PNG")
        return stream.getvalue()

    def texture(image, raw=None):
        if raw is None:
            raw = encode(image)
        if raw in images_by_content:
            return {"index": images_by_content[raw]}
        images = scene.setdefault("images", [])
        textures = scene.setdefault("textures", [])
        images_by_content[raw] = len(textures)
        images.append(dict(bufferView=append(raw), mimeType="image/png"))
        textures.append(dict(source=len(images) - 1))
        return {"index": len(textures) - 1}

    report = {}
    copied = {}
    covers = {}
    for name, spec in maps.items():
        binding = isinstance(spec, dict) and "binding" in spec
        if binding:
            if (
                instances is None
                or set(spec) - {"base", "binding"}
                or type(spec["binding"]) is not int
                or not 1 <= spec["binding"] <= 24
            ):
                raise SystemExit("组合工程的 binding 使用 1–24，可附同规格 base 图集")
            cell = spec["binding"] - 1
            spec = {"base": spec.get("base"), "space": "object"}
        profile = isinstance(spec, dict) and spec.get("projection") == "profile"
        if profile:
            if set(spec) != {"projection", "base"}:
                raise SystemExit("轮廓投影只接受一张外观图")
            spec = {"base": spec["base"]}
        controls = {"tile_mm", "rotation_deg", "u_axis", "tint"}
        if instances is not None:
            controls.add("space")
        space = spec.get("space", "world") if isinstance(spec, dict) else "world"
        if space not in ("world", "object"):
            raise SystemExit("空间只能为 world 或 object")
        allowed = {"base", "normal", "height", "arm", "roughness", "metallic", "ao"} | controls
        if not isinstance(spec, dict) or not set(spec) <= allowed or not set(spec) - controls:
            raise SystemExit("无效 PBR 字段 " + name)
        if ("height" in spec and "normal" in spec) or (
            "arm" in spec and set(spec) & {"ao", "roughness", "metallic"}
        ):
            raise SystemExit("请勿提供重复的法线或 ARM 数据")
        tile = spec.get("tile_mm", 100)
        sizes = tile if isinstance(tile, list) else [tile, tile]
        if len(sizes) != 2 or not all(type(x) in (int, float) and 0.01 <= x <= 100000 for x in sizes):
            raise SystemExit("纹理尺寸需要毫米数或两个方向的毫米数，范围 0.01–100000")
        tint = spec.get("tint", False)
        if type(tint) is not bool or (tint and "base" not in spec):
            raise SystemExit("tint 必须为布尔值，启用时需要 base 贴图")
        grain = spec.get("u_axis")
        if "u_axis" in spec and (grain not in ("x", "y", "z") or wrap):
            raise SystemExit("u_axis 仅用于分轴投影，请选 Bob 的 x、y、z")
        rotation = spec.get("rotation_deg", 0)
        if type(rotation) not in (int, float) or not -360 <= rotation <= 360:
            raise SystemExit("纹理转角范围为 -360 至 360 度")
        loaded = {}
        encoded = {}
        for key, file in spec.items():
            if key in controls:
                continue
            if binding and file is None:
                from room_kit import bindings

                if None not in covers:
                    covers[None] = bindings()
                loaded[key] = covers[None]
                continue
            if not isinstance(file, str) or Path(file).anchor or ":" in file or ".." in Path(file).parts:
                raise SystemExit("仅允许材质目录下的相对路径")
            src = (root / file).resolve()
            if not src.is_relative_to(root) or not src.is_file():
                raise SystemExit("贴图路径越界")
            if binding and src in covers:
                loaded[key] = covers[src]
                continue
            with Image.open(src) as im:
                if im.format not in ("JPEG", "PNG") or not 2 <= min(im.size) <= max(im.size) <= 4096:
                    raise SystemExit("仅支持每边 2–4096 像素的 PNG/JPEG")
                loaded[key] = im.convert("RGB" if key in ("base", "normal", "arm") else "L")
            if binding:
                if loaded[key].size != (2048, 1920):
                    raise SystemExit("装帧图集需要 2048×1920")
                covers[src] = loaded[key]
        if snapshot is not None:
            for key, image in loaded.items():
                marker = (spec[key], image.mode)
                if marker not in copied:
                    raw = encode(loaded[key])
                    label = hashlib.sha256(raw).hexdigest() + ".png"
                    if not (snapshot / label).exists():
                        (snapshot / label).write_bytes(raw)
                    copied[marker] = ("maps/" + label, raw)
                maps[name][key], encoded[key] = copied[marker]
        (prim,) = by_name[name]["primitives"]
        attrs = prim["attributes"]
        if "TEXCOORD_0" in attrs:
            raise SystemExit("该模型已有 UV，请从无贴图源稿生成")
        xyz = np.array(list(values(scene, binary, attrs["POSITION"])))
        normals = np.array(list(values(scene, binary, attrs["NORMAL"])))
        if space == "object":
            obj = instances[name.split("__", 1)[0]]
            x, y, z = obj["origin_mm"]
            yaw = np.deg2rad(obj["yaw"])
            c, s = np.cos(yaw), np.sin(yaw)
            axes = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
            # 只消去平移和朝向，保留实际米制尺寸。
            xyz = (xyz - np.array([x, z, -y]) / 1000) @ axes
            normals = normals @ axes
            normals = np.round(normals, 6)
        # 取主法向对应的平面做投影。复杂曲面在轴切换处可能产生接缝。
        axis = np.abs(normals).argmax(axis=1)
        u = np.eye(3)[(axis + 1) % 3]
        v = np.eye(3)[(axis + 2) % 3]
        if grain:
            # Bob 的 +Y 对应 GLB 的 -Z。端面保留原有分轴投影。
            direction = np.array({"x": [1, 0, 0], "y": [0, 0, -1], "z": [0, 1, 0]}[grain])
            sides = axis != abs(direction).argmax()
            u[sides] = direction
            v[sides] = np.cross(np.eye(3)[axis[sides]], direction)
        uv = np.column_stack(((xyz * u).sum(1), (xyz * v).sum(1))) * 1000
        if profile or wrap:
            # Bob 导出为 Y 向上。同一高度的椭圆环以 X 极值求半径，背面镜像以避免接缝。
            y = xyz[:, 1]
            _, row = np.unique(y, return_inverse=True)
            lo, hi = np.full(row.max() + 1, np.inf), np.full(row.max() + 1, -np.inf)
            np.minimum.at(lo, row, xyz[:, 0])
            np.maximum.at(hi, row, xyz[:, 0])
            radii = (hi - lo) / 2
            centered = xyz[:, 0] - (hi + lo)[row] / 2
            if np.ptp(y) <= 0 or radii.min() <= 0:
                raise SystemExit("轮廓投影需要非零半径的水平椭圆环")
            uv = np.column_stack(
                (np.arccos(np.clip(-centered / radii[row], -1, 1)) / np.pi, (y.max() - y) / np.ptp(y))
            )
            if profile:
                # GLB 默认重复采样。留出半个纹素，避免顶部混入底色。
                size = np.array(loaded["base"].size)
                uv = (uv * (size - 1) + 0.5) / size
            else:
                # 在最宽截面估算半周长。端盖保留平面投影，侧面切线沿水平环。
                wall = np.abs(normals[:, 1]) < 0.99999
                arc = np.pi * (np.ptp(xyz[:, 0]) + np.ptp(xyz[:, 2])) / 4
                uv[~wall] = xyz[~wall][:, [0, 2]] * 1000
                uv[wall] *= np.array([arc, np.ptp(y)]) * 1000
                u[~wall], v[~wall] = (1, 0, 0), (0, 0, 1)
                v[wall] = (0, -1, 0)
                u[wall] = np.cross(normals[wall], v[wall]) * np.where(normals[wall, 2:] < 0, -1, 1)
        if binding:
            from room_kit import binding_uv

            uv = binding_uv(np.column_stack((-xyz[:, 2], xyz[:, 1], xyz[:, 0])), cell)
        elif not profile:
            # 在毫米空间旋转，再按各轴间距归一化，避免矩形贴图斜向拉伸。
            if rotation:
                angle = np.deg2rad(rotation)
                c, s = np.cos(angle), np.sin(angle)
                uv = uv @ np.array([[c, -s], [s, c]])
                u, v = c * u + s * v, -s * u + c * v
            uv /= sizes
            center_tiles(uv)
        attrs["TEXCOORD_0"] = attr(uv, "VEC2")
        if sum(q.get("material") == prim["material"] for m in scene["meshes"] for q in m["primitives"]) != 1:
            raise SystemExit("共用材质请先按零件拆分")
        mat = scene["materials"][prim["material"]]
        pbr = mat["pbrMetallicRoughness"]
        if "base" in loaded:
            pbr["baseColorTexture"] = texture(loaded["base"], encoded.get("base"))
            if not tint:
                pbr["baseColorFactor"] = [1, 1, 1, pbr.get("baseColorFactor", [1] * 4)[3]]
        if "height" in loaded:
            gy, gx = np.gradient(np.asarray(loaded["height"], dtype=float) / 255)
            n = np.dstack((-gx * 6, -gy * 6, np.ones_like(gx)))
            n /= np.linalg.norm(n, axis=2, keepdims=True)
            loaded["normal"] = Image.fromarray(np.rint((n + 1) * 127.5).astype("uint8"))
        if "normal" in loaded:
            tangent = np.cross(v, normals)
            length = np.linalg.norm(tangent, axis=1, keepdims=True)
            if length.min() < 1e-8:
                raise SystemExit("纹理切线退化 " + name)
            sign = np.where((tangent * u).sum(1) < 0, -1, 1)
            tangent *= sign[:, None] / length
            if space == "object":
                tangent = tangent @ axes.T
            attrs["TANGENT"] = attr(np.column_stack((tangent, sign)), "VEC4")
            mat["normalTexture"] = texture(loaded["normal"], encoded.get("normal"))
        if "arm" in loaded:
            for key, channel in zip(("ao", "roughness", "metallic"), loaded["arm"].split()):
                loaded[key] = channel
        if set(loaded) & {"ao", "roughness", "metallic"}:
            size = next(loaded[k].size for k in ("ao", "roughness", "metallic") if k in loaded)
            channels = [
                loaded[k].resize(size) if k in loaded else Image.new("L", size, 255)
                for k in ("ao", "roughness", "metallic")
            ]
            packed = texture(Image.merge("RGB", channels), encoded.get("arm"))
            if "ao" in loaded:
                mat["occlusionTexture"] = packed
            if "metallic" in loaded or "roughness" in loaded:
                pbr["metallicRoughnessTexture"] = packed
                for key in ("metallic", "roughness"):
                    if key in loaded:
                        pbr[key + "Factor"] = 1
        report[name] = (
            {"projection": "profile", "maps": ["base"]}
            if profile
            else {"tile_mm": tile, "maps": sorted(set(spec) - controls)}
        )
        if binding:
            pbr.update(roughnessFactor=0.82, metallicFactor=0)
            report[name] = dict(binding=cell + 1, maps=["base"])
        if instances is not None:
            report[name]["space"] = space
        if tint:
            report[name]["tint"] = True
        if grain:
            report[name]["u_axis"] = grain
        if rotation:
            report[name]["rotation_deg"] = rotation
        if wrap and not profile:
            report[name]["projection"] = "mirrored_wrap"
    scene["buffers"][0]["byteLength"] = len(buf)
    write_glb(path, scene, buf)
    return report
