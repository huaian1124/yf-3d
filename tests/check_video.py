"""检查视频断点、运动参数、时间轴与错误返回。需要 FFmpeg、WebGL 和可用的 Bob。"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument("--skill",type=Path,default=root/"skills/yf-3d")
args=parser.parse_args()
scripts=args.skill.resolve()/"scripts"
sys.path.insert(0,str(scripts))
from video import timeline,load_rig,tool

assert timeline(b'frame/frames+t+time # frame',8,13,30)==b'(frame+8)/13+((frame+8)/30.0)+time # frame'
assert timeline(b'render(frames=5) print("frame")',1,3,30)==b'render(frames=5) print("frame")'
with tempfile.TemporaryDirectory() as tmp:
    wd=Path(tmp)
    source=wd/"相机 A.pipe"
    source.write_text("""a = 360*frame/frames
base = box(1,0.8,0.15) | mat("steel")
dial = box(0.6,0.25,0.2,z0=0.075) | rot(0,0,a) | mat("brass")
camera((2,-2,2),(0,0,0),fov=35)
""",encoding="utf8")
    cache=wd/"cache"
    rig=wd/"rig.json"
    rig.write_text('{"dial":{"move":[0,0,0.5],"turns":1}}')
    def run(name,*options,fail=False):
        dest=wd/name
        proc=subprocess.run([sys.executable,"-X","utf8",scripts/"render.py",source,dest,
            "--size","240","180","--spp","4","--mp4","--video-size","320","240","--seconds","0.5",
            "--resume",cache,*options],capture_output=True,encoding="utf8")
        if fail:
            assert proc.returncode!=0 and not dest.exists(),proc.stdout
            return
        assert proc.returncode==0,proc.stderr
        report=json.loads((dest/"report.json").read_bytes())["video"]
        frames=subprocess.check_output([tool("ffmpeg"),"-v","error","-i",dest/"motion.mp4",
            "-map","0:v","-f","framemd5","-"]).splitlines()
        hashes=[line.split(b",")[-1] for line in frames if not line.startswith(b"#")]
        assert len(hashes)==report["frames"] and len(set(hashes))>4
        assert report["audit"]["decoded"]==len(hashes)
        return report

    opts=["--shot","explode","--rig",rig,"--web"]
    first=run("first",*opts,"--keep-frames")
    assert first["fps"]==60 and first["frames"]==30 and first["resumed"]==0
    pages=(wd/"first/viewer.html").read_text("utf8")
    assert "__RIG__" not in pages and "播放拆装" in pages
    frames=sorted(cache.rglob("*.jpg"))
    frames[1].write_bytes(b"bad")
    assert run("repair",*opts, "--encoder","libx264","--keep-frames")["resumed"]==29
    final=run("resume",*opts)
    assert final["resumed"]==30
    from cleanup import accepted
    assert bool(list(cache.rglob("*.jpg"))) != accepted(final["audit"],30)
    native=run("native","--shot","timeline","--video-spp","2")
    assert native["fps"]==60 and native["frames"]==30 and native["resumed"]==0
    slower=run("compat",*opts,"--fps","30")
    assert slower["fps"]==30 and slower["frames"]==15 and slower["resumed"]==0
    assert run("drive","--shot","mechanism","--rig",rig,"--fps","60")["frames"]==30
    assert run("fast",*opts,"--fps","120")["frames"]==60
    assert run("ninety","--shot","timeline","--video-spp","2","--fps","90")["frames"]==45
    run("odd","--video-size","321","240",fail=True)
    run("no-rig","--shot","mechanism",fail=True)
    for bad in [{"other":{}},{"dial":{"axis":[0,0,0]}},{"dial":{"turns":True}},{"dial":{"color":"not-a-color"}}]:
        rig.write_text(json.dumps(bad))
        try:
            load_rig(rig,["base","dial"])
        except SystemExit:
            continue
        raise AssertionError(bad)
print("通过拆装、断点修复、CPU 编码、Bob 时间轴、默认 60 FPS、30/90/120 FPS与联动和参数检查")
