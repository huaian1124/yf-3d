"""在临时 GLB 上验证承托、贴图、变换及只读边界。"""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys
import tempfile

import manifold3d as mf
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skills/yf-3d/scripts"))
from audit import audit, report
from studio import write_glb


with tempfile.TemporaryDirectory() as tmp:
    model = Path(tmp)/"test.glb"
    data = bytearray()
    views = []

    def append(block):
        views.append(dict(buffer=0, byteOffset=len(data), byteLength=len(block)))
        data.extend(block)
        data.extend(b"\0" * (-len(data) % 4))
        return len(views)-1

    cube = mf.Manifold.cube((1, 1, 1)).to_mesh()
    append(cube.vert_properties.tobytes())
    append(cube.tri_verts.astype("<u4").tobytes())
    image = BytesIO()
    Image.new("RGB", (8, 8)).save(image, "PNG")
    images = [dict(bufferView=append(image.getvalue()), mimeType="image/png") for _ in range(2)]
    other = dict(name="B", mesh=0, translation=[1, 1, 1], rotation=[0, 1, 0, 0], scale=[1, 2, 1])
    prim = dict(attributes=dict(POSITION=0), indices=1, material=0)
    scene = dict(asset=dict(version="2.0"), buffers=[dict(byteLength=len(data))], bufferViews=views,
                 nodes=[dict(name="A", mesh=0), other], meshes=[dict(primitives=[prim])],
                 images=images, textures=[dict(source=0)],
                 materials=[dict(normalTexture=dict(index=0), emissiveTexture=dict(index=99))],
                 accessors=[dict(bufferView=0, componentType=5126, type="VEC3", count=8),
                            dict(bufferView=1, componentType=5125, type="SCALAR", count=36)])

    def run():
        write_glb(model, scene, data)
        before = sha256(model.read_bytes()).digest()
        r = audit(model, [("A", "B")])
        assert before == sha256(model.read_bytes()).digest()
        assert r["nodes"] == 2 and r["instance_triangles"] == 2*r["triangles"]
        return r

    assert run()["counts"] == dict(missing_normals=1, duplicate_image=1, missing_texture=1, missing_uv=1)
    snapshot = run()
    snapshot["issues"][0]["target"] = "<script>"
    assert "&lt;script&gt;" in report(snapshot) and "<script>" not in report(snapshot)
    other["translation"][1] = 1.025
    gap = run()["issues"][-1]
    assert gap["type"] == "gap" and abs(gap["mm"]-25) < 0.001
    other["translation"][1] = 0.99
    overlap = run()["issues"][-1]
    assert overlap["type"] == "overlap" and abs(overlap["mm3"]-10_000_000) < 1
    scene["accessors"][1]["count"] = 33
    assert run()["counts"]["unchecked_contact"] == 1
    images[1]["bufferView"] = -1
    assert run()["counts"]["missing_image"] == 1
    scene["accessors"][0]["count"] = 7
    try:
        run()
    except ValueError as exc:
        assert "无效三角网格" in str(exc)
    else:
        raise AssertionError("越界索引未拦截")
print("接触、悬空、相交、开口网格、贴图和输入保护通过")
