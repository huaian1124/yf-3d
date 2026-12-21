"""验收已安装的 Bob 和可选的 NVIDIA 渲染路径，结果留在临时目录内。"""
import argparse
import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image, ImageSequence

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--rtx", action="store_true")
parser.add_argument("--skill", type=Path, default=root/"skills/yf-3d")
args = parser.parse_args()
entry = args.skill.resolve()/"scripts/render.py"


def run(script, dest, *flags):
    return subprocess.run([sys.executable, "-X", "utf8", entry, script, dest, *flags],
                          capture_output=True, encoding="utf8")


with tempfile.TemporaryDirectory() as tmp:
    source = Path(tmp)/"小样 01.pipe"
    dest = Path(tmp)/"交付 01"
    source.write_text("""sample = box(1,2,3) | mat("copper")
a = radians(360*frame/frames)
camera((8*sin(a),-8*cos(a),5),(0,0,0),fov=35)
""", encoding="utf8")
    options = ["--size","320","240","--spp","16","--web","--gif"]
    if args.rtx:
        options.append("--rtx")
    proc = run(source,dest,*options)
    assert proc.returncode == 0, proc.stderr
    report = json.loads((dest/"report.json").read_text("utf8"))
    assert report["parts"]["sample"]["volume"] == 6
    assert report["parts"]["sample"]["watertight"]
    if args.rtx:
        assert report["rendering"]["optix_gpu_ms"] > 0
    with Image.open(dest/"render.png") as image:
        assert image.size == (320,240) and len(set(image.convert("L").tobytes())) > 10
    with Image.open(dest/"motion.gif") as gif:
        assert gif.n_frames == 100
        assert all(frame.info["duration"] == 20 for frame in ImageSequence.Iterator(gif))
        assert len({f.convert("RGB").tobytes() for f in ImageSequence.Iterator(gif)}) > 4
    data = (dest/"model.glb").read_bytes()
    page = (dest/"viewer.html").read_text("utf8")
    assert data.startswith(b"glTF") and base64.b64encode(data).decode() in page
    assert source.stem in page and "__JS__" not in page
    assert run(source,dest).returncode != 0 and (dest/"model.glb").read_bytes() == data
    if args.rtx:
        other = Path(tmp)/"views"
        multi = run(source,other,"--rtx","--reuse",dest,"--views","2","--angle","35",
                    "--size","320","240","--studio","industrial","--proof","--spp","16")
        assert multi.returncode==0, multi.stderr
        details=json.loads((other/"report.json").read_bytes())
        assert details["reused"] and details["proof"] and (other/"model.glb").read_bytes()==data
        assert (other/"render.png").read_bytes()!=(other/"view-02.png").read_bytes()
        assert len(details["images"])==2 and all(p["optix_gpu_ms"]>0 for p in details["images"])
        (other/"model.glb").write_bytes(data+b"x")
        assert run(source,Path(tmp)/"tampered","--rtx","--reuse",other).returncode!=0
        source.write_text("sample = box(2)",encoding="utf8")
        assert run(source,Path(tmp)/"stale","--rtx","--reuse",dest).returncode!=0
    source.write_text("sample = invalid_shape()",encoding="utf8")
    failed = Path(tmp)/"bad"
    assert run(source,failed).returncode != 0 and not failed.exists()
    print("通过", report["rendering"])
