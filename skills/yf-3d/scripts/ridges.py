"""在标准湖屋的两岬之间增建山脊，保留已有模型和开关源稿。"""
import argparse
import json
import math
from pathlib import Path
import random
import shutil
import tempfile
from html import escape

from cleanup import digest
from planner import require
from render import bob, web
from review import mesh_array, uv_precision
from simready_scene import merge_meshes
from studio import read_glb, write_glb

MODEL = "cec10c71359b4e5f7df45f481ccbe07ffaa284640fe99d1f6bd1e4ccc4e7f3bd"


def terrain():
    rng = random.Random(531)
    lines = []
    for layer, color in enumerate(("34483a", "3d4950")):
        rings = []
        for j in range(-160, 161):
            y = j * .5
            phase = y + 51 * layer
            sin = math.sin
            edge = 89 + layer*33 + 2.6*sin(.13*phase) + .53*sin(.41*phase) + .12*sin(1.4*phase)
            # 两层山脊的高点错开，末端沉入水底，避免出现竖直侧墙。
            fade = min(1, (80-abs(y))/24)
            height = (9.5+15*layer + (2.6+layer)*sin(.071*phase+.5)
                      + 1.6*sin(.147*phase) + .53*sin(.34*phase) + .18*sin(.67*phase))
            ring = [(round(1-edge,3), y, -2.8)]
            for i in range(30):
                t = i/29
                x = -edge - (30+4*layer)*t
                crest = .68 + .09*sin(.13*phase)
                u = t/crest if t<crest else (1-t)/(1-crest)
                slope = u*(1.68-.68*u)
                folds = (1.1*sin(.39*phase+3*t)+.45*sin(.77*phase-7*t)
                         + .18*sin(1.7*phase+17*t) + rng.uniform(-.18,.18))
                z = -.95 + height*slope + folds*min(1,4*u)
                ring.append((round(x,3),y,round(-1.8+(z+1.8)*fade,3)))
            ring.append((round(x-1,3),y,-2.8))
            rings.append(ring)
        lines.append(f'ridge_{layer} = loft({rings}) | smooth(angle=58) | mat(color="#{color}",roughness=.98)')
    return ("\n".join(lines)+"\n").encode()


def map_slopes(asset):
    """沿湖岸和上坡方向展开，复用原湖岸的四米地表与法线。"""
    import numpy as np

    scene, raw = read_glb(asset)
    buf = bytearray(raw)
    for m in scene["meshes"]:
        attrs = m["primitives"][0]["attributes"]
        xyz = mesh_array(scene,raw,attrs["POSITION"]).astype(float)
        normal = mesh_array(scene,raw,attrs["NORMAL"]).astype(float)
        uv = np.column_stack((xyz[:,2],xyz[:,1]-.65*xyz[:,0]))/4
        uv -= np.round((uv.min(0)+uv.max(0))/2)
        tangent = np.cross(normal,[-.65,1.,0.])
        tangent /= np.linalg.norm(tangent,axis=1)[:,None]
        for name,array,kind in (("TEXCOORD_0",uv,"VEC2"),
                                ("TANGENT",np.column_stack((tangent,-np.ones(len(uv)))),"VEC4")):
            require(np.isfinite(array).all(),"山坡纹理坐标无效")
            data = array.astype("<f4").tobytes()
            attrs[name] = len(scene["accessors"])
            scene["accessors"].append(dict(bufferView=len(scene["bufferViews"]),componentType=5126,
                                           type=kind,count=len(array)))
            scene["bufferViews"].append(dict(buffer=0,byteOffset=len(buf),byteLength=len(data),target=34962))
            buf.extend(data)
    scene["buffers"][0]["byteLength"] = len(buf)
    write_glb(asset,scene,buf)


