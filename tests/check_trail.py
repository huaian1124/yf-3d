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
# 保留眼镜、座位和望远镜的停留，在连续行进的四个路标两侧检查速度。
for t in (8.6,10.4,14.4,18.4):
    x=pose(t)[0]
    a=(x-pose(t-.001)[0])*1000
    b=(pose(t+.001)[0]-x)*1000
    assert min(abs(a),abs(b))>80 and abs(a-b)<1.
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
    assert "scale_trace" not in r
    path.write_text("FrameTime,DynamicResolutionPercentage\n"+"10,80\n"*700+"10,100\n"*700)
    r=summarize(path,realtime=True)
    assert (r["scale_min"],r["scale_max"],len(r["scale_trace"]))==(80,100,1400)
    path.write_text("FrameTime,DynamicResolutionPercentage\n"+"10,NaN\n"*1400)
    assert "scale_trace" not in summarize(path,realtime=True)
    # 预热结束后的首秒有更长的启动帧，路线定位仍应选中后续流送等待。
    assert "signals" not in r
    path.write_text("FrameTime,GPUTime,Exclusive/GameThread/EventWait/RenderAssetStreaming,GPUMem/LocalUsedMB\n"
                    +"10,4,0,100\n"*50+"510,5,0,102\n"+"10,4,,98\n"*49+"444,5,439,109\n"+"10,4,0,102\n"*1400)
    r=summarize(path,90,preroll=True,realtime=True)
    peak=r["route_peaks"][0]
    assert r["first_second_peak_ms"]==510 and peak["frame"]==51 and peak["at_ms"]==1000
    assert peak["stream"]==439 and peak["gpu_ms"]==5 and peak["vram"]==109
    assert r["signals"]["stream"][1] is None and len(r["signals"]["stream"])==r["frames"]
    assert r["counter_peaks"]["vram"]==109 and len(r["route_peaks"])==1
print("全程路线、交互、余量与 GPU、等待统计通过")
