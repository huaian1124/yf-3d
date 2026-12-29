"""验证流式 GLB、UV 两条路径和 TripoSR 交付复用的失效条件。"""
import json
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skills/yf-3d/scripts"))
from cleanup import digest
from render import prepare_proxy, proxy_files
from review import file_uv, uv_precision
from studio import read_glb, write_glb


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    model = root/"model.glb"
    raw = struct.pack("<4f", 0.125, -0.1, 256.03125, 0.99)
    scene = dict(buffers=[dict(byteLength=len(raw))],
                 meshes=[dict(name="panel", primitives=[dict(attributes=dict(TEXCOORD_0=0))])],
                 bufferViews=[dict(buffer=0, byteLength=len(raw))],
                 accessors=[dict(bufferView=0, count=2, type="VEC2", componentType=5126)])
    expected = uv_precision(scene, raw)
    assert expected["risk"] == ["panel"]
    for n in (0, 1024*1024):
        scene["buffers"][0]["byteLength"] = len(raw)+n
        scene["bufferViews"][0]["byteOffset"] = n
        write_glb(model, scene, bytes(n)+raw)
        assert expected == file_uv(model) == uv_precision(*read_glb(model))
    scene["accessors"][0]["count"] = 3
    write_glb(model, scene, bytes(n)+raw)
    try:
        file_uv(model)
    except SystemExit as exc:
        assert "超出缓冲区" in str(exc)
    else:
        raise AssertionError("截断访问器未拦截")

    old = root/"source"
    old.mkdir()
    dest = root/"out"
    dest.mkdir()
    args = SimpleNamespace(source=root/"sample.png", width_mm=80, reuse_proxy=old)
    args.source.write_bytes(b"sample")
    for name in ("mesh.obj", "colored.glb"):
        (old/name).write_bytes(name.encode())
    meta = dict(engine="TripoSR", resolution=128, input_sha256=digest(args.source),
                width_mm=80, files_sha256=proxy_files(old))
    (old/"report.json").write_text(json.dumps(dict(proxy=meta)), "utf8")
    assert prepare_proxy(args, dest, None)["reused"]
    assert proxy_files(dest) == proxy_files(old)

    def reject():
        try:
            prepare_proxy(args, dest, None)
        except SystemExit as exc:
            assert "校验不符" in str(exc)
        else:
            raise AssertionError("错误复用")

    args.width_mm = 81
    reject()
    args.width_mm = 80
    args.source.write_bytes(b"changed")
    reject()
    args.source.write_bytes(b"sample")
    (old/"mesh.obj").write_bytes(b"tampered")
    reject()
print("流式读取、UV 一致性、复用校验通过")
