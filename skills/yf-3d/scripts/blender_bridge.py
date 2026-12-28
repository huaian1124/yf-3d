"""把 Bob 静态零件送入 Blender，校验后仅替换原 GLB 的局部几何。"""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import numpy as np

from planner import require
from review import values, uv_precision
from studio import read_glb, write_glb
from ue_stage import digest


def targets(scene, names):
    nodes = {}
    require(not scene.get("skins") and not scene.get("animations"), "仅支持静态源文件")
    roots = set(scene["scenes"][scene.get("scene", 0)]["nodes"])
    for index, node in enumerate(scene["nodes"]):
        name = node.get("name")
        if name in names:
            require(index in roots and set(node) == {"mesh", "name"} and name not in nodes, "需要唯一的无变换网格 " + name)
            mesh = scene["meshes"][node["mesh"]]
            require(mesh["name"] == name and len(mesh["primitives"]) == 1, "零件名或材质分段不匹配 " + name)
            require(sum(n.get("mesh") == node["mesh"] for n in scene["nodes"]) == 1, "不允许改动共享网格")
            nodes[name] = node
    require(len(names) == len(nodes) and set(nodes) == set(names) and nodes, "找不到全部目标零件")
    return nodes


def tangents(pos, normal, uv, faces):
    i, j, k = faces.T
    a, b = pos[j]-pos[i], pos[k]-pos[i]
    u, v = uv[j]-uv[i], uv[k]-uv[i]
    sign = np.sign(u[:, 0]*v[:, 1] - u[:, 1]*v[:, 0])[:, None]
    tangent, bitangent = np.zeros_like(pos), np.zeros_like(pos)
    for index in faces.T:
        np.add.at(tangent, index, (a*v[:, 1:] - b*u[:, 1:])*sign)
        np.add.at(bitangent, index, (b*u[:, :1] - a*v[:, :1])*sign)
    tangent -= normal * (tangent*normal).sum(1, keepdims=True)
    bad = np.linalg.norm(tangent, axis=1) < 1e-10
    tangent[bad] = np.cross(normal[bad], np.eye(3)[abs(normal[bad]).argmin(1)])
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    hand = np.where((np.cross(normal,tangent)*bitangent).sum(1)<0, -1, 1)
    return np.column_stack((tangent, hand))


def merge(scene, original, work, plan):
    new, data = read_glb(work / "detail.glb")
    before = targets(scene, plan["objects"])
    after = targets(new, plan["objects"])
    require(len(after) == len(new["nodes"]), "导出夹带了未选对象")
    buf = bytearray(original)

    def add(array, kind):
        index = kind == "SCALAR"
        raw = array.astype("<u4" if index else "<f4").tobytes()
        scene["bufferViews"].append(dict(buffer=0, byteOffset=len(buf), byteLength=len(raw),
                                          target=34963 if index else 34962))
        buf.extend(raw)
        acc = dict(bufferView=len(scene["bufferViews"])-1, type=kind, count=len(array),
                   componentType=5125 if index else 5126)
        scene["accessors"].append(acc)
        return len(scene["accessors"])-1

    changes = {}
    for name, node in after.items():
        old = scene["meshes"][before[name]["mesh"]]["primitives"][0]
        part = new["meshes"][node["mesh"]]["primitives"][0]
        require(part.get("mode", 4) == 4 and "indices" in part and "NORMAL" in part["attributes"],
                "精修网格缺少三角形索引或法线")
        def read(key):
            return np.array(list(values(new, data, key)))
        pos, normal = (read(part["attributes"][key]) for key in ("POSITION","NORMAL"))
        faces = read(part["indices"]).reshape(-1,3)
        require(len(pos) == len(normal) and np.isfinite(pos).all() and faces.max() < len(pos)
                and np.allclose(np.linalg.norm(normal,axis=1), 1, atol=1e-4), "坐标、索引或法线异常")
        limits = scene["accessors"][old["attributes"]["POSITION"]]
        lo, hi = pos.min(0), pos.max(0)
        shift = np.max(abs(np.array([lo,hi])-np.array([limits["min"],limits["max"]])))
        require(shift <= 0.05, "边界变化超过 5 厘米，请核对单位与坐标 " + name)
        attrs = dict(POSITION=add(pos,"VEC3"), NORMAL=add(normal,"VEC3"))
        scene["accessors"][attrs["POSITION"]].update(min=lo.tolist(), max=hi.tolist())
        if "TEXCOORD_0" in old["attributes"]:
            require("TEXCOORD_0" in part["attributes"], "精修后丢失主 UV")
            uv = read(part["attributes"]["TEXCOORD_0"])
            require(len(uv)==len(pos) and np.isfinite(uv).all(), "纹理坐标异常")
            attrs.update(TEXCOORD_0=add(uv,"VEC2"), TANGENT=add(tangents(pos,normal,uv,faces),"VEC4"))
        changes[name] = dict(before=scene["accessors"][old["indices"]]["count"]//3,
                             after=len(faces), max_bounds_shift_mm=round(float(shift)*1000,3))
        old.update(attributes=attrs, indices=add(faces.ravel(),"SCALAR"))
    scene["buffers"][0]["byteLength"] = len(buf)
    write_glb(work/"model.glb",scene,buf)
    return changes, uv_precision(scene,buf)


