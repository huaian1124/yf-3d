"""验证 32 秒路线的物理余量、交互停留、反例与 GPU 数据读取。"""
import csv
import math
from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills/yf-3d/scripts"))
from trail import SECONDS, complete, pose, view
from ue_play import summarize


assert SECONDS == 32
track=[]
hits={}
for i in range(SECONDS*120+1):
    t=i/120
    x,y,yaw,pitch=pose(t)
    # 按实际碰撞球半径 35 cm 检查茶几、门框、桥栏、座椅与镜筒。
    if x>-113:
        assert y>5
    if -385<x<-295:
        assert abs(y)<43
    if -2215<x<-560:
        assert abs(y)<47
    if x<=-2215:
        assert -3120<x and abs(y)<272
        assert x<-2819 or x>-2521 or abs(y)<188
        assert x>-3015 or abs(y-172)>54
    if track:
        assert math.dist((x,y),track[-1][:2])*120<365
    track.append((x,y,yaw))
    key=view(t)
    if key:
        hits.setdefault(key,set()).add((x,y))

assert hits=={"Read":{(-48,48)},"SeatA":{(-2670,-143)},"Scope":{(-2980,159)}}
assert not complete(track)
samples=[(65,278,0),(-21,-46,0),(-344,0,0),(-1360,0,0),(-2260,0,0),
         (-2670,-245,0),(-3145,172,0),(-2950,0,0)]
assert complete(samples)
assert not complete(samples[:4]+samples[5:])
assert not complete(samples[::-1]) and not complete(samples[:-1]) and not complete(None)
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/"sample.csv"
    with path.open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["FrameTime","GPUTime"])
        for i in range(3200):
            writer.writerow([10,9 if i%10==0 else 5])
    r=summarize(path,90,realtime=True,seconds=SECONDS)
    assert r["frames"]==3200 and r["gpu_p99_ms"]==9 and r["gpu_p50_ms"]==5
    assert len(r["gpu_ms"])==len(r["frame_ms"])==3200
print("全程路线、交互、余量与 GPU 统计通过")
