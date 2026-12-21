"""用实际相机样例检查棚拍、源文件一致性和复用。"""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile

root=Path(__file__).resolve().parents[1]
scripts=root/"skills/yf-3d/scripts"
sys.path.insert(0,str(scripts))
from render import expand_materials, bob
from studio import MATERIALS,STUDIOS,read_glb,stage
from setup_rtx import ENVIRONMENTS

assert len(STUDIOS)==8 and {s["hdr"] for s in STUDIOS.values()}==set(ENVIRONMENTS)
library="\n".join(f'p{i} = box(1) | move({2*i},0,0) | mat("yf/{k}")' for i,k in enumerate(MATERIALS))
with tempfile.TemporaryDirectory() as folder:
    wd=Path(folder)
    report=bob(expand_materials(library).encode(),wd)
    assert len(report["parts"])==len(MATERIALS) and not report.get("warnings")
    model=wd/"model.glb"
    report=bob((root/"examples/camera.pipe").read_bytes(),wd,"--out",model,"--scene")
    digest=hashlib.sha256(model.read_bytes()).digest()
    paths=[model]
    rotations=[]
    for angle in (0,90,180):
        path=wd/f"camera{angle}.glb"
        stage(model,path,list(report["parts"].values()),STUDIOS["tech"],[640,480],angle,True)
        scene,_=read_glb(path)
        assert len(scene["meshes"])==len(report["parts"])+1
        assert len(scene["cameras"])==1
        rotations.append(tuple(next(n for n in scene["nodes"] if "camera" in n)["rotation"]))
        paths.append(path)
    assert len(set(rotations))==3
    assert hashlib.sha256(model.read_bytes()).digest()==digest
    subprocess.run(["node",root/"tests/validate.mjs",*paths],check=True)
    assert "yf/" not in expand_materials(library)
    for ext in ["obj","stl"]:
        bob(b"part=box(1,2,3)",wd,"--out",wd/f"mesh.{ext}")
        r=bob(f'part=load("mesh.{ext}")'.encode(),wd)
        assert r["parts"]["part"]["watertight"] and r["parts"]["part"]["volume"]==6
print("材质、棚拍、机位、无损副本与网格导入通过")
