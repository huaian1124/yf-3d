"""用 Bob 制作产品模型、渲染图和可选的离线交互预览。"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import time
import base64
import html
import json
import math
from importlib.util import find_spec
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

from cleanup import digest, plain
from planner import plan_input, compile_plan, check_parts, recolor, expand_layout
from review import review,score,file_uv
from video import movie, load_rig, SHOTS
from setup_rtx import CONFIG, CUDA, RTX
from studio import stage, STUDIOS, MATERIALS

ASSETS = Path(__file__).resolve().parents[1] / "assets"


def bob(source, folder, *flags):
    binary = shutil.which("bob")
    if not binary:
        raise SystemExit("请先安装 Bob 并检查 bob version")
    result = subprocess.run([binary, "eval", "--full", *flags, "-"], input=source,
                            cwd=folder, stdout=subprocess.PIPE)
    if not result.stdout:
        raise SystemExit("Bob 没有返回 JSON，请检查命令和输出路径")
    report = json.loads(result.stdout)
    if result.returncode or not report.get("ok"):
        raise SystemExit(report.get("error", "Bob 执行失败"))
    return report


def web(path, glb, label,rig,room=None,hdr=None, bounds=None, layout=None):
    template = (ASSETS / ("room.html" if room else "viewer.html")).read_text("utf8")
    js = (ASSETS / "viewer.min.js").read_text("utf8")
    license_text = (ASSETS / "THREE-LICENSE.txt").read_text("utf8")
    data = base64.b64encode(glb.read_bytes()).decode("ascii")
    page = template.replace("__MODEL__", data).replace("__JS__", js).replace("__LICENSE__", license_text)
    # 仅替换模板占位符，不能把工程数据中的同名文本再次替换。
    if room and room.get("lookout"):
        from trail import TRAIL
        from observe import CONFIG as OBSERVE, anchors
        room = dict(room,trail=TRAIL,observe=dict(OBSERVE,spots=anchors(room.get("switches"))))
    payload={"__RIG__":room or rig,"__MOTION_BOUNDS__":bounds,"__LAYOUT__":layout}
    page=re.sub(r"__RIG__|__MOTION_BOUNDS__|__LAYOUT__|__NAME__",
                lambda m: html.escape(label) if m[0]=="__NAME__" else json.dumps(payload[m[0]]).replace("<",r"\u003c"),page)
    if room:
        sky=""
        if hdr:
            from room_kit import panorama
            sky=base64.b64encode(panorama(hdr)).decode("ascii")
        page=page.replace("__SKY__",sky)
    path.write_text(page, encoding="utf8")


def render_rtx(args, parts, folder, png, angle, size, samples, exposure, position=None):
    stage(folder/"model.glb",png.with_suffix(".glb"),parts,STUDIOS[args.studio],size,angle,not args.no_floor,position)
    return trace(args,png,size,samples,exposure,angle)


def run_renderer(cmd,env):
    # 有些驱动在 NGX 初始化时启动更新子进程。只约束本次渲染的进程树。
    try:
        import win32job
    except ImportError:
        raise SystemExit("Windows RTX 需要 pywin32 来清理渲染子进程")
    job=win32job.CreateJobObject(None,"")
    try:
        info=win32job.QueryInformationJobObject(job,win32job.JobObjectExtendedLimitInformation)
        info["BasicLimitInformation"]["LimitFlags"]|=win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        win32job.SetInformationJobObject(job,win32job.JobObjectExtendedLimitInformation,info)
        with subprocess.Popen(cmd,cwd=cmd[0].parent,env=env,stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW) as child:
            try:
                win32job.AssignProcessToJobObject(job,int(child._handle))
                output,_=child.communicate(timeout=1800)
            except BaseException:
                child.kill()
                raise
            return subprocess.CompletedProcess(cmd,child.returncode,output)
    finally:
        job.Close()


def trace(args,png,size,samples,exposure,angle):
    root = Path(CONFIG.read_text("utf8").strip())
    exe = root / RTX / "vk_gltf_renderer.exe"
    preset = STUDIOS[args.studio]
    hdr = (args.hdr or root / preset["hdr"]).resolve(strict=True)
    env = os.environ.copy()
    env["PATH"] = str(root / CUDA / "bin") + os.pathsep + env["PATH"]
    model = png.with_suffix(".glb")
    rotation=preset["rotation"] if args.env_rotation is None else args.env_rotation%360
    rot = math.radians(rotation)/2
    cmd = [exe, "--headless", "--scenefile", model, "--hdrfile", hdr, "--envSystem", "1",
           "--envRotation","0",str(math.sin(rot)),"0",str(math.cos(rot)), "--size", *map(str,size),
           "--renderSystem","0","--frames","0","--ptMaxSamples",str(samples),"--ptAdaptiveSampling","1",
           "--tmMethod","3","--tmAutoExposure","0","--tmExposure",str(exposure),
           "--dlssEnable","0","--oidnEnable","0","--optixEnable","1",
           "--optixAutoDenoiseEnabled","1","--optixAutoDenoiseSpp",str(samples//2),
           "--output",png,"--gltfCamera","0"]
    result=run_renderer(cmd,env)
    log = result.stdout.decode("utf8","replace")
    count = re.search(r"HEADLESS_SUMMARY .*?effective_spp=(\d+)",log)
    timing = re.search(r"DENOISER_TIMING optix .*?invoke_gpu_ms=([0-9.]+)",log)
    if (result.returncode or "VK_ERROR_" in log or not count or int(count[1]) != samples or not timing
            or float(timing[1]) <= 0 or "HDR environment:" not in log):
        raise SystemExit("RTX、HDR 或 OptiX 未通过验收\n" + log[-2400:])
    return dict(engine="Vulkan RTX",hdr=hdr.name,spp=samples,optix_gpu_ms=float(timing[1]),
                studio=args.studio,exposure=exposure,angle=angle,env_rotation=rotation)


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


def proxy_files(work):
    return {name: digest(work/name) for name in ("mesh.obj", "colored.glb")}


def prepare_proxy(args, work, root):
    """仅复用用户指定、输入与产物均可校验的 TripoSR 粗模。"""
    key = digest(args.source)
    if args.reuse_proxy:
        old = args.reuse_proxy.absolute()
        try:
            if not all(plain(old/name) and (old/name).is_file()
                       for name in ("report.json", "mesh.obj", "colored.glb")):
                raise ValueError
            meta = json.loads((old/"report.json").read_bytes())["proxy"]
            if (meta["engine"] != "TripoSR" or meta["resolution"] != 128
                    or meta["input_sha256"] != key or meta["width_mm"] != args.width_mm):
                raise ValueError
            for name in ("mesh.obj", "colored.glb"):
                shutil.copyfile(old/name, work/name)
            if meta["files_sha256"] != proxy_files(work):
                raise ValueError
        except (OSError, KeyError, TypeError, ValueError) as exc:
            raise SystemExit("粗模来源、尺寸或文件校验不符，请去掉 --reuse-proxy 重新生成") from exc
    else:
        subprocess.run([root/"env/Scripts/python.exe","-I","-B","-X","utf8",
            Path(__file__).with_name("image3d.py"),root,args.source,work,str(args.width_mm)],check=True)
        if digest(args.source) != key:
            raise SystemExit("重建过程中输入图片发生变化，请重试")
        meta = json.loads((work/"reconstruction.json").read_bytes())
        meta.update(input_sha256=key, files_sha256=proxy_files(work))
    meta["reused"] = bool(args.reuse_proxy)
    return meta


def build(args,work,source,plan):
    glb=work/"model.glb"
    png=work/"render.png"
    if args.reuse:
        old=args.reuse
        report=json.loads((old/"report.json").read_bytes())
        original=(old/"source.pipe").read_bytes()
        if (re.search(rb"\b(?:load|import)\s*\(",original) or b".hdr" in original.lower()
                or hashlib.sha256(original).hexdigest()!=report.get("source_sha256")
                or digest(old/"model.glb")!=report.get("model_sha256")):
            raise SystemExit("外部资源、源脚本或模型校验不符，请去掉 --reuse 重新构建")
        if report.get("pbr") and (args.pbr or original!=source):
            raise SystemExit("换贴图或改色时请从原计划重建")
        for key in ("assembly","candidates","winner","sweeps","tour"):
            report.pop(key,None)
        if original==source:
            shutil.copyfile(old/"model.glb",glb)
        elif plan and args.edit and (old/"plan.json").is_file():
            recolor(old,plan,args.size[0]/args.size[1],original,old/"model.glb",glb)
        else:
            raise SystemExit("源脚本已改变，请去掉 --reuse 重新构建")
        for key in ("proof","images","rendering","size","total_s","build_s","plan","edits","repairs"):
            report.pop(key,None)
    else:
        # Bob 也用 --size 写入 GLB 相机的宽高比，独立 RTX 出图时同样需要传入。
        flags=["--scene","--out",glb,"--size","%dx%d"%tuple(args.size)]
        if not args.rtx:
            flags += ["--render",png,"--spp",str(args.spp)]
        report=bob(source,args.source.parent,*flags)
    report.pop("written",None)
    report["source_sha256"]=hashlib.sha256(source).hexdigest()
    report["model_sha256"]=digest(glb)
    report["reused"]=bool(args.reuse)
    parts=list(report["parts"].values())
    if not parts or any(not p["watertight"] or p["volume"]<=0 for p in parts):
        raise SystemExit("存在空件或未封闭零件，请用 bob eval --full 定位")
    for warning in report.get("warnings",[]):
        print("Bob 警告",warning,file=sys.stderr)
    report["uv_precision"]=file_uv(glb)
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


def metered_exposure(level,stats):
    """只对过暗或过亮的主体限幅校正，保留原有的明暗风格。"""
    mean=stats.get("mean",128)
    if 85<=mean<=175:
        return level
    factor=(110 if mean<85 else 155)/max(1,mean)
    return round(min(100,level*max(.5,min(2,factor))),4)


def photos(args,work,report):
    parts=list(report["parts"].values())
    preset=STUDIOS[args.studio]
    exposure=args.exposure or preset["exposure"]
    angles=[args.angle]
    if args.views>1:
        start=preset["yaw"] if args.angle is None else args.angle
        angles=[start+360*i/args.views for i in range(args.views)]
    if args.candidates:
        pool=[args.studio]+[k for k in STUDIOS if k!=args.studio]
        trials=[]
        for j,studio in enumerate(pool[:args.candidates]):
            args.studio=studio
            level=args.exposure or STUDIOS[studio]["exposure"]
            angle=args.angle if args.angle is not None else STUDIOS[studio]["yaw"]
            trial=work/f"candidate-{j+1:02}.png"
            size=[max(1,round(n*400/max(args.size))) for n in args.size]
            render_rtx(args,parts,work,trial,angle,size,16,level)
            stats,_=review(work/"model.glb",trial,args.focus_part)
            initial=level
            if args.exposure is None and not set(stats["issues"])-{"dark","bright"}:
                adjusted=metered_exposure(level,stats)
                if adjusted!=level:
                    corrected=work/f"meter-{j+1:02}.png"
                    render_rtx(args,parts,work,corrected,angle,size,16,adjusted)
                    revised,_=review(work/"model.glb",corrected,args.focus_part)
                    if score(revised) is not None and (score(stats) is None or score(revised)>=score(stats)):
                        corrected.replace(trial)
                        stats,level=revised,adjusted
            trials.append(dict(studio=studio,angle=angle,file=trial.name,score=score(stats),
                               initial_exposure=initial,exposure=level,**stats))
        report["candidates"]=trials
        good=[t for t in trials if t["score"] is not None]
        if not good:
            raise SystemExit("候选均未通过 "+json.dumps(trials))
        best=max(good,key=lambda t:t["score"])
        report["winner"]=best["file"]
        args.studio=best["studio"]
        preset=STUDIOS[args.studio]
        angles=[best["angle"]]
        exposure=best["exposure"]
        for t in trials:
            yield work/t["file"]
    def shot(i):
        png=work/("render.png" if not i else f"view-{i+1:02}.png")
        angle=angles[i]
        position=None
        level=exposure
        attempts=[]
        if args.proof:
            size=[max(1,round(n*400/max(args.size))) for n in args.size]
            if min(size)<32:
                raise SystemExit("小样宽高比过大，请使用更接近的宽高")
            for attempt in range(1,4):
                trial=work/f"proof-{i+1:02}-{attempt}.png"
                render_rtx(args,parts,work,trial,angle,size,16,level,position)
                stats,corrected=review(work/"model.glb",trial,args.focus_part)
                attempts.append(dict(view=i+1,file=trial.name,angle=angle,exposure=level,position=position,**stats))
                issues=stats["issues"]
                if not issues:
                    break
                if "near_plane" in issues:
                    angle=preset["yaw"] if angle is None else angle
                    position=None
                elif set(issues)&{"edge","small","offscreen"}:
                    position=corrected
                if "dark" in issues:
                    level=min(level*(8 if stats["black"]>0.9 else 3),100)
                elif "bright" in issues:
                    level/=8 if stats["white"]>0.9 else 3
            else:
                raise SystemExit("三次小样未通过，终止交付 "+json.dumps(attempts))
        if args.rtx:
            info=render_rtx(args,parts,work,png,angle,args.size,args.spp,level,position)
        else:
            info=dict(engine="Bob",spp=args.spp)
        entry=dict(file=png.name,**info,**inspect_image(png,args.size))
        if args.proof:
            entry["subject"],_=review(work/"model.glb",png,args.focus_part)
            if entry["subject"]["issues"]:
                raise SystemExit("成片复检未通过 "+json.dumps(entry))
        return entry,info,attempts

    report["workers"]=workers(args,work/"model.glb")
    with ThreadPoolExecutor(max_workers=report["workers"]) as pool:
        shots=list(pool.map(shot,range(len(angles))))
    report["images"]=[entry for entry,_,_ in shots]
    report["rendering"]=shots[0][1]
    if args.proof:
        report["proof"]=[a for _,_,attempts in shots for a in attempts]
        for a in report["proof"]:
            yield work/a["file"]
    for entry in report["images"]:
        yield work/entry["file"]
    for index,key in enumerate(dict.fromkeys(args.closeup),1):
        from review import aim
        names={name for name in report["parts"] if name==key or name.split("__",1)[0]==key}
        png=work/f"detail-{index:02}.png"
        lens=aim(work/"render.glb",png.with_suffix(".glb"),names)
        info=trace(args,png,args.size,args.spp,report["rendering"]["exposure"],angles[0])
        stats,_=review(work/"model.glb",png,key,names)
        if stats["issues"] or stats.get("visible",0)<0.55:
            raise SystemExit("特写未通过，调整机位或遮挡物 "+key+" "+json.dumps(stats))
        report["images"].append(dict(file=png.name,closeup=key,camera=lens,subject=stats,**info))
        yield png


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path,help="Bob .pipe、中文 .txt、零件计划 .json 或产品参考图")
    parser.add_argument("--terrace",action="store_true",help="湖岸花园、玻璃移门、栈桥与风雾")
    parser.add_argument("--room-kit",type=Path,help="使用已校验的山居材质目录，开启双房间漫游")
    parser.add_argument("--room",action="store_true",help="按 JSON 搭建可漫游阅读室并生成离线网页")
    parser.add_argument("--closeup", action="append",default=[],help="为组合工程追加指定物件或零件的 RTX 特写，可重复")
    parser.add_argument("--project",action="store_true",help="组合可编辑模型，按支撑关系定位和检查")
    parser.add_argument("--assets",action="store_true",help="按 JSON 导入本地 OBJ/STL 并标定高度和落点")
    parser.add_argument("--scene",action="store_true",help="按 JSON 静物计划建模并检查支撑和重心")
    parser.add_argument("--extrude-mm",type=float,help="从平面轮廓和通孔挤出指定厚度，毫米")
    parser.add_argument("--asymmetric",action="store_true",help="跟随每层椭圆中心偏移")
    parser.add_argument("--wall-mm",type=float,help="顶部开口，指定水平径向壁厚和底厚，毫米")
    parser.add_argument("--handle",choices=("left","right"),help="给对称开口杯身加把手")
    parser.add_argument("--delight",action="store_true",help="减弱参考贴图中横向缓变的明暗")
    parser.add_argument("--profile",action="store_true",help="从直立单体正视图生成 Bob 椭圆放样")
    parser.add_argument("--side",type=Path,help="配合 --profile 的右侧正交视图")
    parser.add_argument("--design",action="store_true",help="根据图片或中文短句生成三份可编辑方案并择优")
    parser.add_argument("--reference",type=Path,help="本地 PNG/JPEG 参考图，对照审查或配合 --design")
    parser.add_argument("--height-mm",type=float,help="放样主体的实际高度，毫米")
    parser.add_argument("--depth-mm",type=float,help="放样主体的最大前后深度，毫米")
    parser.add_argument("--width-mm",type=float,help="输入轮廓的目标总宽，毫米，不含另加的把手")
    parser.add_argument("--edit",action="append",default=[],help="修改计划属性，例如 body.material=gold")
    parser.add_argument("output",type=Path,help="新建交付目录")
    parser.add_argument("--pbr",type=Path,help="GLB/RTX 的逐零件纹理清单")
    parser.add_argument("--assembly",choices=["report","strict"],help="静态网格装配检查")
    parser.add_argument("--tolerance",type=float,default=0.05,help="装配间隙阈值，毫米")
    parser.add_argument("--candidates",type=int,choices=range(4,9),help="自动选择 4–8 组灯光与机位之一")
    parser.add_argument("--focus-part",help="估计关键零件可见比例")
    parser.add_argument("--rtx",action="store_true",help="使用 NVIDIA 路径追踪和 OptiX")
    parser.add_argument("--env-rotation",type=float,help="RTX 环境光绕竖轴绝对旋转角度，单位度")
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
    parser.add_argument("--proof",action="store_true",help="逐机位主体审图与自动纠错，需要 Pillow")
    parser.add_argument("--reuse-proxy",type=Path,help="复用相同原图和宽度的 TripoSR 交付目录，仍用 Bob 重新出图")
    parser.add_argument("--reuse",type=Path,help="复用同一脚本先前的交付目录")
    parser.add_argument("--quality",choices=("preview","standard","cinematic"),help="视频预览、标准或 RTX 离线光追")
    parser.add_argument("--mp4",action="store_true",help="导出 H.264 视频")
    parser.add_argument("--shot",choices=(*SHOTS,"bank"),help="产品默认 orbit，--room 默认漫游，--terrace 可选 bank 侧岸横移")
    parser.add_argument("--video-size",type=int,nargs=2,help="视频宽高，preview 默认 1280 720，其他默认 1920 1080")
    parser.add_argument("--seconds",type=float,help="时长 0.2 至 60 秒，默认 4 秒")
    parser.add_argument("--fps",type=int,choices=(30,60,90,120),help="MP4 帧率，默认 60")
    parser.add_argument("--encoder",choices=("auto","h264_nvenc","libx264"))
    parser.add_argument("--resume",type=Path,help="中断时可复用，成片验收后清理当前序列")
    parser.add_argument("--keep-frames",action="store_true",help="保留 --resume 帧，用于多次编码")
    parser.add_argument("--rig",type=Path,help="按零件名定义运动的 JSON")
    parser.add_argument("--video-spp",type=int,help="时间轴或 RTX 每像素采样数，默认分别 4 与 32")
    args=parser.parse_args()
    if args.terrace and (not args.room_kit or args.assembly):
        parser.error("--terrace 需要 --room --room-kit 目录，不能把植物面片当作机械装配")
    kit_hdr=None
    if args.room_kit:
        if not args.room or args.pbr or args.hdr:
            parser.error("--room-kit 需要 --room，使用配套环境光和贴图")
        if any(find_spec(k) is None for k in ("cv2","numpy","PIL")):
            parser.error("材质包需要 OpenCV、numpy、Pillow")
        from room_kit import prepare
        kit_hdr=prepare(args.room_kit,terrace=args.terrace)
        if args.rtx:
            args.hdr=kit_hdr
            if args.env_rotation is None:
                args.env_rotation=195
    if args.shot=="bank" and not (args.room and args.terrace):
        parser.error("bank 镜头需要 --room --terrace")
    if args.room:
        if (args.source.suffix.lower()!=".json" or args.scene or args.rig or args.reuse or args.edit
                or args.reference or args.proof or args.candidates or args.focus_part or args.gif
                or args.views!=1 or args.angle is not None or args.shot not in (None,"bank") or args.quality=="cinematic"):
            parser.error("--room 需要独立的房间 JSON，使用室内机位和默认漫游视频，不支持产品机位或拆装参数")
        args.web=True
        args.no_floor=args.rtx
    if args.scene:
        if args.source.suffix.lower()!=".json" or args.reuse:
            parser.error("--scene 使用 JSON 计划重新建模，不支持 --reuse")
        if any(find_spec(k) is None for k in ("PIL","numpy","manifold3d")):
            parser.error("静物场景依赖 Pillow、numpy 和 manifold3d")
        args.assembly=args.assembly or "strict"
    if not 0<=args.tolerance<=1 or (not args.assembly and args.tolerance!=0.05):
        parser.error("请配合 --assembly 使用 0 至 1 毫米的阈值")
    if args.pbr and not (args.rtx or args.project):
        parser.error("--pbr 需要 RTX。Bob 原生渲染不读取 GLB 贴图")
    if args.candidates and args.views!=1:
        parser.error("择优输出单张，不能同时指定多视角输出")
    if args.candidates or args.focus_part:
        args.proof=True
    if not args.mp4 and any(v is not None for v in (args.fps,args.seconds,args.shot,args.encoder,args.video_size,args.resume,args.quality,args.video_spp)):
        parser.error("视频参数需要 --mp4")
    args.quality=args.quality or "standard"
    cinematic=args.quality=="cinematic"
    if cinematic:
        args.rtx=True
        if args.shot=="timeline":
            parser.error("原生时间轴请使用 standard，RTX 仅支持 GLB 机位与刚体动画")
        if find_spec("numpy") is None:
            parser.error("RTX 离线视频需要 numpy")
    if args.video_spp is not None and ((args.shot!="timeline" and not cinematic)
            or not (8 if cinematic else 1)<=args.video_spp<=1024):
        parser.error("采样数仅用于 timeline 1–1024 或 cinematic 8–1024")
    args.video_spp=args.video_spp or (32 if cinematic else 4)
    args.video_size=args.video_size or ([1280,720] if args.quality=="preview" else [1920,1080])
    if args.shot=="tour":
        if not args.project or not args.closeup:
            parser.error("tour 需要 --project 及至少一个 --closeup")
        args.rtx=True
        if args.seconds is None:
            args.seconds=min(60,2*(len(set(args.closeup))+1))
    args.seconds=(14 if args.terrace and args.shot!="bank" else 8 if args.room else 4) if args.seconds is None else args.seconds
    args.fps=args.fps or 60
    args.shot=args.shot or ("walk" if args.room else "orbit")
    args.encoder=args.encoder or "auto"
    if not 0.2<=args.seconds<=60 or any(v%2 or not 128<=v<=3840 for v in args.video_size):
        parser.error("时长应为 0.2–60 秒，宽高均需为 128–3840 范围内的偶数")
    need_web=args.web or (args.mp4 and not cinematic and args.shot!="timeline")
    if args.rig and not (need_web or cinematic):
        parser.error("--rig 需要 --web 或 GLB 视频")
    if args.keep_frames and not args.resume:
        parser.error("--keep-frames 需要 --resume 指定缓存目录")
    if args.resume and args.resume.resolve().is_relative_to(args.output.resolve()):
        parser.error("帧缓存必须放在输出目录之外")
    start=time.perf_counter()
    if args.env_rotation is not None and (not args.rtx or not math.isfinite(args.env_rotation)):
        parser.error("--env-rotation 需要 RTX 和有限角度")
    if not args.rtx and (args.hdr or args.no_floor or args.studio or args.angle is not None
                         or args.views!=1 or args.reuse or args.proof or args.exposure is not None):
        parser.error("摄影棚、复用与视角参数需要 --rtx")
    if not 1<=args.views<=8 or (args.angle is not None and not math.isfinite(args.angle)):
        parser.error("视角数应为 1–8，方位角应为有限数字")
    args.source=args.source.resolve(strict=True)
    if args.output.exists():
        parser.error("输出已存在，请使用新目录")
    suffix=args.source.suffix.lower()
    photo=suffix in (".png",".jpg",".jpeg")
    if (not photo and suffix not in (".pipe",".json",".txt")) or not args.source.is_file():
        parser.error("请输入 .pipe、.txt、.json 或单物体 PNG/JPEG 文件")
    if photo and (not args.width_mm or not 1<=args.width_mm<=100000 or args.reuse):
        parser.error("图片需要 --width-mm 1–100000，不能使用 --reuse")
    for value in (args.height_mm,args.depth_mm):
        if value is not None and (not args.profile or not 1<=value<=100000):
            parser.error("--height-mm 和 --depth-mm 需配合 --profile，范围 1–100000 毫米")
    if not photo and args.width_mm is not None:
        parser.error("--width-mm 仅用于图片")
    if args.closeup and not (args.project and args.rtx):
        parser.error("--closeup 需要 --project 和 --rtx")
    if args.project:
        if suffix!=".json" or args.room or args.scene or args.assets or args.reuse or args.design:
            parser.error("--project 使用独立组合清单，不与其他建模入口或 --reuse 混用")
        args.assembly=args.assembly or "strict"
    if args.assets and (suffix!=".json" or args.room or args.scene or args.reuse or args.edit or args.design):
        parser.error("--assets 需要独立的 JSON 清单，修改清单后重建")
    if args.edit and (suffix==".pipe" or photo):
        parser.error("--edit 用于中文需求或零件计划")
    if args.side and (not args.profile or not args.side.is_file()):
        parser.error("--side 需要 --profile 和有效的侧面图")
    extrude=args.extrude_mm is not None
    if args.reuse_proxy and (not photo or extrude or args.profile or args.design):
        parser.error("--reuse-proxy 仅用于 TripoSR 单图重建")
    if extrude and (not photo or args.profile or args.design or not .01<=args.extrude_mm<=100000):
        parser.error("--extrude-mm 需要单独输入正视图并指定 0.01 至 100000 毫米厚度")
    if not args.profile and (args.wall_mm is not None or args.asymmetric or args.handle or args.delight):
        parser.error("壁厚、偏心、把手和去光照需配合 --profile")
    if args.handle and (args.wall_mm is None or args.asymmetric):
        parser.error("--handle 需要 --wall-mm 和对称杯身")
    if args.delight and (args.handle or args.pbr):
        parser.error("--delight 仅用于由参考图生成的外观纹理")
    if args.profile and (not photo or args.design):
        parser.error("--profile 需要正视图，不能和 --design 同时使用")
    if (args.profile or extrude) and any(find_spec(k) is None for k in ("PIL","numpy")):
        parser.error("轮廓放样和挤出依赖 Pillow 和 numpy")
    if photo and args.reference:
        parser.error("图片输入本身就是参考图，请省略 --reference")
    if args.design and (not photo and suffix!=".txt" or args.edit or args.reuse):
        parser.error("--design 使用图片或 .txt，不接受 --edit、--reuse。修改请使用交付的 plan.json")
    if args.reference and not args.reference.is_file():
        parser.error("参考图不存在")
    if (args.design or args.reference) and any(find_spec(k) is None for k in ("PIL","numpy","onnxruntime")):
        parser.error("设计与对照依赖 Pillow、numpy 和 onnxruntime")
    if not (all(32<=v<=8192 for v in args.size) and 4<=args.spp<=4096 and (args.exposure is None or 0<args.exposure<=100)):
        parser.error("宽高范围 32–8192，采样范围 4–4096，曝光范围 (0,100]")
    if args.rtx and not CONFIG.is_file():
        parser.error("请先运行 setup_rtx.py")
    if need_web and not (ASSETS/"viewer.min.js").is_file():
        parser.error("请使用发布包，或在源码根目录运行 npm ci 和 npm run build")
    dest=args.output.absolute()
    dest.parent.mkdir(parents=True,exist_ok=True)
    plan=room=layout=None
    if args.room:
        from room import build_room
        source,room=build_room(args.source,enhanced=bool(kit_hdr),terrace=args.terrace)
    elif args.project:
        from project import compose
        source,project,instances,specs=compose(args.source,args.edit,args.size[0]/args.size[1],bob)
        args.studio=args.studio or project.get("studio","industrial")
        project["studio"]=args.studio
        args.proof=args.rtx
    elif args.assets or args.design or args.profile or extrude:
        args.proof=args.rtx
    elif args.reuse_proxy:
        root = None
    elif photo:
        from setup_tripo import CONFIG as TRIPO
        if not TRIPO.is_file():
            parser.error("请先运行 setup_tripo.py")
        root=Path(TRIPO.read_text("utf8").strip())
    elif args.scene:
        args.proof=args.rtx
    elif suffix==".pipe":
        source=expand_materials(args.source.read_text("utf-8-sig")).encode()
    else:
        layout,changes=plan_input(args.source,args.edit)
        plan=expand_layout(layout)
        source,bounds,repairs=compile_plan(plan,args.size[0]/args.size[1])
        args.studio=args.studio or plan.get("studio")
        args.proof=args.rtx
        if args.studio:
            plan["studio"]=args.studio
    if not args.design and not args.scene:
        args.studio=args.studio or "industrial"
    if args.proof and find_spec("PIL") is None:
        parser.error("投影审图需要 Pillow")
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work=Path(tmp).resolve()
        # Windows 的 bob.cmd 会再次解释批处理元字符。
        if os.name=="nt" and re.search(r'[&|<>^%!"()]',str(work)):
            parser.error("请换用不含批处理元字符的输出路径")
        if args.project and "pbr" in project:
            if args.pbr:
                parser.error("请只选工程内的 pbr 或外部 --pbr，避免覆盖")
            args.pbr=args.source
        if args.assets:
            from assets import place_assets,check_assets
            source,records,assets=place_assets(args.source,work,args.size[0]/args.size[1],bob)
            args.source=work/"assets.json"
        if args.scene:
            from still_life import prepare_scene,support_check
            layout,changes=plan_input(args.source,args.edit)
            plan=expand_layout(layout)
            captures,assets=prepare_scene(plan,args.source.parent,work)
            source,bounds,repairs=compile_plan(plan,args.size[0]/args.size[1])
            args.studio=args.studio or plan.get("studio","industrial")
            plan["studio"]=args.studio
        if args.design or args.reference:
            from design import prepare,finish
            proposed,judge,ref,vision=prepare(args,photo,work,bob)
            if args.design:
                plan=proposed
                changes=[]
                source,bounds,repairs=compile_plan(plan,args.size[0]/args.size[1])
                if not args.studio:
                    args.studio=plan["studio"]
                plan["studio"]=args.studio
        if args.profile:
            from profiles import build_profile,validate_profile
            bake=not args.pbr and not args.handle
            source,meta,views=build_profile(args.source,args.side,args.width_mm,args.size[0]/args.size[1],work,bake,
                asymmetric=args.asymmetric,wall=args.wall_mm,handle=args.handle,flatten=args.delight,
                height_mm=args.height_mm,depth_mm=args.depth_mm)
            if bake:
                args.pbr=work/"surface.json"
        elif extrude:
            from profiles import extrude_mask
            source,plate=extrude_mask(args.source,args.width_mm,args.extrude_mm,args.size[0]/args.size[1])
        elif photo and not args.design:
            proxy = prepare_proxy(args, work, root)
            args.source=work/"proxy.pipe"
            source=b'proxy = load("mesh.obj") | smooth() | mat("plastic",color=(0.57,0.62,0.66))\n'
        glb=work/"model.glb"
        report=build(args,work,source,plan)
        if args.assets:
            check_assets(records,report)
        if room:
            from room import verify_room
            verify_room(room,report)
            if kit_hdr:
                from pbr import apply_maps
                report["pbr"]=apply_maps(glb,args.room_kit,room_kit=True,terrace=room if args.terrace else None)
                report["model_sha256"]=digest(glb)
            report["room"]=room
        if args.profile:
            validate_profile(glb,meta,views,report)
        if extrude:
            part=report["parts"]["body"]
            dims=[1000*(b-a) for a,b in zip(part["bbox_min"],part["bbox_max"])]
            if (report.get("warnings") or part["components"]!=1 or part["genus"]!=plate["holes"]
                 or any(abs(x-y)>.001 for x,y in zip(dims,plate["size_mm"]))):
                raise SystemExit("挤出模型的尺寸、孔数或连通性异常")
            report["extrusion"]=plate
        if plan:
            check_parts(bounds,report,plan)
            report.update(edits=changes,repairs=repairs)
            (work/"plan.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding="utf8")
        report.pop("layout",None)
        if layout is not None and layout is not plan:
            report["layout"]={"definitions":len(layout["parts"]),"instances":len(plan["parts"])}
            (work/"layout.json").write_text(json.dumps(layout,ensure_ascii=False,indent=2),encoding="utf8")
        report.pop("project",None)
        if args.project:
            if report["parts"].keys()!=specs.keys():
                raise SystemExit("组合工程的零件名与模型不符")
            if any(k not in instances and k not in specs for k in args.closeup):
                parser.error("特写需要物件名或完整零件名")
            report["project"]=instances
        else:
            specs=records if args.assets else plan["parts"] if plan else {}
        contacts={k:p["contacts"] for k,p in specs.items() if p.get("contacts")}
        if contacts and not args.assembly:
            raise SystemExit("检查指定接头请加 --assembly strict 或 --assembly report")
        if args.assembly:
            from assembly import solids, inspect
            parents={k:p.get("parent") for k,p in specs.items()}
            bodies=solids(glb)
            report["assembly"]=inspect(bodies,parents,args.tolerance,contacts)
            if contacts:
                report["assembly"]["contacts"]=contacts
            if args.scene:
                support_check(bodies,parents,report["assembly"])
                report["captures"]=captures
            if report["assembly"]["issues"] and args.assembly=="strict":
                raise SystemExit("装配检查失败 "+json.dumps(report["assembly"]["issues"]))
        if args.pbr or (args.scene and captures):
            from pbr import apply_maps
            if args.project:
                from pbr import project_maps
                maps=project_maps(glb,args.pbr,project,instances,work)
            else:
                maps=apply_maps(glb,args.pbr,wrap=args.profile and not args.handle) if args.pbr else {}
            if args.scene and captures:
                maps.update(apply_maps(glb,work/"surfaces.json"))
            report["pbr"]=maps
            report["model_sha256"]=digest(glb)
        if kit_hdr or args.pbr or (args.scene and captures):
            report["uv_precision"]=file_uv(glb)
        if report["uv_precision"]["risk"]:
            print("请复核半精度 UV",report["uv_precision"]["risk"],file=sys.stderr)
        if args.focus_part and args.focus_part not in report["parts"]:
            parser.error("指定零件不存在")
        report["build_s"]=round(time.perf_counter()-start,4)
        report.pop("video",None)
        report.pop("vision",None)
        if args.reuse:
            report.pop("captures",None)
            report.pop("room",None)
        rig=load_rig(args.rig,report["parts"])
        args.motion_bounds=None
        report.pop("motion_bounds",None)
        if any(item.get("swing_deg") for item in rig.values()):
            from cinematic import motion_bounds
            args.motion_bounds=report["motion_bounds"]=motion_bounds(report["parts"],rig)
        if args.shot=="mechanism" and not any(item.get("turns") or item.get("swing_deg") for item in rig.values()):
            parser.error("联动视频需要 --rig 指定 turns 或 swing_deg")
        if args.assembly and (args.shot=="mechanism" or cinematic and args.shot in ("assemble","explode","showcase")):
            from cinematic import check_path
            report["assembly"]["motion"]=check_path(bodies,args,report["parts"],rig)
        files=[glb,*photos(args,work,report)]
        if args.terrace and args.rtx:
            from shore import lookout
            shore=work/"shore.png"
            lookout(glb,shore.with_suffix(".glb"),room)
            info=trace(args,shore,args.size,args.spp,min(1,args.exposure or 1),None)
            report["images"].append(dict(file=shore.name,**info,**inspect_image(shore,args.size)))
            files.append(shore)
        if args.design or args.reference:
            files.extend(finish(work,report,judge,ref,vision))
        if args.profile:
            if bake:
                files.extend([work/"surface.png",work/"surface.json"])
        elif photo and not args.design and not extrude:
            report["proxy"]=proxy
            files.extend([work/"mesh.obj",work/"colored.glb"])
        if args.scene or args.assets:
            files.extend(assets)
        if args.project:
            (work/"project.json").write_text(json.dumps(project,ensure_ascii=False,indent=2),encoding="utf8")
            files.append(work/"project.json")
            if args.pbr:
                files.append(work/"maps")
        if plan:
            files.append(work/"plan.json")
            if "layout" in report:
                files.append(work/"layout.json")
        args.tour=None
        if args.shot=="tour":
            from video import camera_tour
            args.tour=camera_tour(work,report["images"],args.video_size,args.fps,round(args.fps*args.seconds))
            (work/"tour.json").write_text(json.dumps(args.tour,ensure_ascii=False),encoding="utf8")
            files.append(work/"tour.json")
            report["tour"]=args.tour["stops"]
        if need_web:
            web(work/"viewer.html",glb,args.source.stem,rig,room,kit_hdr,args.motion_bounds,
                dict(project=project,instances=instances,tour=args.tour) if args.project else None)
        if room:
            (work/"room.json").write_bytes(args.source.read_bytes())
            files.append(work/"room.json")
        if args.rig:
            (work/"rig.json").write_bytes(args.rig.read_bytes())
            files.append(work/"rig.json")
        if args.mp4:
            report["video"]=movie(args,work,source,bob,report,rig,trace)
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
        if args.mp4 and args.resume and not args.keep_frames:
            from cleanup import clear_frames
            cache,suffix=args.completed_cache
            video=report["video"]
            clear_frames(cache,dest/"motion.mp4",video["audit"],video["frames"],suffix)
        print(dest,report["rendering"])


if __name__=="__main__":
    main()
