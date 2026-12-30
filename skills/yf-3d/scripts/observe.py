"""标准湖屋的交互锚点、视线选择和观察范围。UE 坐标单位为厘米。"""
import json
import math
from pathlib import Path

CONFIG = json.loads((Path(__file__).resolve().parents[1]/"assets/observe.json").read_bytes())
SPOTS = CONFIG["spots"]


def pick(pos, forward):
    best, score = None, -2.
    for name,(x,y,z,reach,_) in SPOTS.items():
        dx,dy,dz = x-pos[0],y-pos[1],z-pos[2]
        distance = math.hypot(dx,dy)
        if distance >= reach:
            continue
        # 灯与门的开关区域可以从两边使用，站在锚点上时方向不稳定。
        dot = (dx*forward[0]+dy*forward[1]+dz*forward[2])/max(.01,math.hypot(dx,dy,dz))
        if distance<24 and (name=="Gate" or name.endswith("Lamp")):
            dot=1.
        rank = dot-.18*distance/reach
        if dot>=CONFIG["minDot"] and rank>score:
            best,score = name,rank
    return best


def constrain(name, yaw, pitch, zoom):
    limit,low,high,zmin,zmax = CONFIG["limits"]["Seat" if name.startswith("Seat") else name]
    return max(-limit,min(limit,yaw)),max(low,min(high,pitch)),max(zmin,min(zmax,zoom))


def fov(start, zoom):
    return math.degrees(2*math.atan(math.tan(math.radians(start)/2)/zoom))


def demonstration(name, seconds):
    from trail import TRAIL
    start,end,_ = next(v for v in TRAIL["views"] if v[2]==name)
    t = max(0.,min(1.,(seconds-start-.42)/(end-start-.58)))
    s = t*t*(3-2*t)
    yaw,pitch,zoom = CONFIG["moves"][name]
    return constrain(name,yaw*s,pitch*s,1+(zoom-1)*s)
