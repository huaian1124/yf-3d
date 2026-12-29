"""在已验收的标准湖屋上用 Bob 增建观景台、双岬与支承正确的眼镜。"""
import argparse
import json
import math
from pathlib import Path
import random
import shutil
import tempfile

from cleanup import digest
from planner import require
from render import bob, web
from html import escape
from review import mesh_array, uv_precision
from room import spectacles
from simready_scene import merge_meshes
from studio import read_glb, write_glb


def fir(index):
    """用一根渐细树干和交错侧枝构造可实例化的针叶树，单位树高约 1 m。"""
    rng = random.Random(5260 + index)
    lean = rng.uniform(-.048,.048)
    def stem(z):
        return (lean*z*z, .014*math.sin(z*5)*z, z)

    trunk = [tuple(round(v,5) for v in stem(i/5)) for i in range(6)]
    pieces = [f"tube({trunk},r=[.02,.016,.012,.009,.005,.0015],segs=7)"]

    def spray(origin, angle, length, width, lift):
        # 枝簇沿径向收梢。左右的偏移和垂度不同，保留枝间透光的间隙。
        x,y,z = origin
        c,s = math.cos(angle),math.sin(angle)
        def point(t, side, up):
            return (round(x+c*t*length-s*side*width,5),
                    round(y+s*t*length+c*side*width,5),
                    round(z+lift*t+width*up,5))
        rings = [[point(0,0,0)]]
        for t,w in ((.31,.82),(.69,1.)):
            rings.append([point(t,-w,rng.uniform(-.51,.05)),point(t,0,-.48),
                          point(t,w,rng.uniform(-.42,.12)),point(t,0,rng.uniform(.65,1.14))])
        rings.append([point(1,0,.33)])
        pieces.append(f"loft({rings})")

    count = (56,62,66,72)[index]
    for n in range(count):
        t = (n+rng.random())/count
        h = (.17,.10,.23,.12)[index]
        z = h+(.995-h)*t
        a = n*2.39996+rng.uniform(-.25,.25)
        length = (.23,.19,.255,.205)[index]*(1-t)**.66*rng.uniform(.77,1.27)+.013
        width = length*rng.uniform(.19,.32)
        lift = length*(.68*t-.27+rng.uniform(-.22,.23))
        x,y,_ = stem(z)
        spray((x,y,z),a,length,width,lift)
        if t < .86:
            for sign in (-1,1):
                f = rng.uniform(.27,.58)
                start = (x+length*f*math.cos(a),y+length*f*math.sin(a),z+lift*f)
                spray(start,a+sign*rng.uniform(.52,.96),length*rng.uniform(.38,.66),
                      width*.62,lift*.36+rng.uniform(-.018,.031))
    return "join(["+",".join(pieces)+"])"


