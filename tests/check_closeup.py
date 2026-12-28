"""对正式场景复算特写机位和可见性，不依赖已删除的渲染副本。"""

import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

repo = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=repo / "skills/yf-3d")
parser.add_argument("folder", type=Path)
args = parser.parse_args()
sys.path.insert(0, str(args.skill.resolve() / "scripts"))
from studio import stage, STUDIOS, read_glb
from review import aim, review

d = args.folder
report = json.loads((d / "report.json").read_bytes())
r = report["rendering"]
model = d / "model.glb"
with tempfile.TemporaryDirectory() as temp:
    work = Path(temp)
    base = work / "base.glb"
    stage(
        model,
        base,
        report["parts"].values(),
        STUDIOS[r["studio"]],
        report["size"],
        r["angle"],
        True,
        next(a["position"] for a in reversed(report["proof"]) if a["view"] == 1),
    )
    shots = [x for x in report["images"] if "closeup" in x]
    assert shots
    for shot in shots:
        key = shot["closeup"]
        names = {n for n in report["parts"] if n == key or n.split("__", 1)[0] == key}
        frame = work / shot["file"]
        shutil.copyfile(d / shot["file"], frame)
        assert aim(base, frame.with_suffix(".glb"), names) == shot["camera"]
        result, _ = review(model, frame, key, names)
        assert not result["issues"] and result["visible"] >= 0.55
        assert result["visible"] == shot["subject"]["visible"]
        assert len(read_glb(base)[0]["meshes"]) == len(read_glb(frame.with_suffix(".glb"))[0]["meshes"])
        print(key, result["fill"], result["visible"])
