"""给标准林岸湖屋增装实体灯控。仅写入新建的模型目录与 UE 漫游副本。"""
import argparse
from html import escape
import json
from pathlib import Path
import shutil
import tempfile

from cleanup import digest
from observe import CONFIG
from planner import require
from render import bob, web
from simready_scene import merge_meshes
from studio import read_glb, write_glb

MODEL = "d1ad9b0ae94075e71dce94c68ba2e212b7ebe20929803204ebe8b2b0cfaa9fa1"


def source():
    lines = []
    finishes = {
        "metal": 'color="#374443",metallic=.68,roughness=.38',
        "brass": 'color="#d59a50",metallic=.84,roughness=.28',
        "dark": 'color="#171a18",roughness=.52',
        "pilot": 'color="#ffe194",emissive=(1,.5,.09),emission=5',
        "ivory": 'color="#e3d5b5",roughness=.37',
    }
    for key, cfg in CONFIG["switches"].items():
        x,y,z = cfg["base"]
        rx,ry = cfg["rotation"]
        scale = cfg["scale"]

        def part(name, shape, height, color, a=0, b=0):
            lines.append(f"{name}_{key} = {shape} | move({a},{b},{height}) | scale({scale}) "
                         f"| rot({rx},{ry},0) | move({x/100:.6f},{-y/100:.6f},{z/100:.6f}) | mat({finishes[color]})")

        if key == "ReadLamp":
            lines.append('sleeve_ReadLamp = pipe(.033,.018,.080,segs=48) | move(1.96,2.15,1.21) | mat('+finishes['metal']+')')
        # 让回位顶杆真正退入盲孔，按下后仍留 0.7 mm（按原型尺寸）底部间隙。
        part("housing", "cyl(.060,.024,segs=48) | bevel(all,.003,segs=3) | cut(cyl(.027,.009,segs=40) | move(0,0,.012)) | smooth(angle=48)", .012, "metal")
        part("seal", "pipe(.053,.049,.002,segs=48)", .025, "brass")
        part("trim", "pipe(.038,.031,.009,segs=48)", .0285, "brass")
        part("seat", "pipe(.031,.0295,.004,segs=48)", .026, "dark")
        part("spring", "cyl(.026,.004,segs=32)", .026, "dark")
        part("key", "cyl(.029,.012,segs=48) | bevel(all,.002,segs=3) | smooth(angle=45)", .034, "ivory")
        # UE 将 SOCKET_ 前缀识别为挂点，不可用作网格名称。
        part("ledbase", "cyl(.005,.003,segs=24)", .0255, "dark", 0, .043)
        part("pilot", "cyl(.0036,.0015,segs=24)", .02775, "pilot", 0, .043)
        for label,sign in (("left",-1),("right",1)):
            part(label, "cyl(.0034,.002,segs=12)", .025, "dark", sign*.0425)
    # 原平台两侧的桩帽顶面在 97 cm，灯体直接坐在桩帽上。
    for i,side in enumerate((-1,1)):
        def add(name,shape,z,color):
            lines.append(f"{name}_{i} = {shape} | move(-26.70,{3.13*side:.2f},{z:.5f}) | mat({finishes[color]})")
        add("lanternbase","cyl(.068,.025,segs=36) | bevel(all,.003,segs=2)",.9825,"metal")
        add("lantern","cyl(.051,.137,segs=36) | smooth(angle=40)",1.0635,"ivory")
        add("lanternrim","cyl(.074,.014,segs=36)",1.139,"brass")
        add("lanterncap","cone(.078,.016,.045,segs=36)",1.1685,"metal")
        for j,(dx,dy) in enumerate(((.04,.04),(.04,-.04),(-.04,-.04),(-.04,.04))):
            add(f"rod{j}",f"cyl(.004,.137,segs=10) | move({dx},{dy},0)",1.0635,"metal")
    return ("\n".join(lines)+"\n").encode()


