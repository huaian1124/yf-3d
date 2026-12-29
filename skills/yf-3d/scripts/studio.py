"""为 Bob 输出的单缓冲 GLB 添加临时摄影棚，不改动交付模型。"""
import json
import math
import struct
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"
STUDIOS = json.loads((ASSETS/"studios.json").read_text("utf8"))
MATERIALS = json.loads((ASSETS/"materials.json").read_text("utf8"))


def glb_header(f):
    """校验单缓冲 GLB，返回场景和二进制长度，文件指针停在缓冲区开头。"""
    magic, version, total, length, kind = struct.unpack("<4sIIII", f.read(20))
    if (magic, version, kind) != (b"glTF", 2, 0x4E4F534A) or total != f.seek(0, 2) or length > total - 28:
        raise SystemExit("GLB 文件头无效")
    f.seek(20)
    scene = json.loads(f.read(length))
    size, kind = struct.unpack("<I4s", f.read(8))
    if (not scene.get("meshes") or len(scene["buffers"]) != 1 or kind != b"BIN\0"
            or f.tell()+size != total or size%4 or not 0 <= size-scene["buffers"][0]["byteLength"] <= 3
            or any("uri" in r for key in ("buffers","images") for r in scene.get(key,[]))):
        raise SystemExit("需要含网格和内嵌资源的单缓冲 GLB")
    return scene, size


def glb_reader(f):
    """在文件打开期间只读取实际使用的片段。"""
    scene, _ = glb_header(f)
    base = f.tell()
    size = scene["buffers"][0]["byteLength"]

    def block(start, length):
        if start < 0 or length < 0 or start + length > size:
            raise ValueError("片段超出缓冲区")
        f.seek(base + start)
        data = f.read(length)
        if len(data) != length:
            raise ValueError("GLB 缓冲区长度变化")
        return data

    return scene, block


def read_glb(path):
    with path.open("rb") as f:
        scene, size = glb_header(f)
        data = f.read()
        if len(data) != size:
            raise SystemExit("GLB 缓冲区长度变化")
        return scene, data


def add_floor(scene, data, center, span, bottom, color):
    x,_,z = center
    r = span*40
    points = [(x+u*r,bottom,z+v*r) for u,v in [(-1,-1),(-1,1),(1,1),(-1,-1),(1,1),(1,-1)]]
    normal = [(0,1,0)]*6
    first = len(scene["accessors"])
    for values in [points,normal]:
        raw = b"".join(struct.pack("<3f",*p) for p in values)
        vec = list(struct.iter_unpack("<3f",raw))
        scene["accessors"].append(dict(bufferView=len(scene["bufferViews"]),componentType=5126,
            count=6,type="VEC3",min=list(map(min,zip(*vec))),max=list(map(max,zip(*vec)))))
        scene["bufferViews"].append(dict(buffer=0,byteOffset=len(data),byteLength=len(raw),target=34962))
        data += raw
    materials = scene.setdefault("materials",[])
    materials.append(dict(pbrMetallicRoughness=dict(baseColorFactor=color+[1],metallicFactor=0,roughnessFactor=0.8)))
    scene["meshes"].append(dict(primitives=[dict(attributes=dict(POSITION=first,NORMAL=first+1),material=len(materials)-1)]))
    scene["scenes"][scene.get("scene",0)]["nodes"].append(len(scene["nodes"]))
    scene["nodes"].append(dict(mesh=len(scene["meshes"])-1))
    scene["buffers"][0]["byteLength"] = len(data)
    return data


def stage(model, path, parts, preset, size, angle, floor, position=None):
    scene, data = read_glb(model)
    lo = [min(p["bbox_min"][i] for p in parts) for i in range(3)]
    hi = [max(p["bbox_max"][i] for p in parts) for i in range(3)]
    span = math.dist(lo,hi)
    x,y,z = [(a+b)/2 for a,b in zip(lo,hi)]
    center = [x,z,-y]
    # Bob 为 Z 向上，GLB 为 Y 向上。复用脚本镜头，额外视角按包围球取景。
    if not scene.get("cameras") or angle is not None:
        yaw = math.radians(preset["yaw"] if angle is None else angle)
        pitch = math.radians(max(preset["pitch"],preset["fov"]/2+6) if floor else preset["pitch"])
        aspect = size[0]/size[1]
        fov = math.radians(preset["fov"])
        dist = span*0.54/math.sin(min(fov/2,math.atan(math.tan(fov/2)*aspect)))
        pos = [x+dist*math.sin(yaw)*math.cos(pitch),z+dist*math.sin(pitch),-y+dist*math.cos(yaw)*math.cos(pitch)]
        sy,cy = math.sin(yaw/2),math.cos(yaw/2)
        sp,cp = math.sin(pitch/2),math.cos(pitch/2)
        # 无界面模式只稳定选择第一台相机，渲染副本只保留一台。
        for node in scene["nodes"]:
            node.pop("camera",None)
        scene["scenes"][scene.get("scene",0)]["nodes"].append(len(scene["nodes"]))
        scene["nodes"].append(dict(camera=0,translation=pos,rotation=[-cy*sp,sy*cp,sy*sp,cy*cp]))
        scene["cameras"]=[dict(type="perspective",perspective=dict(yfov=fov,aspectRatio=aspect,znear=span/1000,zfar=dist+span*80))]
    if position is not None:
        camera=next(n for n in scene["nodes"] if n.get("camera")==0)
        camera["translation"]=position
    if floor:
        data = add_floor(scene,data,center,span,lo[2],preset["floor"])
    write_glb(path,scene,data)
    return 0


def write_glb(path,scene,data):
    raw = json.dumps(scene,separators=(",",":"),allow_nan=False).encode()
    raw += b" "*(-len(raw)%4)
    with path.open("wb") as f:
        f.write(struct.pack("<4sIII4s",b"glTF",2,28+len(raw)+len(data),len(raw),b"JSON"))
        f.write(raw)
        f.write(struct.pack("<I4s",len(data),b"BIN\0"))
        f.write(data)
