"""用局部模型复核资产打包、单位、轴向、落地及坏输入拦截。"""

import argparse
import json
from pathlib import Path
import sys
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=root / "skills/yf-3d")
scripts = parser.parse_args().skill.resolve() / "scripts"
sys.path.insert(0, str(scripts))
from render import bob
from assets import place_assets

with tempfile.TemporaryDirectory() as tmp:
    wd = Path(tmp)
    src = wd / "assets.json"
    box = wd / "part.obj"
    bob(b"body=box(.1,.3,.2,at=(.5,.3,.2))", wd, "--out", box)
    spec = dict(file="part.obj", up="y", height_mm=600, at_mm=[50, -300, 15], yaw=90, license="MIT")
    for patch in (
        dict(file="../part.obj"),
        dict(file="part.glb"),
        dict(up="r"),
        dict(height_mm=-1),
        dict(at_mm=[0, 1]),
        dict(contacts=["missing"]),
        dict(yaw=True),
        dict(material="bad()"),
    ):
        src.write_text(json.dumps(dict(o={**spec, **patch})))
        try:
            place_assets(src.resolve(), wd, 1, bob)
        except SystemExit:
            continue
        raise AssertionError(patch)
    src.write_text(json.dumps(dict(one=spec, two=dict(spec, at_mm=[1050, -300, 15]))))
    for name in ("first", "repeat"):
        out = wd / name
        subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                scripts / "render.py",
                src,
                out,
                "--assets",
                "--size",
                "320",
                "240",
                "--spp",
                "4",
            ],
            check=True,
        )
        r = json.loads((out / "report.json").read_bytes())
        assert r["assets"]["one"]["measured_mm"] == [50, -300, 15, 600]
        assert abs(r["parts"]["one"]["bbox_max"][0] - 0.25) < 1e-6
        assert len(list(out.glob("*.obj"))) == 1
        src = out / "assets.json"
    for file in ("source.pipe", "model.glb", "assets.json"):
        assert (wd / "first" / file).read_bytes() == (wd / "repeat" / file).read_bytes()
print("通过 Y 向上资产、统一高度、落点、重复引用、打包重建和非法输入检查")