def build(top):
    lines, plants = [], []
    colors = {"bronze": 'color="#765034",metallic=.76,roughness=.28',
              "glass": 'color="#d7edff",transmission=.95,roughness=.035,ior=1.47',
              "wood": 'color="#835a39",roughness=.72',
              "iron": 'color="#313635",metallic=.68,roughness=.41',
              "brass": 'color="#d19c57",metallic=.81,roughness=.27',
              "hill": 'color="#546037",roughness=.95'}

    def part(name, shape, at, color):
        move = ",".join(f"{v:.7f}" for v in at)
        lines.append(f"{name}_{len(lines)} = {shape} | move({move}) | mat({colors[color]})")

    for entry in spectacles(-.32, .74, top):
        part(*entry)

    def beam(pos, size, color="wood"):
        part("jetty", f"box{size}", pos, color)

    # 原栈桥在 -13.7 m 结束。新桥和宽台都在同一标高，承重梁向下接入水中。
    for sign in (-1, 1):
        for mid, length, offset, count in [(-17.7,8,.93,5),(-26.7,10,3.13,7)]:
            beam((mid,sign*offset,-.19),(length,.14,.20))
            for j in range(count):
                x = mid-length/2+.07+j*(length-.14)/(count-1)
                part("pile","cyl(.064,2.32,segs=16)", (x,sign*offset,-.21),"wood")
                part("collar","cyl(.069,.04,segs=20)", (x,sign*offset,.95),"brass")
            for h in (.43,.91):
                beam((mid,sign*offset,h),(length,.048,.055),"iron")
        for h in (.43,.91):
            beam((-21.78,sign*2.03,h),(.048,2.20,.055),"iron")
        for i in range(4):
            beam((-26.7,sign*(2.32+i*.132),.437),(2.22,.122,.046))
        for i in range(3):
            beam((-26.7,sign*2.82,.59+i*.13),(2.22,.045,.116))
        for x in (-27.52,-25.88):
            beam((x,sign*2.51,.207),(.105,.53,.414),"iron")
            beam((x,sign*2.87,.47),(.082,.065,.94),"iron")
    for y in (-2.04,-1.,0,1.,2.04):
        part("pile","cyl(.06,2.32,segs=16)",(-31.62,y,-.21),"wood")
    for h in (.43,.91):
        beam((-31.62,0,h),(.048,6.26,.055),"iron")
    for x in (-23.,-26.7,-30.4):
        beam((x,0,-.19),(.17,6.1,.2),"wood")
    part("scope","cyl(.17,.06,segs=36)",(-30.9,-1.72,.03),"iron")
    part("scope","cyl(.052,1.35,segs=32)",(-30.9,-1.72,.73),"brass")
    part("scope","cyl(.094,.62,segs=48) | rot(0,90,0)",(-30.9,-1.72,1.43),"iron")
    for sign in (-1,1):
        part("scope","pipe(.104,.078,.06,segs=48) | rot(0,90,0)",(-30.9+sign*.31,-1.72,1.43),"brass")

    # 两侧山嘴错开，中央保留通往全景远山的视线。种植点取自同一放样截面。
    rng = random.Random(525)
    trees = []
    forest = random.Random(931)
    for side in (-1,1):
        rings = []
        for j in range(85):
            y = side*(5+j*1.1)
            edge = -62 - 10*math.cos(j*.093+side) - 3.1*math.sin(j*.38) - 2.9*rng.random()
            h = (6.2+2.6*math.sin(.24*j+side)+1.5*math.cos(.57*j)+rng.uniform(-.8,.8))
            fade = min(1,j/17,(84-j)/10)
            ridge = [(edge+2,-1.9),(edge,-.82),(edge-2,.05*h-.52),
                     (edge-5,.24*h),(edge-9,.45*h),(edge-14,.72*h),
                     (edge-20,h),(edge-25,.88*h),(edge-33,.64*h),(edge-50,-1.9)]
            ring = [(round(x,4),round(y,4),round(-1.9+(z+1.9)*fade,4)) for x,z in ridge]
            rings.append(ring)
            if not 2<=j<=82:
                continue
            for idx in (2,3,4,5,6,7,8):
                x,py,z = ring[idx]
                if idx==2 and j%2==0:
                    plants.append(("rock_moss_set_01",x,-py,z-.14,rng.uniform(.8,1.65),rng.random()*math.pi))
                if z<-.64:
                    continue
                if idx<5 and rng.random()<.58:
                    plants.append(("shrub_03",x,-py,z-.09,rng.uniform(2,4),rng.random()*math.pi))
                if idx>=3 and forest.random()<(.42 if idx in (3,8) else .74):
                    size = forest.uniform(2.1,6.5)*(.58+.42*fade)
                    trees.append((forest.randrange(4),x,z-.09,-py,size,forest.random()*math.pi))
        part("cape", f"loft({rings}) | smooth(angle=55)", (0,0,0), "hill")
    # 远景树用交错的针叶轮生层。四种原型复用同一几何缓冲，降低远岸绘制负担。
    for index, color in enumerate(("233b30","344b32","445439","2f4236")):
        colors["pine"] = f'color="#{color}",roughness=.96'
        part("fir", fir(index), (0,0,0), "pine")
    return ("\n".join(lines)+"\n").encode(), plants, trees


