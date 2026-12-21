"""用 Bob 制作产品模型、渲染图和可选的离线交互预览。"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import time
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

from video import movie, load_rig, SHOTS
from setup_rtx import CONFIG, CUDA, RTX
from studio import stage, read_glb, STUDIOS, MATERIALS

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


def web(path, glb, label,rig):
    template = (ASSETS / "viewer.html").read_text("utf8")
    js = (ASSETS / "viewer.min.js").read_text("utf8")
    license_text = (ASSETS / "THREE-LICENSE.txt").read_text("utf8")
    data = base64.b64encode(glb.read_bytes()).decode("ascii")
    page = template.replace("__MODEL__", data).replace("__JS__", js).replace("__LICENSE__", license_text)
    page=page.replace("__RIG__",json.dumps(rig).replace("<",r"\u003c"))
    path.write_text(page.replace("__NAME__", html.escape(label)), encoding="utf8")


def render_rtx(args, parts, folder, png, angle, size, samples, exposure):
    root = Path(CONFIG.read_text("utf8").strip())
    exe = root / RTX / "vk_gltf_renderer.exe"
    preset = STUDIOS[args.studio]
    hdr = (args.hdr or root / preset["hdr"]).resolve(strict=True)
    env = os.environ.copy()
    env["PATH"] = str(root / CUDA / "bin") + os.pathsep + env["PATH"]
    model = png.with_suffix(".glb")
    camera = stage(folder/"model.glb",model,parts,preset,size,angle,not args.no_floor)
    rot = math.radians(preset["rotation"])/2
    cmd = [exe, "--headless", "--scenefile", model, "--hdrfile", hdr, "--envSystem", "1",
           "--envRotation","0",str(math.sin(rot)),"0",str(math.cos(rot)), "--size", *map(str,size),
           "--renderSystem","0","--frames","0","--ptMaxSamples",str(samples),"--ptAdaptiveSampling","1",
           "--tmMethod","3","--tmAutoExposure","0","--tmExposure",str(exposure),
           "--dlssEnable","0","--oidnEnable","0","--optixEnable","1",
           "--optixAutoDenoiseEnabled","1","--optixAutoDenoiseSpp",str(samples//2),
           "--output",png,"--gltfCamera",str(camera)]
    result = subprocess.run(cmd,cwd=exe.parent,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=1800)
    log = result.stdout.decode("utf8","replace")
    count = re.search(r"HEADLESS_SUMMARY .*?effective_spp=(\d+)",log)
    timing = re.search(r"DENOISER_TIMING optix .*?invoke_gpu_ms=([0-9.]+)",log)
    if (result.returncode or not count or int(count[1]) != samples or not timing
            or float(timing[1]) <= 0 or "HDR environment:" not in log):
        raise SystemExit("RTX、HDR 或 OptiX 未通过验收\n" + log[-2400:])
    return dict(engine="Vulkan RTX",hdr=hdr.name,spp=samples,optix_gpu_ms=float(timing[1]),
                studio=args.studio,exposure=exposure,angle=angle)


def inspect_image(path,size):
    with path.open("rb") as f:
        if f.read(8)!=b"\x89PNG\r\n\x1a\n" or struct.unpack(">II",f.read(16)[8:])!=tuple(size):
            raise SystemExit("渲染图格式或尺寸不符")
    try:
        from PIL import Image
    except ImportError:
        return {"checked":"header"}
    with Image.open(path) as image:
        luma=image.convert("L")
        hist=luma.histogram()
        total=sum(hist)
        if len([v for v in hist if v]) < 3:
            raise SystemExit("渲染图近乎单色，请检查相机与灯光")
        return dict(checked="pixels",black=round(sum(hist[:4])/total,5),
                    white=round(sum(hist[-3:])/total,5),mean=round(sum(i*n for i,n in enumerate(hist))/total,2))


def expand_materials(text):
    def replace(m):
        if m[1] not in MATERIALS:
            raise SystemExit("未知材质 "+m[1])
        return "mat("+MATERIALS[m[1]]+")"
    return re.sub(r'mat\(\s*"yf/([a-z0-9_-]+)"\s*\)',replace,text)


def build(args,work,source):
    glb=work/"model.glb"
    png=work/"render.png"
    if args.reuse:
        old=args.reuse
        report=json.loads((old/"report.json").read_bytes())
        if (re.search(rb"\b(?:load|import)\s*\(",source)
                or hashlib.sha256(source).hexdigest()!=report.get("source_sha256")
                or b".hdr" in source.lower() or (old/"source.pipe").read_bytes()!=source
                or hashlib.sha256((old/"model.glb").read_bytes()).hexdigest()!=report.get("model_sha256")):
            raise SystemExit("外部资源、源脚本或模型校验不符，请去掉 --reuse 重新构建")
        shutil.copyfile(old/"model.glb",glb)
        for key in ("proof","images","rendering","size","total_s","build_s"):
            report.pop(key,None)
    else:
        flags=["--scene","--out",glb]
        if not args.rtx:
            flags += ["--render",png,"--spp",str(args.spp),"--size","%dx%d"%tuple(args.size)]
        report=bob(source,args.source.parent,*flags)
    report.pop("written",None)
    report["source_sha256"]=hashlib.sha256(source).hexdigest()
    report["model_sha256"]=hashlib.sha256(glb.read_bytes()).hexdigest()
    report["reused"]=bool(args.reuse)
    parts=list(report["parts"].values())
    if not parts or any(not p["watertight"] or p["volume"]<=0 for p in parts):
        raise SystemExit("存在空件或未封闭零件，请用 bob eval --json 定位")
    for warning in report.get("warnings",[]):
        print("Bob 警告",warning,file=sys.stderr)
    read_glb(glb)
    return report


def workers(args,glb):
    if args.views==1 or math.prod(args.size)>1000000 or glb.stat().st_size>16000000:
        return 1
    try:
        free=subprocess.check_output(["nvidia-smi","--query-gpu=memory.free","--format=csv,noheader,nounits"],
                                     text=True,timeout=4,stderr=subprocess.DEVNULL)
        # 仅小图并发，按每个进程约 1.6 GiB 估算，额外留出 1 GiB。
        return max(1,min(args.views,3,(min(map(int,free.split()))-1024)//1638))
    except (OSError,ValueError,subprocess.SubprocessError):
        return 1


def photos(args,work,report):
    parts=list(report["parts"].values())
    preset=STUDIOS[args.studio]
    exposure=args.exposure or preset["exposure"]
    angles=[args.angle]
    if args.views>1:
        start=preset["yaw"] if args.angle is None else args.angle
        angles=[start+360*i/args.views for i in range(args.views)]
    if args.proof:
        size=[max(32,round(n*400/max(args.size))) for n in args.size]
        report["proof"]=[]
        for i in range(3):
            trial=work/f"proof{i}.png"
            render_rtx(args,parts,work,trial,angles[0],size,16,exposure)
            stats=inspect_image(trial,size)
            if stats["checked"]!="pixels":
                raise SystemExit("--proof 需要 Pillow")
            report["proof"].append(dict(exposure=exposure,**stats))
            if stats["mean"]<23 or stats["black"]>0.65:
                exposure=min(exposure*2,100)
            elif stats["mean"]>246 or stats["white"]>0.72:
                exposure/=2
            else:
                break
        else:
            raise SystemExit("三次小样曝光异常，停止高清渲染 "+str(report["proof"]))
    def shot(i):
        png=work/("render.png" if not i else f"view-{i+1:02}.png")
        angle=angles[i]
        if args.rtx:
            info=render_rtx(args,parts,work,png,angle,args.size,args.spp,exposure)
        else:
            info=dict(engine="Bob",spp=args.spp)
        return dict(file=png.name,**info,**inspect_image(png,args.size))

    report["workers"]=workers(args,work/"model.glb")
    with ThreadPoolExecutor(max_workers=report["workers"]) as pool:
        report["images"]=list(pool.map(shot,range(len(angles))))
    report["rendering"]={k:v for k,v in report["images"][0].items()
                         if k not in ("file","mean","black","white","checked")}
    for entry in report["images"]:
        yield work/entry["file"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("output",type=Path,help="新建交付目录")
    parser.add_argument("--rtx",action="store_true",help="使用 NVIDIA 路径追踪和 OptiX")
    parser.add_argument("--hdr",type=Path,help="自选 HDR 环境光，配合 --rtx")
    parser.add_argument("--exposure",type=float,default=None,help="RTX 曝光倍数")
    parser.add_argument("--no-floor",action="store_true",help="RTX 不加棚拍地面")
    parser.add_argument("--size",type=int,nargs=2,default=(1200,900))
    parser.add_argument("--spp",type=int,default=64)
    parser.add_argument("--web",action="store_true",help="生成单文件交互预览")
    parser.add_argument("--gif",action="store_true",help="按脚本时间轴生成 2 秒 50 FPS 动画")
    parser.add_argument("--studio",choices=STUDIOS,help="RTX 摄影棚，默认 industrial")
    parser.add_argument("--angle",type=float,help="覆盖原相机，按方位角自动取景")
    parser.add_argument("--views",type=int,default=1,help="等角度环拍 1–8 个视角")
    parser.add_argument("--proof",action="store_true",help="小样测光后渲染，需要 Pillow")
    parser.add_argument("--reuse",type=Path,help="复用同一脚本先前的交付目录")
    parser.add_argument("--mp4",action="store_true",help="导出 H.264 视频")
    parser.add_argument("--shot",choices=SHOTS,help="视频镜头，默认 orbit")
    parser.add_argument("--video-size",type=int,nargs=2,help="视频宽高，默认 1920 1080")
    parser.add_argument("--seconds",type=float,help="时长 0.2 至 60 秒，默认 4 秒")
    parser.add_argument("--fps",type=int,choices=(30,60),help="MP4 帧率，默认 60")
    parser.add_argument("--encoder",choices=("auto","h264_nvenc","libx264"))
    parser.add_argument("--resume",type=Path,help="可复用的独立帧缓存目录")
    parser.add_argument("--rig",type=Path,help="按零件名定义运动的 JSON")
    parser.add_argument("--video-spp",type=int,help="Bob 原生时间轴每像素采样数，默认 4")
    args=parser.parse_args()
    if args.video_spp is not None and (not args.mp4 or args.shot!="timeline" or not 1<=args.video_spp<=1024):
        parser.error("--video-spp 需要 --mp4 --shot timeline，范围 1–1024")
    args.video_spp=args.video_spp or 4
    if not args.mp4 and any(v is not None for v in (args.fps,args.seconds,args.shot,args.encoder,args.video_size,args.resume)):
        parser.error("视频参数需要 --mp4")
    args.video_size=args.video_size or [1920,1080]
    args.seconds=4 if args.seconds is None else args.seconds
    args.fps=args.fps or 60
    args.shot=args.shot or "orbit"
    args.encoder=args.encoder or "auto"
    if not 0.2<=args.seconds<=60 or any(v%2 or not 128<=v<=3840 for v in args.video_size):
        parser.error("时长应为 0.2–60 秒，宽高均需为 128–3840 范围内的偶数")
    need_web=args.web or (args.mp4 and args.shot!="timeline")
    if args.rig and not need_web:
        parser.error("--rig 需要 --web 或 WebGL 视频")
    if args.resume and args.resume.resolve().is_relative_to(args.output.resolve()):
        parser.error("帧缓存必须放在输出目录之外")
    start=time.perf_counter()
    if not args.rtx and (args.hdr or args.no_floor or args.studio or args.angle is not None
                         or args.views!=1 or args.reuse or args.proof or args.exposure is not None):
        parser.error("摄影棚、复用与视角参数需要 --rtx")
    args.studio=args.studio or "industrial"
    if not 1<=args.views<=8 or (args.angle is not None and not math.isfinite(args.angle)):
        parser.error("视角数应为 1–8，方位角应为有限数字")
    args.source=args.source.resolve(strict=True)
    if args.output.exists():
        parser.error("输出已存在，请使用新目录")
    if args.source.suffix.lower() != ".pipe" or not args.source.is_file():
        parser.error("请输入 Bob .pipe 文件")
    if not (all(32<=v<=8192 for v in args.size) and 4<=args.spp<=4096 and (args.exposure is None or 0<args.exposure<=100)):
        parser.error("宽高范围 32–8192，采样范围 4–4096，曝光范围 (0,100]")
    if args.rtx and not CONFIG.is_file():
        parser.error("请先运行 setup_rtx.py")
    if need_web and not (ASSETS/"viewer.min.js").is_file():
        parser.error("请使用发布包，或在源码根目录运行 npm ci 和 npm run build")
    dest=args.output.absolute()
    dest.parent.mkdir(parents=True,exist_ok=True)
    source=expand_materials(args.source.read_text("utf-8-sig")).encode()
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work=Path(tmp).resolve()
        # Windows 的 bob.cmd 会再次解释批处理元字符。
        if os.name=="nt" and re.search(r'[&|<>^%!"()]',str(work)):
            parser.error("请换用不含批处理元字符的输出路径")
        glb=work/"model.glb"
        report=build(args,work,source)
        report["build_s"]=round(time.perf_counter()-start,4)
        report.pop("video",None)
        rig=load_rig(args.rig,report["parts"])
        if args.shot=="mechanism" and not any(item.get("turns") for item in rig.values()):
            parser.error("联动视频需要 --rig 指定 turns")
        files=[glb,*photos(args,work,report)]
        if need_web:
            web(work/"viewer.html",glb,args.source.stem,rig)
        if args.rig:
            (work/"rig.json").write_text(json.dumps(rig,ensure_ascii=False,indent=2),encoding="utf8")
            files.append(work/"rig.json")
        if args.mp4:
            report["video"]=movie(args,work,source,bob)
            files.append(work/"motion.mp4")
        if args.web:
            files.append(work/"viewer.html")
        if args.gif:
            gif=work/"motion.gif"
            # Bob 的 GIF 帧间隔至少 20 毫秒，按 50 FPS 保持两秒时长。
            bob(source,args.source.parent,"--render",gif,"--size","400x300","--frames","100","--fps","50","--spp","4")
            if gif.read_bytes()[:3]!=b"GIF":
                raise SystemExit("动画导出失败")
            files.append(gif)
        report.update(size=args.size,total_s=round(time.perf_counter()-start,4))
        (work/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
        (work/"source.pipe").write_bytes(source)
        dest.mkdir()
        for path in files+[work/"report.json",work/"source.pipe"]:
            path.rename(dest/path.name)
        print(dest,report["rendering"])


if __name__=="__main__":
    main()