def build(base, dest, hdr=None):
    base, dest = base.resolve(),dest.resolve()
    require(not dest.exists(), "请选择新的灯控交付目录")
    report=json.loads((base/"report.json").read_bytes())
    require(report["room"].get("lookout") and digest(base/"model.glb")==report["model_sha256"]==MODEL,
            "需要 v5.26.0 标准湖屋模型与记录")
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work=Path(tmp)/"lake"
        work.mkdir()
        pipe=source()
        (work/"controls.pipe").write_bytes(pipe)
        asset=work/"controls.glb"
        check=bob(pipe,work,"--scene","--out",asset)
        require(not check.get("warnings") and all(p["watertight"] and p["volume"]>0
                for p in check["parts"].values()),"开关几何警告或未封闭")
        extra,binary=read_glb(asset)
        scene,data=read_glb(base/"model.glb")
        buf=bytearray(data)
        _,ids,_,_=merge_meshes(scene,buf,extra,binary,"")
        active=scene["scenes"][scene["scene"]]["nodes"]
        for i in ids:
            active.append(len(scene["nodes"]))
            scene["nodes"].append(dict(mesh=i,name=scene["meshes"][i]["name"]))
        scene["buffers"][0]["byteLength"]=len(buf)
        out=work/"model.glb"
        write_glb(out,scene,buf)
        report.update(base_sha256=MODEL,model_sha256=digest(out),controls_sha256=digest(asset))
        report["room"]["switches"]=True
        report["controls"] = {"parts":len(ids), "fixtures":sum(len(x["fixtures"]) for x in CONFIG["lamps"].values())}
        (work/"report.json").write_text(json.dumps(report,indent=2),"utf8")
        for name in ("CREDITS.txt","LICENSE.txt","extension.pipe"):
            shutil.copyfile(base/name,work/name)
        if hdr:
            page=work/"viewer.html"
            web(page,out,"湖屋 · 灯控",{},report["room"],hdr)
            with page.open("a",encoding="utf8") as f:
                f.write("\n<!-- "+escape((work/"CREDITS.txt").read_text("utf8")).replace("--","—")+" -->\n")
        work.rename(dest)


def install(asset, walk, project, editor):
    from ue_realtime import environment,prepare
    import os
    import subprocess
    walk,project=walk.resolve(),project.resolve()
    asset=asset.resolve()
    require((walk/"Content/Walk.umap").is_file() and not (walk/"controls.json").exists()
            and json.loads((walk/"walk.json").read_bytes()).get("success")
            and digest(walk/"SourceArt/Shore.glb")==MODEL,"需要未安装灯控的原版 Walk 工程")
    require(editor.name.lower()=="unrealeditor.exe" and editor.is_file(),"缺少 UE 编辑器")
    require(digest(asset)==json.loads(asset.with_name("report.json").read_bytes())["controls_sha256"],
            "灯控组件校验不符")
    labels=[n["name"] for n in read_glb(asset)[0]["nodes"] if "mesh" in n]
    require(len(labels)==len(set(labels)) and not any(n.upper().startswith("SOCKET_") for n in labels),
            "灯控名称重复或与 UE 挂点冲突")
    prepare(walk,project)
    for name in ("walk.json","route.json","lit-glass.json"):
        if (walk/name).exists():
            shutil.copyfile(walk/name,project/name)
    shutil.copyfile(asset,project/"SourceArt/controls.glb")
    env=dict(environment(project),YF_SWITCH_ROOT=str(project),YF_SWITCH_LABELS=json.dumps(labels),
             YF_LIGHTS=json.dumps(CONFIG["lamps"]))
    env.pop("PYTHONPATH",None)
    script=Path(__file__).with_name("ue_controls.py").resolve()
    subprocess.run([editor,project/"YFShore.uproject","/Game/Walk","-RenderOffscreen",
                    "-NoSplash","-unattended","-NoSound","-NoP4",f"-ExecutePythonScript={script}"],
                   env=env,cwd=editor.parent,timeout=480,check=True)
    require(json.loads((project/"controls.json").read_bytes())["labels"]==sorted(labels),"灯控验收未完成")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base",type=Path)
    parser.add_argument("dest",type=Path)
    parser.add_argument("--hdr",type=Path)
    parser.add_argument("--walk",type=Path)
    parser.add_argument("--project",type=Path)
    parser.add_argument("--editor",type=Path)
    args=parser.parse_args()
    project=(args.walk,args.project,args.editor)
    if any(project) and not all(project):
        parser.error("--walk、--project 和 --editor 需要一起使用")
    build(args.base,args.dest,args.hdr)
    if args.walk:
        install(args.dest/"controls.glb",*project)
