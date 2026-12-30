"""验证眼前目标、相机约束、复位与 UE 游戏进程的交互记录。"""
import argparse
import json
import math
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills/yf-3d/scripts"))
from observe import CONFIG, SPOTS, constrain, demonstration, fov, pick
from trail import TRAIL, pose

parser=argparse.ArgumentParser()
parser.add_argument("--events",type=Path)
parser.add_argument("--model",type=Path)
args=parser.parse_args()
if args.model and not args.events:parser.error("--model 需要 UE 测试记录 --events")
for name,(x,y,z,reach,_) in SPOTS.items():
    pos=(x+100,y,155)
    norm=math.hypot(100,z-155)
    axis=(-100/norm,0,(z-155)/norm)
    assert pick(pos,axis)==name,name
    assert pick(pos,tuple(-a for a in axis))!=name
    assert pick((x+reach+1,y,z),(-1,0,0))!=name
for start,end,key in TRAIL["views"]:
    x,y,az,el=pose(start)
    a,b=map(math.radians,(az,el))
    assert pick((x,y,155),(math.cos(a)*math.cos(b),math.sin(a)*math.cos(b),math.sin(b)))==key
    assert demonstration(key,start)==(0,0,1)
    assert demonstration(key,end)==tuple(CONFIG["moves"][key])
assert constrain("Scope",145,95,4)==(65,22,2.5)
assert constrain("SeatB",-175,-65,.2)==(-108,-40,1)
assert math.isclose(fov(25,1),25) and fov(25,2)<fov(25,1)<fov(25,.5)
# 最低环绕视角仍应位于书面上方。
a=math.atan2(13.4,math.hypot(11,28))-math.radians(constrain("Read",0,90,1)[1])
assert 59.6+math.hypot(11,28,13.4)*math.sin(a)>57.4
if args.events:
    events=json.loads(args.events.read_bytes())
    assert events.pop("done") and events.keys()==SPOTS.keys()
    for key,row in events.items():
        assert row["away"] is None and row["near"]==key
        if key=="Gate":
            assert row["enter"]==0 and row["exit"]==1
        elif key.endswith("Lamp"):
            assert row["enter"] is True and row["exit"] is False
        else:
            before,after=row["enter"],row["turn"]
            assert before[:2]==[key,"View_"+key] and after[:2]==before[:2]
            assert before[2:4]!=after[2:4] and row["reset"]==before and row["exit"]=="YF_Walker"
            assert (after[4]<before[4])==(key in ("Scope","Read"))
            assert (after[5]!=before[5])==(key=="Read")
print("通过八处交互的方向、距离、观察边界和状态检查")
if args.model:
    import numpy as np
    from studio import read_glb
    from review import mesh_array

    scene,data=read_glb(args.model)
    parts=[node for node in scene["nodes"] if node.get("name","").startswith(
        ("rim_","optic_","hinge_","temple_","bridge_"))]
    assert len(parts)==9 and all(set(n)=={"name","mesh"} for n in parts)
    points=np.concatenate([mesh_array(scene,data,
        scene["meshes"][n["mesh"]]["primitives"][0]["attributes"]["POSITION"]) for n in parts])
    points=points[:,[0,2,1]]*100
    anchor=np.array(SPOTS["Read"][:3])
    _,_,az,el,base,eye=events["Read"]["enter"]
    offset=np.array(eye)-anchor

    def frame_margin(pan,tilt,zoom):
        # 16:9 水平视场。把实际网格逐点投到相机上，负值表示画面外裁切。
        a,b=map(math.radians,(pan,tilt))
        d=math.atan2(offset[1],offset[0])+a
        e=math.asin(offset[2]/np.linalg.norm(offset))-b
        pos=anchor+np.linalg.norm(offset)*np.array([math.cos(e)*math.cos(d),
            math.cos(e)*math.sin(d),math.sin(e)])
        yaw,pitch=map(math.radians,(az+pan,el+tilt))
        forward=np.array([math.cos(yaw)*math.cos(pitch),math.sin(yaw)*math.cos(pitch),math.sin(pitch)])
        right=np.array([-math.sin(yaw),math.cos(yaw),0.])
        rays=points-pos
        depth=rays@forward
        assert depth.min()>10
        half=depth*math.tan(math.radians(fov(base,zoom)/2))
        return min((1-np.abs(rays@right)/half).min(),
                   (1-np.abs(rays@np.cross(forward,right))*16/9/half).min())/2

    margins=[frame_margin(*demonstration("Read",i/120)) for i in range(450,721)]
    assert frame_margin(32,-12,1.15)<0 and min(margins)>0
    print(json.dumps(dict(vertices=len(points),samples=len(margins),min_margin=round(float(min(margins)),5),
                          old_margin=round(float(frame_margin(32,-12,1.15)),5))))
