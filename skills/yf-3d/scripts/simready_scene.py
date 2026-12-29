"""按 Bob 毫米坐标把已验证的 SimReady 运行模型加入现有静态场景。"""

import argparse
import json
import math
from pathlib import Path
import re
import shutil
import tempfile
from html import escape

from cleanup import digest
from planner import number, require
from render import web
from review import uv_precision
from simready import INDEX
from studio import read_glb, write_glb


def append_asset(scene, buf, folder):
    report = json.loads((folder/"report.json").read_bytes())
    path = folder/"model.glb"
    require(report.get("ok") and not report.get("warnings") and digest(path)==report["model_sha256"]
            and report["simready"]["asset"] == folder.name, "转换记录或模型不匹配")
    asset, data = read_glb(path)
    require(set(asset.get("extensionsUsed", [])) <= {"KHR_materials_ior","KHR_materials_transmission"}
            and not asset.get("extensionsRequired") and not asset.get("animations")
            and all(set(n) == {"mesh","name"} for n in asset["nodes"]),
            "仅支持经过转换的扁平静态组件")
    require(asset["asset"].get("copyright"),"转换组件缺少署名")
    return merge_meshes(scene, buf, asset, data, folder.name + "_")


def merge_meshes(scene, buf, asset, data, prefix):
    for ext in asset.get("extensionsUsed", []):
        if ext not in scene.setdefault("extensionsUsed", []):
            scene["extensionsUsed"].append(ext)
    # 保留 glTF 原始数据，重定位每一层索引。重复摆放只添加节点。
    offsets = {k:len(scene.setdefault(k,[])) for k in
               ("bufferViews","accessors","materials","textures","samplers","images","meshes")}
    for view in asset["bufferViews"]:
        view["byteOffset"] = view.get("byteOffset",0) + len(buf)
    for acc in asset["accessors"]:
        require("sparse" not in acc,"不支持稀疏属性")
        acc["bufferView"] += offsets["bufferViews"]
    for img in asset.get("images", []):
        img["bufferView"] += offsets["bufferViews"]
    for tex in asset.get("textures", []):
        tex["source"] += offsets["images"]
        if "sampler" in tex:
            tex["sampler"] += offsets["samplers"]
    for mat in asset["materials"]:
        transmission = mat.get("extensions",{}).get("KHR_materials_transmission",{})
        for container in (mat, mat.get("pbrMetallicRoughness",{}), transmission):
            for key,value in container.items():
                if key.endswith("Texture"):
                    value["index"] += offsets["textures"]
    pos = []
    for mesh in asset["meshes"]:
        mesh["name"] = prefix + mesh["name"]
        for part in mesh["primitives"]:
            pos.append(asset["accessors"][part["attributes"]["POSITION"]])
            part["indices"] += offsets["accessors"]
            part["material"] += offsets["materials"]
            for key in part["attributes"]:
                part["attributes"][key] += offsets["accessors"]
    for k in offsets:
        scene[k].extend(asset.get(k,[]))
    buf.extend(data)
    lo = [min(p["min"][i] for p in pos) for i in range(3)]
    hi = [max(p["max"][i] for p in pos) for i in range(3)]
    origin = ((lo[0]+hi[0])/2, lo[1], (lo[2]+hi[2])/2)
    span = (hi[0]-lo[0], hi[2]-lo[2])
    return origin, [n["mesh"]+offsets["meshes"] for n in asset["nodes"]], asset["asset"].get("copyright",""), span


