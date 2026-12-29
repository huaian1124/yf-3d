"""检索 NVIDIA SimReady 的固定版目录，按包下载和复核，不执行包内脚本。"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
from urllib.parse import quote
from urllib.request import Request, urlopen

from cleanup import digest, plain
from planner import require
from setup_rtx import CONFIG

HUB = "https://huggingface.co/datasets/nvidia/simready-assets"
INDEX = json.loads((Path(__file__).resolve().parents[1] / "assets/simready.json").read_bytes())
REV = INDEX["revision"]
PACKAGE = "com.nvidia.simready.packaging.json"
BOM = ".metadata/com.nvidia.simready.packaging.bom.json"
ROOTS = ".metadata/com.nvidia.simready.root_usds.json"
LICENSE = ".metadata/LICENSE.txt"
ALIASES = {
    "茶具": "taiwaneseteaset", "茶壶": "teapot", "茶杯": "teacup", "杯子": "cup", "马克杯": "mug",
    "食品": "food_", "苹果": "apple", "水果": "food_produce", "餐具": "dishware_", "厨具": "kitchenware_",
    "盆栽": "potted", "植物": "decor_plant", "兰花": "orchid", "木边桌": "sidetable", "公道杯": "fairnesscup", "台灯": "tablelamp", "干花": "dried", "茶盘": "teatray", "花瓶": "vase", "蜡烛": "candle", "书": "book",
    "家具": "furniture_", "桌子": "table", "沙发": "couch", "椅子": "chair", "灯": "lighting_",
    "货架": "shelf", "工具": "tool", "五金": "hardware_", "仓库": "warehouse_", "文具": "stationery_",
    "发动机": "enginecomponent_", "汽车": "vehicle", "箱子": "box_", "托盘": "tray",
}


def find(query):
    words = [ALIASES.get(w, w.casefold()) for w in query.split()]
    return [name for name in INDEX["assets"] if all(word in name.casefold() for word in words)]


def safe(name):
    require(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9_@./+-]+", name)
            and all(part and not part.endswith(".") and not re.fullmatch(r"(?i:con|prn|aux|nul|com[0-9]|lpt[0-9])", part.split(".")[0])
                    for part in name.split("/")), "包内文件路径不安全")
    return name


def read(asset, name, size=None):
    url = f"{HUB}/resolve/{REV}/{asset}/{quote(safe(name))}"
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent":"yf-3d/SimReady"}), timeout=65) as response:
                data = response.read((size if size is not None else 8 * 1024**2) + 1)
            require(len(data) == size if size is not None else len(data) < 8 * 1024**2, "文件长度异常 " + name)
            return data
        except OSError as error:
            if attempt == 2:
                raise SystemExit(f"下载失败 {name}，{getattr(error, 'code', type(error).__name__)}") from None
            time.sleep(2 ** attempt)


def inventory(asset, source):
    require(asset in INDEX["assets"] and re.fullmatch(r"[a-zA-Z0-9_-]+", asset), "请使用目录中的完整资产名")
    package = json.loads(source(PACKAGE))
    require(package["license"] == "CC-BY-4.0" and f".{asset}." in package["package_id"], "包标识或许可不符")
    meta = {".metadata/" + safe(m["name"]): m["hash"]["sha256"] for m in package["metadata"]}
    require(BOM in meta, "缺少物料清单")
    bom = source(BOM)
    require(hashlib.sha256(bom).hexdigest() == meta[BOM], "清单校验失败")
    files = {}
    seen = set()
    for item in json.loads(bom)["items"]:
        path = safe(item["relative_path"])
        size = item["size"]
        sha = item["hash"]["sha256"]
        require(path.startswith("simready_usd/") and path.casefold() not in seen
                and isinstance(size, int) and size >= 0 and re.fullmatch("[a-f0-9]{64}",sha), "清单条目不合法")
        seen.add(path.casefold())
        files[path] = (size, sha)
    roots = source(ROOTS)
    if ROOTS in meta:
        require(hashlib.sha256(roots).hexdigest() == meta[ROOTS], "入口清单校验失败")
    entries = json.loads(roots)["entries"]
    require(entries and all(safe(k) in files and k.lower().endswith((".usd",".usda",".usdc",".usdz"))
                            for k in entries), "模型入口与清单不匹配")
    require(b"Attribution 4.0 International" in source(LICENSE), "缺少 CC BY 4.0 许可正文")
    for path, sha in meta.items():
        require(hashlib.sha256(source(path)).hexdigest() == sha, "包元数据校验失败 " + path)
    unique = {sha:size for size,sha in files.values()}
    details = dict(asset=asset, revision=REV, license=package["license"], package_id=package["package_id"],
                   url=f"{HUB}/tree/{REV}/{asset}", roots=entries, files=len(files),
                   bytes=sum(size for size,_ in files.values()), unique_bytes=sum(unique.values()))
    return details, files


def verify(folder):
    def source(name):
        p = folder/name
        require(p.is_file() and plain(p), "缺少或无效的清单文件 " + name)
        return p.read_bytes()

    details, files = inventory(folder.name, source)
    for name, (size, sha) in files.items():
        path = folder/name
        require(path.is_file() and plain(path) and path.stat().st_size == size and digest(path) == sha,
                "缺失、损坏或重定向的素材 " + name)
    return details


def fetch(asset, library, max_mib):
    dest = library / asset
    require(asset in INDEX["assets"], "未知资产")
    if max_mib and dest.exists():
        return verify(dest)
    metadata = {}

    def source(name):
        if name not in metadata:
            metadata[name] = read(asset, name)
        return metadata[name]

    info, files = inventory(asset, source)
    if not max_mib:
        return info
    require(info["bytes"] <= max_mib * 1024**2, "超出单包预算，请先 plan 查看原始大小")
    library.mkdir(exist_ok=True, parents=True)
    require(plain(library) and not dest.is_symlink(), "缓存路径不能重定向")
    require(shutil.disk_usage(library).free > info["bytes"], "空间不足")
    with tempfile.TemporaryDirectory(dir=library) as scratch:
        stage = Path(scratch) / asset
        for name, raw in metadata.items():
            path = stage/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        groups = {}
        for name, (_,sha) in files.items():
            groups.setdefault(sha, []).append(name)

        def group(names):
            first = stage/names[0]
            first.parent.mkdir(parents=True, exist_ok=True)
            size, sha = files[names[0]]
            raw = read(asset, names[0], size)
            require(hashlib.sha256(raw).hexdigest() == sha, "素材哈希不匹配 " + names[0])
            first.write_bytes(raw)
            for name in names[1:]:
                target = stage/name
                target.parent.mkdir(parents=True, exist_ok=True)
                try:
                    target.hardlink_to(first)
                except OSError:
                    shutil.copyfile(first,target)

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(group, groups.values()))
        verify(stage)
        (stage/"CREDITS.txt").write_text(
            f"{asset} — NVIDIA SimReady Assets, NVIDIA\n{info['url']}\n{info['package_id']}\n"
            "CC BY 4.0 https://creativecommons.org/licenses/by/4.0/\nOriginal package contents.\n", encoding="utf8")
        require(not dest.exists(), "目标已存在")
        stage.rename(dest)
    return info


def convert(folder, dest, blender, size, keep_ratio=1.0):
    """校验源包后调用 Blender，将派生文件和署名一起交付。"""
    from html import escape
    import subprocess

    from render import web
    from studio import read_glb, write_glb

    require(0 < keep_ratio <= 1, "保留比例须大于 0 且不超过 1")
    folder, dest = folder.absolute(), dest.resolve()
    require(not dest.exists() and not dest.is_relative_to(folder.resolve()), "请使用原包外的新目录")
    info = verify(folder)
    require(len(info["roots"]) == 1, "多个入口请先在 Blender 中选择和复核")
    require(blender and blender.is_file() and blender.name.lower() in ("blender.exe", "blender"),
            "请用 --blender 指定 Blender 可执行文件")
    require(size in (512, 1024, 2048, 4096), "无效贴图尺寸")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work = Path(tmp)/"output"
        work.mkdir()
        subprocess.run([blender, "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1",
                        "-P", Path(__file__).with_name("simready_job.py").resolve(), "--",
                        folder/info["roots"][0], work, str(size), str(keep_ratio)], check=True, timeout=900)
        geometry = json.loads((work/"geometry.json").read_bytes())
        glb = work/"model.glb"
        scene,data = read_glb(glb)
        require(len(scene["meshes"]) == geometry["visual_meshes"] and
                len(scene["nodes"]) == len(scene["meshes"]) and all(set(n)=={"mesh","name"} for n in scene["nodes"]),
                "导出包含额外节点或变换")
        require(scene.get("images"), "导出未包含纹理")
        require({m["name"] for m in scene["materials"]} == set(geometry["materials"]), "转换前后材质集合不一致")
        for mat in scene["materials"]:
            binding = geometry["materials"][mat["name"]]
            for key in binding["maps"]:
                require(key in mat or key in mat.get("pbrMetallicRoughness", {}), "导出缺少 " + key)
            require(not binding["alpha"] or mat.get("alphaMode") in ("BLEND","MASK"), "透明材质导出异常")
        credit = (f"{info['asset']} — NVIDIA SimReady Assets, NVIDIA\n{info['url']}\n{info['package_id']}\n"
                  "CC BY 4.0 https://creativecommons.org/licenses/by/4.0/\n"
                  f"Converted USD to static GLB with Blender. Visible meshes only. Texture limit {size}px. "
                  "Simulation data and MDL are not included in the GLB.\n")
        if keep_ratio < 1:
            credit += f"Mesh decimation target: {keep_ratio:.2%} of source triangles.\n"
        scene["asset"]["copyright"] = credit
        write_glb(glb,scene,data)
        triangle_count = sum(scene["accessors"][p["indices"]]["count"]//3
                             for m in scene["meshes"] for p in m["primitives"])
        report = dict(ok=True, warnings=[], model_sha256=digest(glb), simready=info, geometry=geometry,
                      texture_limit=size, triangles=triangle_count, simulation=False)
        (work/"report.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf8")
        (work/"CREDITS.txt").write_text(credit,encoding="utf8")
        shutil.copyfile(folder/LICENSE,work/"LICENSE.txt")
        page = work/"viewer.html"
        web(page,glb,info["asset"],{})
        html = page.read_text("utf8").replace("</aside>",f"<small>{escape(credit)}</small></aside>")
        page.write_text(html,encoding="utf8")
        work.rename(dest)
    return report


TITLES = {
    "dishware_teaPot_taiwaneseTeaSet_a01":"陶壶 · 壶身与壶盖",
    "dishware_teaCup_taiwaneseTeaSet_a01":"白瓷茶杯",
    "dishware_fairnessCup_taiwaneseTeaSet_a01":"公道杯",
    "dishware_teaTray_taiwaneseTeaSet_a01":"木茶盘",
    "dishware_teaContainer_taiwaneseTeaSet_a01":"茶荷",
    "decor_vase_a01":"白色花瓶", "food_produce_apple_b01":"红苹果",
    "decor_plant_dried_vase_a01":"干花与花瓶", "decor_plant_pottedOrchid_a01":"盆栽兰花",
    "furniture_sideTable_woodenVintage_a01":"复古木边桌", "lighting_tableLamp_old_a01":"复古台灯",
}


def catalog(dest, library):
    """从已转换目录生成离线目录，受控的相对路径便于整体移动。"""
    from base64 import b64encode

    dest = dest.absolute()
    require(dest.suffix.lower() == ".html", "请提供 HTML 路径")
    local = {}
    models = library.parent/"library"
    for path in sorted(models.glob("*/report.json")):
        folder = path.parent
        if folder.name not in INDEX["assets"] or not plain(path):
            continue
        r = json.loads(path.read_bytes())
        if not (r.get("ok") and r.get("simready",{}).get("asset") == folder.name
                and r["simready"]["revision"] == REV and (folder/"viewer.html").is_file()
                and (folder/"model.glb").is_file() and digest(folder/"model.glb") == r["model_sha256"]):
            continue
        try:
            prefix = quote(Path(os.path.relpath(folder, dest.parent)).as_posix())
        except ValueError:
            prefix = folder.resolve().as_uri()
        rec = dict(title=TITLES.get(folder.name), view=prefix+"/viewer.html", file=prefix+"/model.glb",
                   size=r["geometry"]["glb_size_mm"], faces=r["triangles"])
        thumb = folder/"preview.jpg"
        if thumb.is_file() and plain(thumb) and thumb.stat().st_size < 512000:
            rec["pic"] = "data:image/jpeg;base64," + b64encode(thumb.read_bytes()).decode("ascii")
        local[folder.name] = rec
    commands = r'''$tool = "$HOME/.codex/skills/yf-3d/scripts/simready.py"
$bl = "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
$lib = 'LIBRARY'
py -3 -X utf8 $tool plan ASSET_ID
py -3 -X utf8 $tool fetch ASSET_ID --library $lib
py -3 -X utf8 $tool convert ASSET_ID --library $lib --blender $bl --out "MODELS/ASSET_ID"'''.replace("LIBRARY", library.as_posix().replace("'", "''")).replace('"MODELS/ASSET_ID"', "'"+models.as_posix().replace("'", "''")+"/ASSET_ID'")
    payload = json.dumps(dict(catalog=INDEX, local=local, words=ALIASES, commands=commands),
                         ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
    template = (Path(__file__).resolve().parents[1]/"assets/simready.html").read_text("utf8")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("x", encoding="utf8") as f:
        f.write(template.replace("__DATA__",payload))
    return len(local)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("find", "plan", "fetch", "check", "convert", "catalog"))
    parser.add_argument("text", help="关键词、完整资产名或目录页输出路径")
    home = Path(CONFIG.read_text("utf8").strip()) if CONFIG.is_file() else Path.home()/"yf-3d"
    parser.add_argument("--library",type=Path,default=home/"simready/packages")
    parser.add_argument("--max-mib",type=int,default=300)
    parser.add_argument("--out",type=Path,help="转换输出目录")
    parser.add_argument("--blender",type=Path)
    parser.add_argument("--size",type=int,choices=(512,1024,2048,4096),default=1024,help="运行贴图最长边")
    parser.add_argument("--keep-ratio",type=float,default=1.0,help="转换时的目标三角面保留比例，默认不减面")
    args = parser.parse_args()
    if args.keep_ratio != 1.0 and args.action != "convert":
        parser.error("--keep-ratio 只用于 convert")
    if args.action == "catalog":
        print("本地可用", catalog(Path(args.text), args.library.absolute()))
    elif args.action == "find":
        print("\n".join(find(args.text)))
    else:
        require(args.text in INDEX["assets"] and args.max_mib > 0, "请核对资产名和预算")
        library = args.library.absolute()
        if args.action == "convert":
            require(args.out, "转换需要 --out")
            result = convert(library/args.text,args.out,args.blender,args.size,args.keep_ratio)
        elif args.action == "check":
            result = verify(library/args.text)
        else:
            result = fetch(args.text, library, args.max_mib if args.action == "fetch" else 0)
        print(json.dumps(result, ensure_ascii=False, indent=2))