def build(base, dest, hdr):
    base, dest = base.resolve(), dest.resolve()
    require(not dest.exists(), "请选择新的输出目录")
    report = json.loads((base/"report.json").read_bytes())
    require(report["room"].get("switches") and digest(base/"model.glb")==report["model_sha256"]==MODEL
            and digest(base/"controls.glb")==report["controls_sha256"], "需要原版 v5.29.0 湖屋模型和灯控")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work = Path(tmp)/"lake"
        work.mkdir()
        source = terrain()
        (work/"ridges.pipe").write_bytes(source)
        asset = work/"ridges.glb"
        check = bob(source, work, "--scene", "--out", asset)
        require(not check["warnings"] and len(check["parts"])==2 and
                all(p["watertight"] and p["volume"]>0 for p in check["parts"].values()),
                "山体必须为两个独立的闭合实体")
        map_slopes(asset)
        scene, data = read_glb(base/"model.glb")
        buf = bytearray(data)
        _, ids, _, _ = merge_meshes(scene,buf,*read_glb(asset),"")
        cape = next(n["mesh"] for n in scene["nodes"] if n.get("name")=="cape_110")
        for i in ids:
            scene["meshes"][i]["primitives"][0]["material"] = scene["meshes"][cape]["primitives"][0]["material"]
            scene["scenes"][scene["scene"]]["nodes"].append(len(scene["nodes"]))
            scene["nodes"].append(dict(mesh=i,name=scene["meshes"][i]["name"]))
        scene["buffers"][0]["byteLength"] = len(buf)
        out = work/"model.glb"
        write_glb(out,scene,buf)
        report.update(base_sha256=MODEL,model_sha256=digest(out),ridges_sha256=digest(asset),
                      uv_precision=uv_precision(scene,buf))
        (work/"report.json").write_text(json.dumps(report,indent=2),"utf8")
        for name in ("controls.glb","controls.pipe","extension.pipe","CREDITS.txt","LICENSE.txt"):
            shutil.copyfile(base/name,work/name)
        if hdr:
            page = work/"viewer.html"
            web(page,out,"湖屋 · 双层远山",{},report["room"],hdr)
            with page.open("a",encoding="utf8") as f:
                f.write("\n<!-- "+escape((work/"CREDITS.txt").read_text("utf8")).replace("--","—")+" -->\n")
        work.rename(dest)


def install(asset, walk, project, editor):
    import os
    import subprocess
    from ue_realtime import environment, prepare
    from switches import MODEL as shore_hash

    walk, project, editor = walk.resolve(), project.resolve(), editor.resolve()
    record = json.loads(asset.with_name("report.json").read_bytes())
    require(editor.is_file() and editor.name.lower()=="unrealeditor.exe","需要 UE 编辑器")
    require((walk/"Content/Walk.umap").is_file() and not (walk/"ridges.json").exists()
            and json.loads((walk/"controls.json").read_bytes()).get("success")
            and digest(walk/"SourceArt/Shore.glb")==shore_hash
            and digest(walk/"SourceArt/controls.glb")==record["controls_sha256"]
            and digest(asset)==record["ridges_sha256"],"需要匹配的原始灯控 Walk 工程和山体")
    prepare(walk,project)
    for name in ("walk.json","route.json","lit-glass.json","controls.json"):
        if (walk/name).is_file():
            shutil.copyfile(walk/name,project/name)
    shutil.copyfile(asset,project/"SourceArt/ridges.glb")
    env = dict(environment(project),YF_RIDGE_ROOT=str(project))
    env.pop("PYTHONPATH",None)
    script = Path(__file__).with_name("ue_ridges.py").resolve()
    subprocess.run([editor,project/"YFShore.uproject","/Game/Walk","-RenderOffscreen",
                    "-NoSplash","-unattended","-NoSound","-NoP4",f"-ExecutePythonScript={script}"],
                   env=env,cwd=editor.parent,timeout=480,check=True)
    require(json.loads((project/"ridges.json").read_bytes())["success"],"远山安装未通过")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base",type=Path)
    parser.add_argument("dest",type=Path)
    parser.add_argument("--hdr",type=Path)
    parser.add_argument("--walk",type=Path)
    parser.add_argument("--project",type=Path)
    parser.add_argument("--editor",type=Path)
    args = parser.parse_args()
    project = (args.walk,args.project,args.editor)
    if any(project) and not all(project):
        parser.error("--walk、--project 和 --editor 需要一起使用")
    build(args.base,args.dest,args.hdr)
    if args.walk:
        install(args.dest/"ridges.glb",*project)