def compose(base, layout, library, dest, hdr=None):
    base, library, dest = base.resolve(), library.resolve(), dest.resolve()
    require(not dest.exists() and not dest.is_relative_to(base) and not dest.is_relative_to(library),
            "请选择原工程和资产库之外的新目录")
    report = json.loads((base/"report.json").read_bytes())
    require(digest(base/"model.glb") == report["model_sha256"] and not report.get("warnings"), "基础模型未通过验收")
    require(hdr is None or (report.get("room") and hdr.is_file() and hdr.suffix.lower()==".hdr"),
            "房间全景需要本地 HDR 文件")
    scene, raw = read_glb(base/"model.glb")
    buf = bytearray(raw)
    items = json.loads(layout.read_text("utf-8-sig"))
    require(isinstance(items,list) and 1 <= len(items) <= 128, "摆放清单需含 1–128 项")
    names = {n.get("name") for n in scene["nodes"]}
    assets = {}
    required = {"asset","at_mm","name","yaw"}
    for item in items:
        require(isinstance(item,dict) and required <= set(item) <= required | {"block_walk","view"}
                and isinstance(item.get("block_walk",False), bool), "摆放字段无效")
        key, name, xyz, yaw = item["asset"], item["name"], item["at_mm"], item["yaw"]
        require(key in INDEX["assets"] and isinstance(name,str) and re.fullmatch("[a-z][a-z0-9_]{0,39}",name)
                and name not in names and number(yaw) and -360 <= yaw <= 360
                and isinstance(xyz,list) and len(xyz)==3 and all(number(t) and abs(t)<1e6 for t in xyz),
                "资产名、位置或朝向错误")
        names.add(name)
        if key not in assets:
            assets[key] = append_asset(scene,buf,library/key)
        (cx,cy,cz), meshes, _, (width, depth) = assets[key]
        # Bob 为 Z 向上，glTF 为 Y 向上。落点按整件底面中心计算，壶盖等子件保持原相对位置。
        a = math.radians(yaw)
        c, s = math.cos(a), math.sin(a)
        x,y,z = (v/1000 for v in xyz)
        if item.get("block_walk"):
            require(report.get("room") and z == 0, "仅为房间内落地物件添加漫游阻挡")
            dx = (abs(c)*width + abs(s)*depth)/2
            dy = (abs(s)*width + abs(c)*depth)/2
            bounds = report["room"]["bounds"]
            require("sr_"+name not in bounds and dx>0 and dy>0, "阻挡名称冲突或尺寸无效")
            w, d, _ = report["room"]["size"]
            require(abs(x)+dx <= w/2 and abs(y)+dy <= d/2, "落地阻挡须位于室内")
            bounds["sr_"+name] = [x-dx, y-dy, x+dx, y+dy]
        if "view" in item:
            view = item["view"]
            require(report.get("room") and isinstance(view,dict) and set(view)=={"label","from_mm","height_mm"}
                    and isinstance(view["label"],str) and 0 < len(view["label"]) <= 20
                    and isinstance(view["from_mm"],list) and len(view["from_mm"])==2
                    and all(number(v) and abs(v)<1e6 for v in [*view["from_mm"],view["height_mm"]]),
                    "物件观察位需要名称、平面坐标和目标高度")
            report["room"].setdefault("prop_views",[]).append(dict(
                label=view["label"], eye=[v/1000 for v in view["from_mm"]],
                target=[x,y,view["height_mm"]/1000]))
        offset = [x-c*cx-s*cz, z-cy, -y+s*cx-c*cz]
        for j, mesh in enumerate(meshes):
            node = dict(name=f"sr_{name}_{j}", mesh=mesh, translation=offset,
                        rotation=[0,math.sin(a/2),0,math.cos(a/2)])
            scene["scenes"][scene.get("scene",0)]["nodes"].append(len(scene["nodes"]))
            scene["nodes"].append(node)
    scene["buffers"][0]["byteLength"] = len(buf)
    credits = "\n".join([scene["asset"].get("copyright","")] + [a[2] for a in assets.values()])
    scene["asset"]["copyright"] = credits
    result = dict(ok=True,warnings=[],base_sha256=report["model_sha256"],placements=items,
                  uv_precision=uv_precision(scene,buf),simulation=False)
    if report.get("room"):
        result["room"]=report["room"]
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work = Path(tmp)/"scene"
        work.mkdir()
        out = work/"model.glb"
        write_glb(out,scene,buf)
        result["model_sha256"] = digest(out)
        (work/"report.json").write_text(json.dumps(result,indent=2),encoding="utf8")
        (work/"CREDITS.txt").write_text(credits,encoding="utf8")
        shutil.copyfile(library/next(iter(assets))/"LICENSE.txt",work/"LICENSE.txt")
        # 湖屋的环境光依赖全景。未给 HDR 时保留原先仅输出 GLB 的房间流程。
        if not result.get("room",{}).get("annex") or hdr:
            page = work/"viewer.html"
            web(page,out,layout.stem,{},result.get("room"),hdr)
            if "room" in result:
                with page.open("a",encoding="utf8") as dst:
                    dst.write("\n<!-- " + escape(credits).replace("--","—") + " -->\n")
            else:
                page.write_text(page.read_text("utf8").replace("</aside>",f"<small>{escape(credits)}</small></aside>"),encoding="utf8")
        work.rename(dest)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base",type=Path)
    parser.add_argument("layout",type=Path)
    parser.add_argument("library",type=Path)
    parser.add_argument("dest",type=Path)
    parser.add_argument("--hdr", type=Path, help="可选的房间网页全景")
    args = parser.parse_args()
    print(compose(args.base,args.layout,args.library,args.dest,args.hdr)["model_sha256"])
