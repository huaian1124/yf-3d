"""用 Bob 制作产品模型、渲染图和可选的离线交互预览。"""
import argparse
import base64
import html
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

from setup_rtx import CONFIG, CUDA, RTX, HDR

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def bob(source, folder, *flags):
    binary = shutil.which("bob")
    if not binary:
        raise SystemExit("请先安装 Bob 并检查 bob version")
    result = subprocess.run([binary, "eval", "--json", *flags, "-"], input=source,
                            cwd=folder, stdout=subprocess.PIPE)
    if not result.stdout:
        raise SystemExit("Bob 没有返回 JSON，请检查命令和输出路径")
    report = json.loads(result.stdout)
    if result.returncode or not report.get("ok"):
        raise SystemExit(report.get("error", "Bob 执行失败"))
    return report


def glb_info(path):
    with path.open("rb") as f:
        magic, version, size, length, kind = struct.unpack("<4sIIII", f.read(20))
        if (magic, version, size, kind) != (b"glTF", 2, path.stat().st_size, 0x4E4F534A):
            raise SystemExit("GLB 文件头无效")
        scene = json.loads(f.read(length))
        if not scene.get("meshes"):
            raise SystemExit("GLB 没有网格")
        return scene


def web(path, glb, label):
    template = (ASSETS / "viewer.html").read_text("utf8")
    js = (ASSETS / "viewer.min.js").read_text("utf8")
    license_text = (ASSETS / "THREE-LICENSE.txt").read_text("utf8")
    data = base64.b64encode(glb.read_bytes()).decode("ascii")
    page = template.replace("__MODEL__", data).replace("__JS__", js).replace("__LICENSE__", license_text)
    path.write_text(page.replace("__NAME__", html.escape(label)), encoding="utf8")


