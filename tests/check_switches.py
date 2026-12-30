"""在交付 GLB 上验证灯控安装、按键行程和可达性。"""
import argparse
import json
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills/yf-3d/scripts"))
from assembly import inspect, solids
from cleanup import digest
from observe import CONFIG, anchors, blocked, pick
from studio import read_glb
from review import mesh_array

parser=argparse.ArgumentParser()
parser.add_argument("model",type=Path,help="含灯控的模型目录")
parser.add_argument("--project",type=Path)
args=parser.parse_args()
root=args.model
record=json.loads((root/"report.json").read_bytes())
assert record["room"]["switches"] and record["controls"]=={"parts":47,"fixtures":5}
for file,field in [("model.glb","model_sha256"),("controls.glb","controls_sha256")]:
    assert digest(root/file)==record[field]
scene,data=read_glb(root/"model.glb")
nodes={n["name"]:n for n in scene["nodes"] if "mesh" in n}
assert len(nodes)==sum('mesh' in n for n in scene['nodes'])


def bounds(name):
    n=nodes[name]
    assert set(n)=={"name","mesh"}
    p=scene["meshes"][n["mesh"]]["primitives"][0]
    v=mesh_array(scene,data,p["attributes"]["POSITION"]).astype(float)[:,[0,2,1]]*100
    return np.array([v.min(0),v.max(0)])


for name,box in CONFIG["barriers"].items():
    np.testing.assert_allclose(bounds(name),box,rtol=0,atol=.001)
items=solids(root/"controls.glb")
assert len(items)==47 and set(items)<=set(nodes)
assert not any(k.upper().startswith("SOCKET_") for k in items)
if args.project:
    r=json.loads((args.project/"controls.json").read_bytes())
    assert r["success"] and sorted(items)==r["labels"] and r["lights"]==CONFIG["lamps"]
    assert digest(args.project/"SourceArt/controls.glb")==record["controls_sha256"]

spots=anchors(True)
def at(pos,name):
    vector=np.subtract(spots[name][:3],pos)
    return pick(pos,vector/np.linalg.norm(vector),spots)


checks=inspect(items,{},.05)
assert not checks["issues"],checks
for key,source in [("ReadLamp",(147,-142,155)),("DeckLamp",(-394,-232,155)),
                   ("WestLamp",(-2175,-29,155))]:
    assert at(source,key)==key
    spec=CONFIG["switches"][key]
    axis=np.array(spec["axis"])
    center=bounds("key_"+key).mean(0)+.6*spec["scale"]*axis
    np.testing.assert_allclose(center,spots[key][:3],atol=.001)
    x,y,z=axis
    for part in ("spring_","key_"):
        name=part+key
        items[name]=items[name].translate(np.array([-x,y,-z])*3.8*spec["scale"])
pressed=inspect(items,{},.05)
assert not pressed["issues"],pressed
assert at((-293,-115,155),"DeckLamp") is None
assert blocked((-293,-115,155),spots["DeckLamp"],"DeckLamp",1)=="pane_72"
assert at((212,-142,155),"ReadLamp") is None
assert blocked((-260,0,155),(-420,0,155),"Read",0)=="slider_73"
assert not blocked((-260,0,155),(-420,0,155),"Read",1)
assert not blocked((-260,0,155),(-420,0,155),"Gate",0)
assert not blocked((-260,0,155),(-263,0,155),"Read",0)
assert blocked((-260,130,155),(-420,130,155),"Read",1)=="pane_70"
assert math.isclose(bounds("housing_DeckLamp")[0,1],bounds("column_520")[1,1],abs_tol=.001)
assert math.isclose(bounds("housing_WestLamp")[0,2],bounds("collar_54")[1,2],abs_tol=.001)
assert math.isclose(bounds("housing_ReadLamp")[1,0],bounds("sleeve_ReadLamp")[0,0],abs_tol=.001)
for i,post in enumerate(["collar_73","collar_30"]):
    assert math.isclose(bounds(f"lanternbase_{i}")[0,2],bounds(post)[1,2],abs_tol=.001)
print(json.dumps(dict(rest=checks,pressed=pressed,barriers=len(CONFIG["barriers"])),ensure_ascii=False))
