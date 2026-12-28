"""下载校验 Poly Haven CC0 资产，为山居场景生成共用材质。"""

import argparse
import hashlib
import io
import math
import json
from pathlib import Path
import shutil
import tempfile
import urllib.request

from studio import ASSETS
from review import center_tiles, values


def bindings():
    """绘制分格装帧的共享底色图。烫印随底色一起过滤，不额外叠加共面几何。"""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    titles = "山居笔记 南风集 光影志 地理手册 青峦 湖畔散记 浮光 四时档案 木作图谱 夜航 林间拾遗 潮汐 山色有无 小径 原野图志 空谷 草木谱 风的形状 建筑手记 灯下集 远山 雨后 松林画册 归舟".split()
    palette = ("#49362c","#203f40","#ab7749","#7b3726","#c6ae84","#465139","#262d36","#65442d",
               "#97644c","#2a4357","#57382e","#bfa97d","#3d5851","#a85a39","#53433b","#7d775d")
    rng = np.random.default_rng(57)
    sheet=Image.new("RGB",(2048,1920))
    try:
        font=ImageFont.truetype("msyhbd.ttc",60)
    except OSError:
        font=None
    try:
        digits=ImageFont.load_default(size=22)
    except TypeError:
        digits=ImageFont.load_default()
    for i,title in enumerate(titles):
        tile=Image.new("RGB",(256,640),palette[i%len(palette)])
        draw=ImageDraw.Draw(tile)
        ink="#322b25" if i%len(palette) in (4,11,15) else "#e0c387"
        if i%3==0:
            draw.rounded_rectangle((84,105,172,390),radius=5,fill="#332823",outline="#bca472",width=4)
            ink="#edd2a1"
        if i%3!=1:
            for y in (63,489):
                draw.line((85,y,171,y),fill=ink,width=6)
        if font:
            for j,ch in enumerate(title):
                draw.text((128,142+j*69),ch,font=font,anchor="mm",fill=ink)
        else:
            draw.text((128,192),f"VOL {i+1}",font=digits,anchor="mm",fill=ink)
        draw.text((128,553),f"{i+1:02}",font=digits,anchor="mm",fill=ink)
        draw.polygon([(128,415),(143,431),(128,447),(113,431)],fill=ink)
        y,x=np.ogrid[:640,:256]
        wear=np.clip((abs(x-128)-44)/13,0,1)+np.clip((abs(y-320)-281)/23,0,1)
        crease=np.exp(-((abs(x-128)-49)/4)**2)
        dye=rng.normal(0,3,(640,256))+2*np.sin(x*1.75)+2*np.sin(y*1.67)+9*wear-23*crease
        rgb=np.clip(np.asarray(tile).astype(float)+dye[:,:,None],0,255)
        sheet.paste(Image.fromarray(rgb.astype("uint8")),((i%8)*256,(i//8)*640))
    return sheet


def binding_uv(xyz, cell):
    """三列依次为深度、竖向和书脊横向。封面和倒角保留同格余量。"""
    import numpy as np
    span = np.ptp(xyz, axis=0)
    if span.min() <= 0:
        raise SystemExit("装帧需要立体书身")
    pos = (xyz-xyz.min(0))/span
    u = (cell%8+0.5+(pos[:,2]-0.5)*(0.44+0.46*pos[:,0]))/8
    v = (cell//8+0.025+0.94*(1-pos[:,1])+0.01*pos[:,0])/3
    return np.column_stack((u, v))


def prepare(directory, download=False, terrace=False, detail=False):
    if download:
        directory.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((ASSETS / "room-kit.json").read_bytes())
    if terrace:
        manifest += json.loads((ASSETS / "shore.json").read_bytes())
    if detail or (terrace and (directory / "shudu_lake_8k.hdr").exists()):
        manifest += json.loads((ASSETS / "lake-detail.json").read_bytes())
    if detail or (terrace and (directory / "forest_ground_04_diff_2k.jpg").exists()):
        manifest += json.loads((ASSETS / "bank.json").read_bytes())
    for url, digest in manifest:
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
    return directory / ("shudu_lake_8k.hdr" if detail else "shudu_lake_4k.hdr")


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


def board_uv(scene, binary, prim, append, attr, pos, normals, key, index):
    """按三角面主方向展开建筑板件。沿构件长轴排木纹，不改顶点位置和三角形顺序。"""
    import numpy as np

    attrs = prim["attributes"]
    if set(attrs) != {"POSITION", "NORMAL"} or prim.get("mode", 4) != 4:
        raise SystemExit("板件展开只支持 Bob 的原始三角网格")
    ids = np.array(list(values(scene, binary, prim["indices"]))).reshape(-1, 3)
    a, b, c = pos[ids].transpose(1, 0, 2)
    planes = np.abs(np.cross(b - a, c - a)).argmax(axis=1)
    # 倒角与大面可能共用顶点。只在投影方向变化处拆分，保留原平滑法线。
    corners = np.column_stack((ids.ravel(), planes.repeat(3)))
    pairs, remap = np.unique(corners, axis=0, return_inverse=True)
    vertex, face = pairs.T
    if not np.array_equal(vertex, np.arange(len(pos))):
        pos, normals = pos[vertex], normals[vertex]
        attrs["POSITION"] = attr(pos, "VEC3")
        scene["accessors"][attrs["POSITION"]].update(min=pos.min(0).tolist(), max=pos.max(0).tolist())
        attrs["NORMAL"] = attr(normals, "VEC3")
        view = append(remap.astype("<u4").tobytes())
        scene["bufferViews"][view]["target"] = 34963
        prim["indices"] = len(scene["accessors"])
        scene["accessors"].append(dict(bufferView=view, componentType=5125, count=ids.size, type="SCALAR"))

    # 扫描木纹的长轴不同。端面选次长轴，石材和灰泥的竖面保持水平分层。
    order = np.argsort(-np.ptp(pos, axis=0))
    if key in ("stacked_stone_wall", "white_plaster_02"):
        order = (1, 0, 2)
    along = np.where(face == order[0], order[1], order[0])
    across = 3 - face - along
    u, v = np.eye(3)[across], np.eye(3)[along]
    if key in ("american_walnut_veneer", "oak_wood_planks"):
        u, v = v, u
    # 各板取不同的扫描区段，角度只在一度内变化。三张 PBR 贴图共用坐标。
    wood = key in ("rough_wood", "american_walnut_veneer", "oak_wood_planks")
    if wood:
        angle = 0.017 * math.sin(index * 2.4)
        u, v = u * math.cos(angle) + v * math.sin(angle), v * math.cos(angle) - u * math.sin(angle)
    centered = pos - (pos.min(0) + pos.max(0)) / 2
    uv = np.column_stack(((centered * u).sum(1), (centered * v).sum(1)))
    offset = [(index * 0.618034) % 1, (index * 0.414214) % 1] if wood else [0, 0]
    return pos, normals, u, v, uv, offset


def furnish(root, scene, binary, append, attr):
    import numpy as np
    from PIL import Image

    textures = {}

    def texture(key, layer):
        if (key, layer) in textures:
            return textures[key, layer]
        res = "2k" if key in ("rough_wood", "stacked_stone_wall", "forest_ground_04") else "1k"
        data = (root / f"{key}_{layer}_{res}.jpg").read_bytes()
        if layer == "diff" and key not in (
            "oak_wood_planks",
            "stacked_stone_wall",
            "rough_wood",
            "forest_ground_04",
        ):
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
        if name == "lake":
            import cv2

            # 多尺度周期波，两个方向使用不同波长。
            rng = np.random.default_rng(361)
            wave = np.zeros((512, 512))
            for rows, cols, amp in [(28, 7, 0.26), (96, 26, 0.10), (238, 71, 0.034)]:
                field = rng.normal(size=(rows, cols))
                wave += (
                    amp
                    * cv2.resize(np.tile(field, (3, 3)), (1536, 1536), interpolation=cv2.INTER_CUBIC)[
                        512:1024, 512:1024
                    ]
                )
            grad = [np.roll(wave, 1, i) - np.roll(wave, -1, i) for i in (1, 0)]
            normals = np.dstack([*grad, np.ones_like(wave)])
            normals /= np.linalg.norm(normals, axis=2, keepdims=True)
            stream = io.BytesIO()
            Image.fromarray(np.rint((normals + 1) * 127.5).astype("uint8")).save(stream, "PNG")
            scene["images"].append(dict(bufferView=append(stream.getvalue()), mimeType="image/png"))
            scene["textures"].append(dict(source=len(scene["images"]) - 1))
            attrs = prim["attributes"]
            xyz = np.array(list(values(scene, binary, attrs["POSITION"])))
            attrs["TEXCOORD_0"] = attr(xyz[:, [0, 2]] / 8, "VEC2")
            normal = np.array(list(values(scene, binary, attrs["NORMAL"])))
            axis = np.eye(3)[np.argmin(abs(normal), axis=1)]
            attrs["TANGENT"] = attr(np.column_stack((axis, -np.ones(len(axis)))), "VEC4")
            mat["normalTexture"] = dict(index=len(scene["textures"]) - 1, scale=0.64)
            pbr.update(metallicFactor=0.6, roughnessFactor=0.09)
            continue
        if name == "spine":
            if "spines" not in textures:
                atlas = bindings()
                stream = io.BytesIO()
                atlas.save(stream, "PNG")
                scene["images"].append(dict(bufferView=append(stream.getvalue()), mimeType="image/png"))
                scene["textures"].append(dict(source=len(scene["images"]) - 1))
                textures["spines"] = len(scene["textures"]) - 1
            attrs = prim["attributes"]
            xyz = np.array(list(values(scene, binary, attrs["POSITION"])))
            index = int(mesh["name"].split("_")[-1])
            attrs["TEXCOORD_0"] = attr(binding_uv(xyz,index*7%24), "VEC2")
            pbr.update(
                baseColorTexture=dict(index=textures["spines"]),
                baseColorFactor=[1, 1, 1, 1],
                roughnessFactor=0.82,
                metallicFactor=0,
            )
            counts[name] = counts.get(name, 0) + 1
            continue
        if (
            name in ("siding", "fascia", "column", "ledger", "rafter", "eave", "pierstone")
            and (root / "shudu_lake_8k.hdr").exists()
        ):
            if name == "pierstone":
                key, meters, tint = "stacked_stone_wall", 2.35, [0.55, 0.56, 0.56]
            else:
                value = 0.77 + 0.11 * math.sin(int(mesh["name"].split("_")[-1]) * 9.2)
                key, meters, tint = "rough_wood", 1.85, [value, 0.68 * value, 0.42 * value]
        elif name in ("rail", "post", "trunk", "rope"):
            key, meters, tint = (
                "american_walnut_veneer",
                0.85,
                [0.48, 0.36, 0.25] if name != "rope" else [0.92, 0.79, 0.55],
            )
        elif name == "deck":
            if (root / "shudu_lake_8k.hdr").exists():
                key, meters, tint = "rough_wood", 1.85, [0.87, 0.68, 0.49]
            else:
                key, meters, tint = "oak_wood_planks", 1.95, [0.59, 0.69, 0.79]
        elif name == "bank" and (root / "forest_ground_04_diff_2k.jpg").exists():
            key, meters, tint = "forest_ground_04", 3.1, [0.62, 0.7, 0.47]
        elif name in ("earth", "bank"):
            key, meters, tint = "white_plaster_02", 0.51, [0.19, 0.13, 0.066]
        elif name == "floor":
            key, meters, tint = "oak_wood_planks", 2.5, [0.85, 0.86, 0.88]
        elif name in ("wall", "ceiling", "lintel", "annex"):
            key, meters, tint = "white_plaster_02", 1.85, [1, 0.93, 0.79]
        elif name in ("rug", "throw"):
            key, meters, tint = "wool_boucle", 0.33, color[:3]
        elif mat.get("extras", {}).get("bob_shader") == "wood" and name != "tree":
            key, meters, tint = "american_walnut_veneer", 1.35, [min(1, c * 1.65) for c in color[:3]]
        elif name in ("sofa", "pillow", "curtain") and max(color[:3]) > 0.08:
            key, meters, tint = "rough_linen", 0.37, color[:3]
        else:
            continue
        if name == "deck":
            wear = (int(mesh["name"].split("_")[-1]) * 37 % 13) / 100
            tint = [c + wear for c in tint]
        counts[key] = counts.get(key, 0) + 1
        attrs = prim["attributes"]
        pos = np.array(list(values(scene, binary, attrs["POSITION"])))
        normals = np.array(list(values(scene, binary, attrs["NORMAL"])))
        # 斜投影让倒角和各面保持连续。地板在水平面按实尺铺贴。
        u, v = (
            ([1, 0, 0.48], [0, 1, 0.62]) if name not in ("floor", "deck") else ([1, 0.25, 0], [0, 0.2, 1])
        )
        if name in ("rail", "post"):
            # 胡桃木顺长轴。横梁、立柱和短边构件分别选择最长方向。
            axis = int(np.ptp(pos, axis=0).argmax())
            u = np.roll([1, 0.07, 0.05], axis)
            v = np.roll([-0.06, 1, 0.95], axis)
        if name in ("rug", "sofa"):
            # 大面织物按实际经纬铺设，保留侧边的纹理密度。
            u, v = [1, 0.31, 0], [0, 0.83, 1]
        if name == "bank":
            u, v = [1, 0.35, 0.08], [0.07, -0.14, 1]
        if name == "shelf":
            # 让立板顺纹，正面与侧面均保留足够贴图密度。
            u, v = [0.84, 0.04, 1.0], [-0.15, 0.96, 0.06]
            if np.ptp(pos[:, 1]) > 1.0:
                u, v = v, u
            tint = [0.28, 0.135, 0.059] if np.ptp(pos[:, 1]) < 0.1 else [0.24, 0.12, 0.058]
        if name in ("column", "siding", "rafter", "ledger", "eave", "fascia", "frame", "sash",
                    "deck", "beam", "batten", "trim", "wall", "pierstone"):
            pos, normals, u, v, uv, offset = board_uv(
                scene, binary, prim, append, attr, pos, normals, key, int(mesh["name"].split("_")[-1])
            )
            uv = uv / meters + offset
        else:
            uv = np.column_stack((pos @ u, pos @ v)) / meters
        center_tiles(uv)
        if name == "deck":
            # 倒角处局部褪色，板面受光仍由法线与粗糙度控制。
            edge = np.abs(pos[:, 0] - (pos[:, 0].min() + pos[:, 0].max()) / 2)
            worn = np.clip((edge - 0.093) / 0.004, 0, 1)
            attrs["COLOR_0"] = attr(
                np.column_stack((0.84 + 0.16 * worn, 0.82 + 0.18 * worn, 0.78 + 0.22 * worn)), "VEC3"
            )
        tangent = np.cross(v, normals)
        length = np.linalg.norm(tangent, axis=1, keepdims=True)
        if length.min() < 1e-7:
            raise SystemExit("纹理投影退化 " + mesh["name"])
        tangent /= length
        sign = np.where((tangent * u).sum(axis=1) < 0, -1, 1)
        attrs["TEXCOORD_0"] = attr(uv, "VEC2")
        attrs["TANGENT"] = attr(np.column_stack((tangent * sign[:, None], sign)), "VEC4")
        pbr.update(
            baseColorFactor=[*tint, 1],
            baseColorTexture={"index": texture(key, "diff")},
            metallicRoughnessTexture={"index": texture(key, "arm")},
            roughnessFactor=1,
            metallicFactor=0,
        )
        mat["normalTexture"] = {
            "index": texture(key, "nor_gl"),
            "scale": 0.28 if name == "shelf" else 0.48 if name == "wall" else 0.82,
        }
        mat["occlusionTexture"] = {"index": texture(key, "arm")}
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--terrace", action="store_true", help="一并准备湖岸植物与岩石")
    parser.add_argument("--detail", action="store_true", help="获取 8K 全景及 2K 外墙材质")
    args = parser.parse_args()
    print(prepare(args.directory, True, args.terrace, args.detail))