def render_rtx(args, source, parts, folder, camera):
    root = Path(CONFIG.read_text("utf8").strip())
    exe = root / RTX / "vk_gltf_renderer.exe"
    hdr = (args.hdr or root / HDR).resolve(strict=True)
    env = os.environ.copy()
    env["PATH"] = str(root / CUDA / "bin") + os.pathsep + env["PATH"]
    # 地面只出现在渲染副本中，避免把摄影棚一起交给用户。
    lo = [min(p["bbox_min"][i] for p in parts) for i in range(3)]
    hi = [max(p["bbox_max"][i] for p in parts) for i in range(3)]
    span = math.dist(lo, hi)
    x, y = [(lo[i]+hi[i])/2 for i in (0,1)]
    floor = (f"\nyfStudioFloor = box({span*20:.9f},{span*20:.9f},{span*.01:.9f})"
             f" | move({x:.9f},{y:.9f},{lo[2]-span*.005:.9f})"
             " | mat(color=(0.19,0.23,0.29),roughness=0.79)\n")
    model = folder / "model.glb"
    if camera and not args.no_floor:
        model = folder / "studio.glb"
        bob(source+floor.encode(), args.source.parent, "--scene", "--out", model)
    cmd = [exe, "--headless", "--scenefile", model, "--hdrfile", hdr, "--envSystem", "1",
           "--envRotation", "0","0.70710678","0","0.70710678", "--size", *map(str,args.size),
           "--renderSystem","0","--frames","0","--ptMaxSamples",str(args.spp),
           "--tmMethod","3","--tmAutoExposure","0","--tmExposure",str(args.exposure),
           "--dlssEnable","0","--oidnEnable","0","--optixEnable","1",
           "--optixAutoDenoiseEnabled","1","--optixAutoDenoiseSpp",str(args.spp//2),
           "--output",folder/"render.png"]
    if camera:
        cmd.extend(["--gltfCamera","0"])
    result = subprocess.run(cmd, cwd=exe.parent, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    log = result.stdout.decode("utf8","replace")
    samples = re.search(r"HEADLESS_SUMMARY .*?effective_spp=(\d+)",log)
    timing = re.search(r"DENOISER_TIMING optix .*?invoke_gpu_ms=([0-9.]+)",log)
    if (result.returncode or not samples or int(samples[1]) != args.spp or not timing
            or float(timing[1]) <= 0 or "HDR environment:" not in log):
        raise SystemExit("RTX、HDR 或 OptiX 未通过验收\n" + log[-2400:])
    return dict(engine="Vulkan RTX", hdr=hdr.name, spp=int(samples[1]), optix_gpu_ms=float(timing[1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("output",type=Path,help="新建交付目录")
    parser.add_argument("--rtx",action="store_true",help="使用 NVIDIA 路径追踪和 OptiX")
    parser.add_argument("--hdr",type=Path,help="自选 HDR 环境光，配合 --rtx")
    parser.add_argument("--exposure",type=float,default=1.65,help="RTX 曝光倍数")
    parser.add_argument("--no-floor",action="store_true",help="RTX 不加棚拍地面")
    parser.add_argument("--size",type=int,nargs=2,default=(1200,900))
    parser.add_argument("--spp",type=int,default=64)
    parser.add_argument("--web",action="store_true",help="生成单文件交互预览")
    parser.add_argument("--gif",action="store_true",help="按脚本时间轴生成 24 帧动画")
    args=parser.parse_args()
    args.source=args.source.resolve(strict=True)
    if args.output.exists():
        parser.error("输出已存在，请使用新目录")
    if args.source.suffix.lower() != ".pipe" or not args.source.is_file():
        parser.error("请输入 Bob .pipe 文件")
    if not (all(32<=v<=8192 for v in args.size) and 4<=args.spp<=4096 and 0<args.exposure<=100):
        parser.error("宽高范围 32–8192，采样范围 4–4096，曝光范围 (0,100]")
    if args.rtx and not CONFIG.is_file():
        parser.error("请先运行 setup_rtx.py")
    if not args.rtx and (args.hdr or args.no_floor or args.exposure!=1.65):
        parser.error("环境、地面和曝光参数需要 --rtx")
    if args.web and not (ASSETS/"viewer.min.js").is_file():
        parser.error("请使用发布包，或在源码根目录运行 npm ci 和 npm run build")
    dest=args.output.absolute()
    dest.parent.mkdir(parents=True,exist_ok=True)
    source=args.source.read_text("utf-8-sig").encode()
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work=Path(tmp).resolve()
        # Windows 的 bob.cmd 会再次解释批处理元字符。
        if os.name=="nt" and re.search(r'[&|<>^%!"()]',str(work)):
            parser.error("请换用不含批处理元字符的输出路径")
        glb=work/"model.glb"
        report=bob(source,args.source.parent,"--scene","--out",glb)
        parts=list(report["parts"].values())
        if not parts or any(not p["watertight"] or p["volume"]<=0 for p in parts):
            raise SystemExit("存在空件或未封闭零件，请用 bob eval --json 定位")
        for warning in report.get("warnings",[]):
            print("Bob 警告",warning,file=sys.stderr)
        scene=glb_info(glb)
        png=work/"render.png"
        if args.rtx:
            rendering=render_rtx(args,source,parts,work,bool(scene.get("cameras")))
        else:
            bob(source,args.source.parent,"--render",png,"--spp",str(args.spp),"--size","%dx%d"%tuple(args.size))
            rendering=dict(engine="Bob",spp=args.spp)
        with png.open("rb") as f:
            if f.read(8)!=b"\x89PNG\r\n\x1a\n" or struct.unpack(">II",f.read(16)[8:])!=tuple(args.size):
                raise SystemExit("渲染图格式或尺寸不符")
        files=[glb,png]
        if args.web:
            web(work/"viewer.html",glb,args.source.stem)
            files.append(work/"viewer.html")
        if args.gif:
            gif=work/"motion.gif"
            bob(source,args.source.parent,"--render",gif,"--size","400x300","--frames","24","--fps","12","--spp","4")
            if gif.read_bytes()[:3]!=b"GIF":
                raise SystemExit("动画导出失败")
            files.append(gif)
        report.pop("written",None)
        report.update(rendering=rendering,size=args.size)
        (work/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
        (work/"source.pipe").write_bytes(source)
        dest.mkdir()
        for path in files+[work/"report.json",work/"source.pipe"]:
            path.rename(dest/path.name)
        print(dest,rendering)


if __name__=="__main__":
    main()
