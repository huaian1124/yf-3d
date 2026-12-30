"""验证交付湖屋的支点、通行范围、远岸几何及 UE 交互记录。"""
import argparse
import json
import math
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills/yf-3d/scripts"))
from audit import audit
from cleanup import digest
from review import mesh_array
from studio import read_glb

parser = argparse.ArgumentParser()
parser.add_argument("source",type=Path)
parser.add_argument("--interaction",type=Path)
args=parser.parse_args()
path=args.source/"model.glb"
report=json.loads((args.source/"report.json").read_bytes())
assert digest(path)==report["model_sha256"] and report["room"]["lookout"]
scene,data=read_glb(path)
nodes={n["name"]:n for n in scene["nodes"] if "mesh" in n}
assert len(nodes)==sum("mesh" in n for n in scene["nodes"])


def coords(name):
    n=nodes[name]
    p=scene["meshes"][n["mesh"]]["primitives"][0]
    assert "rotation" not in n and "scale" not in n
    return mesh_array(scene,data,p["attributes"]["POSITION"])+np.array(n.get("translation",0))


contacts=["rim_0","rim_4","temple_3","temple_7"]
result=audit(path,[(name,"binding_822") for name in contacts])
assert len(result["checked_contacts"])==4
assert not any(x["type"] in ("gap","overlap","unchecked_contact") for x in result["issues"])
top=coords("binding_822")[:,1].max()
gaps={}
for name in contacts:
    pos=coords(name)
    delta=(pos[:,1].min()-top)*1000
    assert -.001<=delta<.05
    # 封面旋转 12°，四个落点均应位于封面内部。
    x,_,z=pos[pos[:,1].argmin()]
    assert math.hypot(x+.32,z+.74)<.137
    gaps[name]=round(float(delta),5)
last=coords("deck_231")[:,0].min()
for i in range(90):
    pos=coords(f"landing_{i}")
    assert abs(last-pos[:,0].max()-.005)<.00001
    assert abs(pos[:,1].max())<1e-6 and abs(np.ptp(pos[:,2])-(2 if i<40 else 6.4))<1e-5
    last=pos[:,0].min()
assert abs(last+31.6975)<.00001
trees = [n for name,n in nodes.items() if name.startswith("headland_fir_")]
models = {n["mesh"] for n in trees}
assert len(models)==4 and len(trees)==report["ridge_trees"]==568
for model in models:
    primitive=scene["meshes"][model]["primitives"][0]
    pos=mesh_array(scene,data,primitive["attributes"]["POSITION"])
    assert np.isfinite(pos).all() and pos[:,1].min()<=.002 and pos[:,1].max()>.97
    assert scene["accessors"][primitive["indices"]]["count"]//3 <= 3300
changes=[]
for name in ("cape_110","cape_111"):
    points=coords(name)
    assert points[:,1].min()<-.82<points[:,1].max()
    x,y,z=points[points[:,1].argmax()]
    # 同一峰顶在两个沿桥视点的水平角变化，全景上的固定特征不会出现这种变化。
    directions=[math.degrees(math.atan2(z,eye-x)) for eye in (-12.3,-22.3)]
    delta=abs(directions[0]-directions[1])
    assert delta>1.
    changes.append(round(delta,3))
if "ridges_sha256" in report:
    assert digest(args.source/"ridges.glb")==report["ridges_sha256"]
    angles=[]
    for name in ("ridge_0","ridge_1"):
        p=scene["meshes"][nodes[name]["mesh"]]["primitives"][0]
        points=coords(name)
        assert np.isfinite(points).all() and points[:,1].min()<-.82
        assert points[:,1][abs(points[:,2])>79].max()<-.82
        xyz=points[points[:,1].argmax()]
        x,y,z=xyz
        for key in ("TEXCOORD_0","TANGENT"):
            channel=mesh_array(scene,data,p["attributes"][key])
            assert len(channel)==len(points) and np.isfinite(channel).all()
        assert np.allclose(np.linalg.norm(channel[:,:3],axis=1),1,atol=.0001)
        assert np.all(np.abs(channel[:,3])==1)
        assert scene["accessors"][p["indices"]]["count"]//3<22000
        # 固定朝向，在两个实际可达的观察点检查同一峰顶的水平角变化。
        delta=abs(math.degrees(math.atan2(z,-12.3-x)-math.atan2(z,-30-x)))
        assert delta>1 and 0<y<40
        angles.append(round(delta,3))
    print("双层山脊峰顶视差（度）",angles)
if args.interaction:
    live=json.loads(args.interaction.read_bytes())
    assert live["done"] and live["fast"] and len(live["events"])==8
    for name,near,on,off in live["events"]:
        assert name==near
        if name.endswith("Lamp"):
            assert on is True and off is False
        elif name=="Gate":
            assert on==0 and off==1
        else:
            assert on==[name,"View_"+name] and off==[None,"YF_Walker"]
print(json.dumps(dict(contact_mm=gaps,parallax_deg=changes,added_deck_m2=8*2+10*6.4,
                      nodes=len(nodes),meshes=len(scene["meshes"]))))
