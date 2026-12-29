"""只读诊断 Bob 扁平静态 GLB 的几何、贴图与指定承托关系。"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from html import escape
from io import BytesIO
import json
from pathlib import Path

from assembly import inspect
from review import camera_axes, layout, array_view
from studio import glb_reader


def item(seq, index):
    if type(index) is int and 0 <= index < len(seq):
        return seq[index]


def audit(path, contacts=()):
    with path.open("rb") as f:
        return scan(f, contacts)


def scan(f, contacts):
    import numpy as np

    scene, block = glb_reader(f)
    if scene.get("animations") or any(set(n) & {"matrix", "children", "skin", "weights"} for n in scene["nodes"]):
        raise ValueError("仅支持扁平静态网格，可保留平移、旋转和缩放")
    if len(scene.get("scenes", [])) > 1 or (scene.get("scenes") and
            sorted(scene["scenes"][0].get("nodes", [])) != list(range(len(scene["nodes"])))):
        raise ValueError("需要单场景的全部根节点")
    names = defaultdict(list)
    nodes = {}
    for i, node in enumerate(scene["nodes"]):
        if "mesh" not in node:
            continue
        name = node.get("name") or f"node_{i}"
        if name in nodes or item(scene["meshes"], node["mesh"]) is None:
            raise ValueError(f"节点重名或网格无效 {name}")
        nodes[name] = node
        names[node["mesh"]].append(name)
    focus = {n for pair in contacts for n in pair}
    if focus - nodes.keys() or any(a == b for a, b in contacts):
        raise ValueError("接触检查需要两个不同的有效节点名")
    issues = []

    def flag(kind, target, **details):
        issues.append(dict(type=kind, target=target, **details))

    images = scene.get("images", [])
    if images:
        from PIL import Image
    seen = {}
    raw = None
    for i, image in enumerate(images):
        view = item(scene["bufferViews"], image.get("bufferView"))
        if not view:
            flag("missing_image", i)
            continue
        start = view.get("byteOffset", 0)
        end = start + view["byteLength"]
        if view.get("buffer") != 0 or not 0 <= start < end <= scene["buffers"][0]["byteLength"]:
            flag("invalid_image", i)
            continue
        raw = block(start, end-start)
        key = sha256(raw).digest()
        if key in seen:
            flag("duplicate_image", i, original=seen[key], bytes=len(raw))
        else:
            try:
                with Image.open(BytesIO(raw)) as im:
                    im.verify()
            except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
                flag("invalid_image", i)
                continue
            seen[key] = i

    del raw

    def array(index):
        if item(scene["accessors"], index) is None:
            raise ValueError("无效访问器")
        acc = scene["accessors"][index]
        view = item(scene["bufferViews"], acc.get("bufferView"))
        if not view or view.get("buffer") != 0 or acc["count"] <= 0 or view.get("byteOffset", 0) < 0:
            raise ValueError("无效缓冲区")
        fmt, start, length = layout(scene, scene["buffers"][0]["byteLength"], index)
        a = array_view(fmt, block(start, length))
        # 维持旧版双精度几何判定，索引保留原位宽。
        return a.astype(np.float64) if a.dtype.kind == "f" else a

    geometry = defaultdict(list)
    triangles = instances = 0
    for j, mesh in enumerate(scene["meshes"]):
        for k, prim in enumerate(mesh["primitives"]):
            target = f"{names[j][0] if names[j] else 'unused'} [{j}/{k}]"
            if prim.get("mode", 4) != 4 or "targets" in prim:
                raise ValueError("仅支持静态三角形")
            attr = prim["attributes"]
            p, ids = array(attr["POSITION"]), array(prim["indices"])
            if (p.shape[1] != 3 or not np.isfinite(p).all() or ids.shape[1] != 1
                    or len(ids) % 3 or ids.max() >= len(p)):
                raise ValueError(f"无效三角网格 {target}")
            faces = ids.reshape(-1, 3)
            triangles += len(faces)
            instances += len(faces) * len(names[j])
            a, b, c = p[faces.T]
            bad = int((np.linalg.norm(np.cross(b-a, c-a), axis=1) <= 1e-14).sum())
            if bad:
                flag("degenerate_faces", target, count=bad)
            if "NORMAL" not in attr:
                flag("missing_normals", target)
            else:
                normals = array(attr["NORMAL"])
                if normals.shape != p.shape or not np.allclose(np.linalg.norm(normals, axis=1), 1, atol=0.01):
                    flag("invalid_normals", target)
            if focus.intersection(names[j]):
                geometry[j].append((p, faces))
            mat = item(scene.get("materials", []), prim.get("material"))
            if mat is None:
                flag("missing_material", target)
                continue
            uv_sets = set()
            for group in (mat, mat.get("pbrMetallicRoughness", {})):
                for slot, ref in group.items():
                    if slot.endswith("Texture"):
                        tex = item(scene.get("textures", []), ref.get("index"))
                        if not tex or item(images, tex.get("source")) is None:
                            flag("missing_texture", target, slot=slot)
                        uv_sets.add("TEXCOORD_" + str(ref.get("texCoord", 0)))
            for field in sorted(uv_sets):
                if field not in attr:
                    flag("missing_uv", target, channel=field)
                    continue
                uv = array(attr[field])
                if uv.shape != (len(p), 2) or not np.isfinite(uv).all() or abs(uv).max() > 65504:
                    flag("invalid_uv", target, channel=field)
                    continue
                u, v, t = uv[faces.T]
                x, y = (v-u).T
                z, r = (t-u).T
                flat = int((abs(x*r-y*z) <= 1e-14).sum())
                if flat:
                    flag("collapsed_uv", target, count=flat, channel=field)
                error = float(abs(uv-uv.astype(np.float16)).max())
                if error >= 0.001:
                    flag("half_uv_risk", target, error=round(error, 6), channel=field)

    checked = []
    if contacts:
        import manifold3d as mf
        solids = {}
        for name in sorted(focus):
            n = nodes[name]
            axes = camera_axes({"rotation": n.get("rotation", [0, 0, 0, 1])})
            parts = []
            try:
                for points, faces in geometry[n["mesh"]]:
                    world = (points * n.get("scale", 1)) @ axes + n.get("translation", 0)
                    mesh = mf.Mesh(np.asarray(world*1000, dtype="f"), faces.astype("I", copy=False))
                    part = mf.Manifold(mesh.merge())
                    if part.is_empty() or part.volume() <= 0:
                        break
                    parts.append(part)
                else:
                    solids[name] = mf.Manifold.batch_boolean(parts, mf.OpType.Add)
            except mf.ManifoldError:
                pass
        for a, b in contacts:
            if a not in solids or b not in solids:
                flag("unchecked_contact", [a, b])
                continue
            try:
                result = inspect({a: solids[a], b: solids[b]}, {a: b}, 0.1)
            except mf.ManifoldError:
                flag("unchecked_contact", [a, b])
                continue
            checked.append([a, b])
            for problem in result["issues"]:
                flag(problem.pop("type"), problem.pop("pair"), **problem)
    return dict(meshes=len(scene["meshes"]), nodes=len(nodes), images=len(images),
                triangles=triangles, instance_triangles=instances, checked_contacts=checked,
                counts=dict(Counter(x["type"] for x in issues)), issues=issues)


def report(result):
    labels = {
        "degenerate_faces": "退化三角面", "collapsed_uv": "纹理坐标塌缩",
        "half_uv_risk": "半精度纹理坐标风险", "gap": "指定物体间隙",
        "overlap": "实体相交", "unchecked_contact": "接触未核验",
        "duplicate_image": "重复图片", "missing_image": "图片数据缺失",
        "invalid_image": "图片数据异常", "missing_texture": "贴图引用缺失",
        "missing_material": "未指定材质", "missing_normals": "缺少法线",
        "invalid_normals": "法线异常", "missing_uv": "缺少纹理坐标", "invalid_uv": "纹理坐标异常",
    }
    rows = []
    for problem in result["issues"]:
        kind = labels[problem["type"]]
        target = problem["target"]
        name = " / ".join(target) if isinstance(target, list) else str(target)
        detail = " · ".join(f"{k}={v}" for k, v in problem.items() if k not in ("type", "target"))
        rows.append(f"<tr><td>{kind}</td><td>{escape(name)}</td><td>{escape(detail)}</td></tr>")
    contacts = "、".join(" / ".join(pair) for pair in result["checked_contacts"]) or "无"
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>YF 3D · 资产诊断</title>
<style>body{{font:16px/1.65 system-ui;color:#18352e;background:#fafaf5;max-width:1060px;margin:4% auto;padding:1rem}}
h1{{border-top:5px solid #24715d;padding-top:1rem}}table{{width:100%;text-align:left;border-collapse:collapse}}
td,th{{padding:.65rem;border-bottom:1px solid #cad6cf;overflow-wrap:anywhere}}th{{background:#174537;color:white}}
tr:nth-child(even){{background:#edf3ee}}small{{color:#465d54}}</style>
<h1>YF 3D · 资产诊断</h1>
<p>{result['meshes']:,} 个网格　{result['nodes']:,} 个网格节点　{result['images']} 张图片　
{result['instance_triangles']:,} 个实例三角面</p>
<p>完成接触测量的对象有 {escape(contacts)}。</p>
<small>仅测量指定关系。间隙单位为毫米，相交体积单位为立方毫米。间隙和纹理风险需要结合设计与镜头判断。
方括号内为网格序号和图元序号。图片编号从 0 开始，original 指向首次出现的图片。</small>
<h2>待复核记录 · {len(rows)}</h2><table><thead><tr><th>项目</th><th>对象</th><th>测量或引用</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("out", type=Path, help="新建目录")
    parser.add_argument("--contact", nargs=2, action="append", default=[], metavar=("物体", "承托物"))
    args = parser.parse_args()
    result = audit(args.model, args.contact)
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out/"audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), "utf8")
    (args.out/"audit.html").write_text(report(result), "utf8")
    print({k: v for k, v in result.items() if k != "issues"})


if __name__ == "__main__":
    main()
