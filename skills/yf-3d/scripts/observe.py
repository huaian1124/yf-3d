"""标准湖屋的交互锚点、视线选择和观察范围。UE 坐标单位为厘米。"""
import json
import math
from pathlib import Path

CONFIG = json.loads((Path(__file__).resolve().parents[1]/"assets/observe.json").read_bytes())
SPOTS = CONFIG["spots"]


def anchors(equipped):
    if not equipped:
        return SPOTS
    result=SPOTS.copy()
    for name,item in CONFIG["switches"].items():
        center=[a+4*item["scale"]*b for a,b in zip(item["base"],item["axis"])]
        result[name]=[*center,*SPOTS[name][3:]]
    return result


def blocked(start, end, label, slide):
    """沿有限线段裁剪。透光的玻璃也能挡住手的操作。"""
    for name,(lo,hi) in CONFIG["barriers"].items():
        if name=="slider_73" and label=="Gate":
            continue
        enter,leave=0.,1.
        for i in range(3):
            offset=157.5*slide if name=="slider_73" and i==1 else 0.
            a,b=lo[i]+offset,hi[i]+offset
            delta=end[i]-start[i]
            if abs(delta)<1e-8:
                if not a<=start[i]<=b:
                    break
                continue
            t=(a-start[i])/delta
            u=(b-start[i])/delta
            enter=max(enter,min(t,u))
            leave=min(leave,max(t,u))
            if enter>leave:
                break
        else:
            if enter<1 and leave>0:
                return name
    return None


def pick(pos, forward, spots=SPOTS, slide=1.):
    best, score = None, -2.
    for name,(x,y,z,reach,_) in spots.items():
        dx,dy,dz = x-pos[0],y-pos[1],z-pos[2]
        distance = math.hypot(dx,dy)
        if distance >= reach:
            continue
        switch=CONFIG["switches"].get(name) if spots is not SPOTS else None
        if switch and sum(d*v for d,v in zip((dx,dy,dz),switch["axis"]))>=0:
            continue
        # 只有旧场景的虚拟灯控与门区在中心放宽方向条件。
        dot = (dx*forward[0]+dy*forward[1]+dz*forward[2])/max(.01,math.hypot(dx,dy,dz))
        if distance<24 and not switch and (name=="Gate" or name.endswith("Lamp")):
            dot=1.
        rank = dot-.18*distance/reach
        if dot>=CONFIG["minDot"] and rank>score and not blocked(pos,(x,y,z),name,slide):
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