def refine(src, dest, exe, names=None, blend=None):
    src, dest = src.resolve(strict=True), dest.resolve()
    require(not dest.exists() and not dest.is_relative_to(src), "只写入源工程之外的新目录")
    require(exe.is_file() and exe.name.lower() in ("blender.exe","blender"), "需要 Blender 可执行文件")
    model = src/"model.glb"
    report = json.loads((src/"report.json").read_bytes())
    require(digest(model)==report["model_sha256"] and not report.get("warnings"), "源模型验收或哈希不匹配")
    scene, data = read_glb(model)
    fabric = not names
    if fabric:
        require((report.get("room") or {}).get("bounds",{}).get("sofa") == [-1.52,1.87,1.52,2.99],
                "自动布面仅用于标准湖屋，其他工程请指定 --parts")
        names = [m["name"] for m in scene["meshes"] if m["name"].startswith(("pillow_", "throw_"))]
        require(len(names)==3,"需要两只靠枕和一条毯子")
    selected = targets(scene,names)
    for node in selected.values():
        part = scene["meshes"][node["mesh"]]["primitives"][0]
        require(part.get("mode",4) == 4 and "indices" in part and "material" in part
                and not part.get("targets") and set(part["attributes"]) <= {"POSITION","NORMAL","TEXCOORD_0","TANGENT"},
                "仅支持不带顶点色、形态键和额外属性的单材质索引三角网格")
    plan = dict(objects=sorted(selected), source=report["model_sha256"], fabric=fabric)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work = Path(tmp)/"output"
        work.mkdir()
        (work/"handoff.json").write_text(json.dumps(plan,indent=2),encoding="utf8")
        if blend:
            require(blend.suffix.lower()==".blend" and blend.is_file(),"未找到精修源文件")
            shutil.copyfile(blend,work/"detail.blend")
        else:
            nodes = list(selected.values())
            if fabric:
                nodes.extend(n for n in scene["nodes"] if n.get("name","").startswith("cord_"))
            subset = dict(scene, nodes=nodes, scenes=[dict(nodes=list(range(len(nodes))))], scene=0)
            write_glb(work/"selection.glb",subset,data)
        subprocess.run([exe,"-b","--factory-startup","--disable-autoexec","--python-exit-code","1",
                        "-P",Path(__file__).with_name("blender_job.py").resolve(),"--",work],check=True,timeout=900)
        if not blend:
            (work/"selection.glb").unlink()
        changes, precision = merge(scene,data,work,plan)
        result = dict(ok=True,warnings=[],model_sha256=digest(work/"model.glb"),uv_precision=precision,
                      handoff=plan,changes=changes,blend_sha256=digest(work/"detail.blend"))
        if report.get("room"):
            result["room"]=report["room"]
            result["room"]["triangles"] += sum(v["after"]-v["before"] for v in changes.values())
        (work/"report.json").write_text(json.dumps(result,indent=2),encoding="utf8")
        work.rename(dest)
    return result


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("dest",type=Path)
    parser.add_argument("--blender",type=Path,required=True)
    parser.add_argument("--parts",nargs="+",help="明确选择静态零件，跳过自动布面处理")
    parser.add_argument("--blend",type=Path,help="回读本工具产生并经手动编辑的工程副本")
    args=parser.parse_args()
    print(refine(args.source,args.dest,args.blender,args.parts,args.blend)["changes"])