def expand(base, dest, hdr=None):
    """只接受已核验的 v5.21 标准湖屋。构造新目录，不改原始交付。"""
    import numpy as np

    report = json.loads((base/"report.json").read_bytes())
    model = base/"model.glb"
    dest=dest.resolve()
    require(not dest.exists() and digest(model) == report["model_sha256"] ==
            "6123f8e5417ebb80ff3c0ec88081a0aab8e175d10ca68623ef87f1a52b3e18f9",
            "需要原始 v5.21 湖屋与新输出目录")
    room = report["room"]
    require(room["size"] == [6.6,6.4,3.3] and room["shore"]["length"] == 10.4, "湖屋尺寸不符")
    scene, raw = read_glb(model)
    buf = bytearray(raw)
    nodes = {n["name"]:n for n in scene["nodes"] if "mesh" in n}

    def primitive(name):
        return scene["meshes"][nodes[name]["mesh"]]["primitives"][0]

    top = mesh_array(scene, raw, primitive("binding_822")["attributes"]["POSITION"])[:,1].max()
    source, plants, trees = build(float(top))
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work = Path(tmp)/"lake"
        work.mkdir()
        (work/"extension.pipe").write_bytes(source)
        extra = Path(tmp)/"extension.glb"
        result = bob(source,work,"--scene","--out",extra.resolve())
        require(not result["warnings"] and all(p["watertight"] for p in result["parts"].values()),
                "扩建网格未闭合或存在建模警告")
        asset, data = read_glb(extra)
        _, ids, _, _ = merge_meshes(scene,buf,asset,data,"")
        active = scene["scenes"][scene["scene"]]["nodes"]

        def add(name, mesh, **props):
            active.append(len(scene["nodes"]))
            scene["nodes"].append(dict(name=name,mesh=mesh,**props))

        def channel(array, kind):
            binary = array.astype("<f4").tobytes()
            scene["bufferViews"].append(dict(buffer=0,byteOffset=len(buf),byteLength=len(binary),target=34962))
            buf.extend(binary)
            scene["accessors"].append(dict(bufferView=len(scene["bufferViews"])-1,componentType=5126,
                                           type=kind,count=len(array)))
            return len(scene["accessors"])-1

        # 沿用原封面上方的五个槽位，不改其他对象的节点号。
        for i, index in enumerate(ids):
            m = scene["meshes"][index]
            name = m["name"]
            if name.startswith("fir_"):
                continue
            if i < 5:
                slot = nodes[f"table_{844+i}"]
                scene["meshes"][slot["mesh"]] = m
                slot["name"] = name
            else:
                add(name,index-5)
        del scene["meshes"][ids[0]:ids[0]+5]
        for m in scene["meshes"][ids[0]:]:
            if not m["name"].startswith(("cape_", "jetty_", "pile_")):
                continue
            p = m["primitives"][0]
            if m["name"].startswith("jetty") and scene["materials"][p["material"]]["pbrMetallicRoughness"]["metallicFactor"] > .5:
                continue
            attrs = p["attributes"]
            xyz = mesh_array(scene,buf,attrs["POSITION"]).astype(float)
            normals = mesh_array(scene,buf,attrs["NORMAL"]).astype(float)
            hill = m["name"].startswith("cape_")
            p["material"] = primitive("bank_76" if hill else "deck_78")["material"]
            axis = np.argmax(abs(normals),axis=1)
            u = np.eye(3)[(axis+1)%3]
            v = np.cross(normals,u)
            v /= np.linalg.norm(v,axis=1)[:,None]
            u = np.cross(v, normals)
            u /= np.linalg.norm(u,axis=1)[:,None]
            if hill:
                uv = xyz @ np.array([[1,.07],[.35,-.14],[.08,1]]) / 4
                u = np.cross([.07,-.14,1],normals)
                u /= np.linalg.norm(u,axis=1)[:,None]
            else:
                uv = np.column_stack(((xyz*u).sum(1),(xyz*v).sum(1)))/2
            uv -= np.round((uv.min(0)+uv.max(0))/2)
            attrs["TEXCOORD_0"] = channel(uv,"VEC2")
            attrs["TANGENT"] = channel(np.column_stack((u,np.ones(len(u)))),"VEC4")

        # 相同尺寸的原木板复用纹理与网格，接缝仍为 5 mm。
        for i in range(90):
            ref = f"deck_{78+3*(i%18 if i>=40 else 19+i%33)}"
            board = mesh_array(scene,raw,primitive(ref)["attributes"]["POSITION"])[:,0]
            center = float((board.min()+board.max())/2)
            add(f"landing_{i}",nodes[ref]["mesh"],translation=[-13.8-.2*i-center,0,0])
        for j,(kind,x,z,y,scale,angle) in enumerate(plants):
            ref=next(n for n in nodes if n.startswith(f"shore_{kind}_0_"))
            add(f"headland_{j}",nodes[ref]["mesh"],translation=[x,y,z],
                rotation=[0,math.sin(angle),0,math.cos(angle)],scale=[scale]*3)
        for j,(kind,x,y,z,height,yaw) in enumerate(trees):
            width = height*(.82+.36*abs(math.sin(7*yaw)))
            add(f"headland_fir_{j}",ids[-4+kind]-5,translation=[x,y,z],
                rotation=[0,math.sin(yaw),0,math.cos(yaw)],scale=[width,height,width])
        report["ridge_trees"]=len(trees)
        scene["buffers"][0]["byteLength"] = len(buf)
        room["lookout"] = True
        report.update(uv_precision=uv_precision(scene,buf), base_sha256=report["model_sha256"])
        write_glb(work/"model.glb", scene, buf)
        report["model_sha256"] = digest(work/"model.glb")
        (work/"report.json").write_text(json.dumps(report,indent=2),"utf8")
        for filename in ("CREDITS.txt","LICENSE.txt"):
            shutil.copyfile(base/filename,work/filename)
        if hdr:
            page = work/"viewer.html"
            web(page, work/"model.glb", "湖畔 · 观景台", {}, room, hdr)
            with page.open("a",encoding="utf8") as f:
                f.write("\n<!-- "+escape((work/"CREDITS.txt").read_text("utf8")).replace("--","—")+" -->\n")
        work.rename(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--hdr",type=Path,help="使用原场景环境贴图生成离线交互页")
    args = parser.parse_args()
    expand(args.base, args.dest, args.hdr)
