"""核对落地和承托，检查新物件与原室内几何的相交。"""
from pathlib import Path
import sys,json
from mathutils.bvhtree import BVHTree
from mathutils import Quaternion,Vector
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills/yf-3d/scripts"))
from studio import read_glb
from review import values
scene,raw=read_glb(Path(sys.argv[-2]))
def coords(node):
    x,y,z,w=node.get("rotation",[0,0,0,1])
    q=Quaternion((w,x,y,z))
    t=Vector(node.get("translation",[0,0,0]))
    vs,fs=[],[]
    for p in scene["meshes"][node["mesh"]]["primitives"]:
        ids=[j[0]+len(vs) for j in values(scene,raw,p["indices"])]
        fs.extend(zip(*[iter(ids)]*3))
        vs.extend(q @ Vector(v)+t for v in values(scene,raw,p["attributes"]["POSITION"]))
    return vs, BVHTree.FromPolygons(vs,fs,all_triangles=True)
parts={}
for n in scene["nodes"]:
    if "mesh" not in n or n.get("name","").startswith("shore_"):
        continue
    if n.get("name","").startswith("sr_") or n["name"].split("_")[0] in ("wall","batten","lamp","floor","bench","book","annex","shelf","mirror","sofa","trim","globe"):
        parts[n["name"]]=coords(n)
new={k:v for k,v in parts.items() if k.startswith("sr_")}
assert set(new) == {"sr_orchid_0", "sr_stand_0", "sr_reeds_0", "sr_reeds_1"}
out={}
for name,(verts,mesh) in new.items():
    hits={key:len(pairs) for key,(_,other) in parts.items() if key!=name and (pairs:=mesh.overlap(other))}
    lo=[min(p[i] for p in verts) for i in range(3)]
    hi=[max(p[i] for p in verts) for i in range(3)]
    print(name,hits,lo,hi)
    out[name]=dict(contacts=hits,lo=lo,hi=hi)
for name,support in (("sr_orchid_0","sr_stand_0"),("sr_reeds_1","bench_628")):
    gap=1000*min(parts[support][1].find_nearest(v)[3] for v in parts[name][0])
    out[name]["gap_mm"]=round(gap,5)
    print(name,"gap",gap)
    assert gap < 0.10, (name,gap)
assert not out["sr_orchid_0"]["contacts"]
assert out["sr_stand_0"]["lo"][1] == 0
for key in out["sr_stand_0"]["contacts"]:
    assert key.startswith("floor_") and max(v.y for v in parts[key][0]) < 0.00001
for name in ("sr_reeds_0","sr_reeds_1"):
    assert all(k.startswith("sr_reeds_") or k == "bench_628" for k in out[name]["contacts"])
assert out["sr_reeds_1"]["lo"][1] >= .475 - .00001
Path(sys.argv[-1]).write_text(json.dumps(out,indent=2),encoding="utf8")
