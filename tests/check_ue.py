"""验证隔离建项、源文件一致性、重用拒绝和真实编辑器记录。"""

import argparse
import json
from pathlib import Path
import sys
import tempfile

repo = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
parser.add_argument("--skill", type=Path, default=repo / "skills/yf-3d")
parser.add_argument("--project", type=Path)
args = parser.parse_args()
sys.path.insert(0, str(args.skill.resolve() / "scripts"))
from ue_stage import stage, digest

# 4.6 的独立金线应完全消失，所有书脊都使用同一张可过滤图集。
from studio import read_glb

scene, data = read_glb(args.source / "model.glb")
if any(m["name"].startswith("bank_") for m in scene["meshes"]):
    import struct

    for mesh in scene["meshes"]:
        kind = mesh["name"].split("_")[0]
        attrs = mesh["primitives"][0]["attributes"]
        if kind == "lake":
            pos = scene["accessors"][attrs["POSITION"]]
            # 所有可行走机位与水面边缘之间都要容得下 59 米渐隐距离。
            assert all(pos["min"][i] < -74 and pos["max"][i] > 64 for i in (0, 2))
        if kind in ("column", "frame", "rafter", "siding"):
            a = scene["accessors"][attrs["TEXCOORD_0"]]
            view = scene["bufferViews"][a["bufferView"]]
            start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
            uv = list(struct.iter_unpack("<ff", data[start : start + a["count"] * 8]))
            half = [struct.unpack("<ee", struct.pack("<ee", u, v)) for u, v in uv]
            assert max(abs(i - j) for old, new in zip(uv, half) for i, j in zip(old, new)) < 0.001
            if kind == "column":
                assert len({u for u, v in half}) > 16

spines = [m for m in scene["meshes"] if m["name"].startswith("spine_")]
if spines:
    assert len(spines) == 102 and not any(m["name"].startswith("foil_") for m in scene["meshes"])
    mats = [scene["materials"][m["primitives"][0]["material"]] for m in spines]
    assert len({m["pbrMetallicRoughness"]["baseColorTexture"]["index"] for m in mats}) == 1
    for prefix in ("pierstone_", "siding_", "rafter_", "roof_", "porch_"):
        assert any(m["name"].startswith(prefix) for m in scene["meshes"])
# 每株松树的树干和枝叶共用位姿，礁石底部低于湖面。
offshore = [
    n for n in scene["nodes"] if n.get("name", "").startswith("shore_") and n["translation"][0] < -20
]
if offshore:
    from collections import Counter

    assert len(offshore) == 30 and len({n["mesh"] for n in offshore}) == 4
    pines = Counter(tuple(n["translation"]) for n in offshore if n["name"].startswith("shore_pine_"))
    assert sorted(pines.values()) == [2, 2]
    rocks = [n for n in offshore if n["name"].startswith("shore_rock_")]
    assert len(rocks) == 16 and all(n["translation"][1] < -0.82 for n in rocks)
    heights = {
        (n["translation"][0], n["translation"][2]): n["translation"][1] + 0.503 * n["scale"][1]
        for n in rocks
    }
    for node in offshore:
        if not node["name"].startswith("shore_rock_"):
            x, y, z = node["translation"]
            assert 0.08 < heights[x, z] - y < 0.09
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    dest = root / "Standalone"
    hdr = args.project / "SourceArt/Environment.hdr" if args.project else None
    manifest = stage(args.source, dest, hdr if hdr and hdr.is_file() else None)
    assert manifest["files"]["Shore.glb"] == digest(args.source / "model.glb")
    assert manifest["scale_cm"] == [25, 50, 100]
    assert (dest / "YFShore.uproject").is_file() and not list((dest / "Content").iterdir())
    compile((dest / "ue_import.py").read_text("utf8"), "ue_import.py", "exec")
    bad = root / "bad"
    bad.mkdir()
    (bad / "report.json").write_bytes((args.source / "report.json").read_bytes())
    (bad / "model.glb").write_bytes(b"truncated")
    for src, folder in [(args.source, dest), (bad, root / "rejected")]:
        try:
            stage(src, folder)
        except SystemExit:
            pass
        else:
            raise AssertionError("应拒绝覆盖或损坏的输入")
    assert not (root / "rejected").exists()
    assert digest(dest / "SourceArt/Shore.glb") == manifest["files"]["Shore.glb"]
    print("已验证工程准备、重用拒绝和损坏输入拦截")
if args.project:
    original = json.loads((args.project / "SourceArt/manifest.json").read_bytes())
    assert original["files"] == manifest["files"]
    for name, expected in original["files"].items():
        assert name in ("Scale.glb", "Shore.glb", "Environment.hdr")
        assert digest(args.project / "SourceArt" / name) == expected
    for name in ("Scale", "Shore"):
        assert (args.project / "Content" / (name + ".umap")).stat().st_size > 0
    for phase in ("import", "verify"):
        record = json.loads((args.project / (phase + ".json")).read_bytes())
        assert record["phase"] == phase and record["success"]
        assert record["instances"] == manifest["instances"]
        if "full_precision_uv" in original:
            assert sorted(manifest["full_precision_uv"]) == record["full_precision_uv"]
        assert all(abs(a - b) < 0.1 for a, b in zip(record["scale_cm"], manifest["scale_cm"]))
        print(phase, record["engine"], record["instances"], record["unique_meshes"])

    capture = args.project / "capture.json"
    if original.get("studio"):
        from PIL import Image, ImageStat
        status = json.loads(capture.read_bytes())
        assert status["success"] and set(status["images"]) == {"front.png","angle.png","back.png","top.png"}
        assert all(n>0 for n in status["size_cm"])
        for name in status["images"]:
            with Image.open(args.project / "Renders" / name) as im:
                assert im.size==(1920,1080) and ImageStat.Stat(im.convert("L")).stddev[0]>10
        print("已复核 UE 棚拍四机位与实际边界",status["size_cm"])
    if (args.project / "SourceArt/Environment.hdr").exists():
        from PIL import Image, ImageStat

        status = json.loads(capture.read_bytes())
        assert status["success"] and set(status["images"]) == {
            "room.png",
            "dock.png",
            "tea.png",
            "mooring.png",
            *(["opposite.png","column.png"] if "opposite.png" in status["images"] else []),
            *(["inside.png", "threshold.png", "edge.png", "reverse.png"] if "full_precision_uv" in original else []),
        }
        assert status["pine_triangles"] > 100000
        if "bank_after" in status:
            bank = next(m for m in scene["meshes"] if m["name"].startswith("bank_"))
            count = scene["accessors"][bank["primitives"][0]["indices"]]["count"] // 3
            assert status["bank_after"] == count

        for name in status["images"]:
            with Image.open(args.project / "Renders" / name) as image:
                assert image.size == (1920, 1080)
                assert ImageStat.Stat(image.convert("L")).stddev[0] > 10
        print("已复核 UE 静帧、尺寸、亮度分布与针叶网格")
