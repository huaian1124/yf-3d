"""验证 SimReady 的离线目录、单包校验、重复下载拦截和可选的真实样本。"""

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=Path(__file__).resolve().parents[1]/"skills/yf-3d")
parser.add_argument("--cache", type=Path)
parser.add_argument("--scene", type=Path)
parser.add_argument("--ue", type=Path)
args = parser.parse_args()
sys.path.insert(0,str(args.skill.resolve()/"scripts"))
import simready as sr
from studio import read_glb


def reject(fn):
    try:
        fn()
    except SystemExit:
        return
    raise AssertionError("未拒绝异常输入")


assert len(set(sr.INDEX["assets"])) == 3285
assert len(sr.find("茶具")) == 8 and len(sr.find("家具")) == 19
assert sum(name.startswith("furniture_") for name in sr.find("家具")) == 18
key = "dishware_teaPot_taiwaneseTeaSet_a01"
assert key in sr.find("茶壶 taiwaneseTEASET")
for part in ("../a", "a//x", ".", "a/..", "b/CON.txt", "/root", "D:/x", "p\\a", "NUL", "../", "x."):
    reject(lambda: sr.safe(part))

with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    title = "simready_usd/root.usda"
    payload = b"#usda 1.0"
    def sha(blob):
        return hashlib.sha256(blob).hexdigest()
    bom = json.dumps({"items":[dict(relative_path=name, size=len(payload), hash=dict(sha256=sha(payload)))
                              for name in (title, "simready_usd/backup.usda")]}).encode()
    package = dict(package_id=f"simready.hf.nvidia.simready-assets.{key}.1",license="CC-BY-4.0",
                   metadata=[dict(name=Path(sr.BOM).name,hash=dict(sha256=sha(bom)))])
    files = {sr.PACKAGE:json.dumps(package).encode(), sr.BOM:bom, sr.LICENSE:b"Attribution 4.0 International",
             sr.ROOTS:json.dumps(dict(entries=[title])).encode(), title:payload}
    def read(asset, name, size=None):
        assert asset == key
        return files[name]
    with patch("simready.read",side_effect=read):
        info = sr.fetch(key,folder,0)
        assert not (folder/key).exists() and info["bytes"] == info["unique_bytes"]*2
        assert sr.fetch(key,folder,1) == info
        files[sr.PACKAGE]=json.dumps(dict(package,license="other")).encode()
        reject(lambda: sr.fetch(key,folder/"wrong",1))
        assert not (folder/"wrong").exists()
        files[sr.PACKAGE]=json.dumps(package).encode()
        files[title]=b"invalid"
        reject(lambda: sr.fetch(key,folder/"bad",1))
        assert not (folder/"bad"/key).exists()
    with patch("simready.read",side_effect=AssertionError("不应联网")):
        assert sr.fetch(key,folder,1) == info
        (folder/key/title).write_bytes(b"broken")
        reject(lambda: sr.fetch(key,folder,1))
        assert (folder/key/title).read_bytes()==b"broken"
    (folder/"keep.html").write_text("keep")
    try:
        sr.catalog(folder/"keep.html",folder)
    except FileExistsError:
        pass
    assert (folder/"keep.html").read_text()=="keep"
print("离线索引、许可、路径、去重、哈希、拒绝覆盖通过")

if args.cache:
    count=0
    for f in sorted((args.cache/"library").glob("*/report.json")):
        folder=f.parent
        report=json.loads(f.read_bytes())
        assert sr.verify(args.cache/"packages"/folder.name)==report["simready"]
        path=folder/"model.glb"
        scene,_=read_glb(path)
        assert sr.digest(path)==report["model_sha256"]
        geo=report["geometry"]
        assert geo["visual_meshes"]==len(scene["nodes"])==len(scene["meshes"])
        assert max(abs(x-y) for x,y in zip(geo["source_size_mm"],geo["glb_size_mm"]))<=0.1
        assert "CC BY 4.0" in scene["asset"]["copyright"] and folder.name in scene["asset"]["copyright"]
        assert (folder/"viewer.html").is_file() and (folder/"asset.blend").is_file()
        count+=1
    assert count
    print(count, "个本地模型与源包校验通过")

if args.scene:
    p = args.scene/"model.glb"
    report=json.loads((args.scene/"report.json").read_bytes())
    scene,_=read_glb(p)
    assert report["model_sha256"]==sr.digest(p) and not report["simulation"]
    ids={row["asset"] for row in report["placements"]}
    assert all(key in scene["asset"]["copyright"] for key in ids)
    cups=[n for n in scene["nodes"] if n["name"].startswith("sr_cup_")]
    assert len(cups)==3 and len({n["mesh"] for n in cups})==1
    if args.ue:
        from PIL import Image, ImageStat
        assert sr.digest(args.ue/"SourceArt/Shore.glb")==sr.digest(p)
        for phase in ("import","verify"):
            r=json.loads((args.ue/(phase+".json")).read_bytes())
            assert r["success"] and r["instances"]==28 and r["unique_meshes"]==26
        views=json.loads((args.ue/"capture.json").read_bytes())
        assert views["success"] and len(views["images"])==4
        for name in views["images"]:
            with Image.open(args.ue/"Renders"/name) as im:
                assert im.size==(1920,1080) and ImageStat.Stat(im.convert("L")).stddev[0]>10
    print("茶席材质署名、重复实例与可选 UE 对照通过")
