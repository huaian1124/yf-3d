"""标准湖屋的完整体验路线。坐标与角度使用 UE 的厘米制和视点约定。"""
import json
import math
from pathlib import Path

TRAIL = json.loads((Path(__file__).resolve().parents[1]/"assets/trail.json").read_bytes())
SECONDS = TRAIL["points"][-1][0]


def velocity(i):
    # 保留真正的停留点，经过门口和桥面时保持速度连续，不在每个路标前刹停。
    points = TRAIL["points"]
    if i == 0 or i == len(points)-1:
        return [0.]*4
    a,b,c = points[i-1:i+2]
    result = []
    for k in range(1,5):
        left = (b[k]-a[k])/(b[0]-a[0])
        right = (c[k]-b[k])/(c[0]-b[0])
        result.append(2*left*right/(left+right) if left*right>0 else 0.)
    return result


TRAIL["velocity"] = [velocity(i) for i in range(len(TRAIL["points"]))]


def pose(seconds):
    points = TRAIL["points"]
    t = max(0.,min(SECONDS,seconds))
    for i,(a,b) in enumerate(zip(points,points[1:])):
        if t <= b[0]:
            f = (t-a[0])/(b[0]-a[0])
            s = f*f*(3-2*f)
            u,v = TRAIL["velocity"][i:i+2]
            span = f*(1-f)*(b[0]-a[0])
            return tuple(x+(y-x)*s+span*((1-f)*du-f*dv)
                         for x,y,du,dv in zip(a[1:],b[1:],u,v))


def view(seconds):
    return next((name for start,end,name in TRAIL["views"] if start<=seconds<end),None)


def complete(points):
    """实测相机依次进入检查区，排除停在室内或遗漏交互视角的记录。"""
    if not points:
        return False
    samples = iter(points)
    for x,y in [(65,278),(-21,-46),(-344,0),(-1360,0),(-2260,0),(-2670,-245),(-3145,172),(-2950,0)]:
        if not any(math.hypot(px-x,py-y)<12 for px,py,_ in samples):
            return False
    return True
