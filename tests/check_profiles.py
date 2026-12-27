"""检验单、双视图放样的尺寸、封闭性、贴图和失败保护。"""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw

repo = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=repo / "skills/yf-3d")
parser.add_argument("--rtx", action="store_true")
args = parser.parse_args()
scripts = args.skill.resolve() / "scripts"
sys.path.insert(0, str(scripts))
from profiles import outline
from studio import read_glb

front = repo / "examples/flask-front.png"
side = repo / "examples/flask-side.png"

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)

    def run(name, *flags, error=None):
        dest = folder / name
        proc = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                scripts / "render.py",
                front,
                dest,
                "--width-mm",
                "140",
                "--size",
                "320",
                "320",
                "--spp",
                "6",
                *flags,
            ],
            capture_output=True,
            encoding="utf8",
            errors="replace",
        )
        if error:
            assert proc.returncode and error in proc.stderr and not dest.exists(), proc.stderr
            return
        assert proc.returncode == 0, proc.stderr
        report = json.loads((dest / "report.json").read_bytes())
        body = report["parts"]["body"]
        assert body["watertight"] and body["components"] == 1 and not report["warnings"]
        assert "loft(" in (dest / "source.pipe").read_text("utf8")
        scene, data = read_glb(dest / "model.glb")
        assert scene["cameras"][0]["perspective"]["aspectRatio"] == 1
        prim = scene["meshes"][0]["primitives"][0]
        acc = scene["accessors"][prim["attributes"]["TEXCOORD_0"]]
        view = scene["bufferViews"][acc["bufferView"]]
        uv = np.frombuffer(data, "<f4", count=2 * acc["count"], offset=view["byteOffset"]).reshape(-1, 2)
        assert (np.ptp(uv, axis=0) > 0.98).all() and uv.min() > 0 and uv.max() < 1
        view = scene["bufferViews"][scene["images"][0]["bufferView"]]
        off = view["byteOffset"]
        assert data[off : off + view["byteLength"]] == (dest / "surface.png").read_bytes()
        assert report["pbr"]["body"]["projection"] == "profile"
        return report["profile"]

    run("noswitch", "--side", side, error="--side")
    run("conflict", "--design", "--profile", error="--profile")
    for kind in ("hole", "offset", "blank"):
        img = Image.new("RGBA", (180, 180))
        draw = ImageDraw.Draw(img)
        if kind != "blank":
            draw.rectangle((25, 10, 155, 165), fill="blue")
            if kind == "hole":
                draw.rectangle((60, 75, 90, 130), fill=(0, 0, 0, 0))
            else:
                draw.rectangle((25, 10, 60, 80), fill=(0, 0, 0, 0))
        file = folder / (kind + ".png")
        img.save(file)
        try:
            outline(file)
        except SystemExit as exc:
            assert {"hole": "孔洞", "offset": "偏心", "blank": "透明"}[kind] in str(exc)
        else:
            raise AssertionError(kind)
    edge = Image.new("RGBA", (100, 100), "blue")
    ImageDraw.Draw(edge).rectangle((15, 98, 65, 99), fill=(0, 0, 0, 0))
    edge.save(folder / "edge.png")
    assert len(outline(folder / "edge.png")[1]) == 98
    single = run("single", "--profile")
    both = run("both", "--profile", "--side", side)
    calibrated = run("measured", "--profile", "--side", side, "--height-mm", "245", "--depth-mm", "65")
    assert np.allclose(calibrated["glb_size_mm"], [140, 65, 245], atol=0.001)
    assert min(calibrated["silhouette_iou"].values()) > 0.98 and max(calibrated["edge_p95_mm"].values()) < 1
    c = calibrated["calibration"]
    assert c["side_shape"] == "right_view" and c["height_factor"] > 1.2 and c["depth_factor"] < 0.7
    partial = run("partial", "--profile", "--depth-mm", "75")
    assert partial["calibration"]["side_shape"] == "scaled_front" and not partial["depth_assumed"]
    assert partial["size_mm"][1] == 75 and "side" not in partial["silhouette_iou"]
    for i, flags in enumerate((("--depth-mm", "50"), ("--profile", "--depth-mm", "nan"),
                               ("--profile", "--height-mm", "-5"))):
        run(f"invalid{i}", *flags, error="--depth-mm")
    if args.rtx:
        assert run("rtx", "--profile", "--side", side, "--rtx") == both
        assert (folder / "both/model.glb").read_bytes() == (folder / "rtx/model.glb").read_bytes()
    assert single["depth_assumed"] and single["size_mm"][:2] == [140, 140]
    assert not both["depth_assumed"] and both["size_mm"][0] == 140
    assert np.allclose(both["size_mm"], [140, 80, 200], atol=1.5)
    assert set(both["silhouette_iou"]) == {"front", "side"} and min(both["silhouette_iou"].values()) > 0.98
    assert 10 < both["rings"] < 60
    from render import bob
    from pbr import apply_maps

    mesh = folder / "wrap.glb"
    bob((folder / "both/source.pipe").read_bytes(), folder, "--scene", "--out", mesh)
    Image.new("RGB", (8, 8), (128, 128, 255)).save(folder / "normal.png")
    config = folder / "test.json"
    config.write_text(json.dumps({"body": {"normal": "normal.png"}}))
    assert apply_maps(mesh, config, wrap=True)["body"]["projection"] == "mirrored_wrap"
    scene, data = read_glb(mesh)
    attrs = scene["meshes"][0]["primitives"][0]["attributes"]
    acc = scene["accessors"][attrs["TANGENT"]]
    offset = scene["bufferViews"][acc["bufferView"]]["byteOffset"]
    t = np.frombuffer(data, "<f4", count=4 * acc["count"], offset=offset).reshape(-1, 4)
    assert np.allclose(np.linalg.norm(t[:, :3], axis=1), 1) and (abs(t[:, 3]) == 1).all()
    print("轮廓放样通过", both)
