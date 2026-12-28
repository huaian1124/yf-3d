"""将逐帧三维渲染交给 FFmpeg 编码。断点只复用校验通过的帧。"""
import base64
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from setup_rtx import VIDEO, VIDEO_CONFIG

SHOTS = ("orbit","push","pull","dive","explode","assemble","showcase","mechanism","timeline","tour")


LOOPS = ("orbit","showcase","mechanism","tour")


def camera_tour(work, images, size, fps, count):
    """全景与特写共用视轴。按输出宽高比保留原画面，镜头在每个目标处平滑减速。"""
    from studio import read_glb

    scene,_=read_glb(work/"render.glb")
    camera=next(n for n in scene["nodes"] if n.get("camera")==0)
    lens=scene["cameras"][0]["perspective"]
    wide=dict(position=camera["translation"],yfov=lens["yfov"])
    stops=[(None,wide)]+[(s["closeup"],s["camera"]) for s in images if "closeup" in s]
    aspect=size[0]/size[1]
    fit=max(1,lens["aspectRatio"]/aspect)
    if count<2*len(stops):
        raise SystemExit("导览帧数不足，请增加时长或减少特写")
    frames=[]
    markers=[]
    for i,(label,start) in enumerate(stops):
        end=stops[(i+1)%len(stops)][1]
        first=round(count*i/len(stops))
        length=round(count*(i+1)/len(stops))-first
        markers.append(dict(frame=first,target=label))
        a,b=[math.tan(p["yfov"]/2)*fit for p in (start,end)]
        for j in range(length):
            t=j/length
            u=t*t*(3-2*t)
            extent=a*(b/a)**u
            # 位移速度随取景宽度变化，微距处避免快速横扫。
            v=(extent-a)/(b-a) if abs(b-a)>1e-9 else u
            pos=[x+(y-x)*v for x,y in zip(start["position"],end["position"])]
            frames.append([*pos,2*math.atan(extent)])
    return dict(frames=frames,rotation=camera["rotation"],aspect=aspect,fps=fps,stops=markers)


def load_rig(path,names):
    if path is None:
        return {}
    data=json.loads(path.read_text("utf-8-sig"))
    if not isinstance(data,dict) or not set(data)<=set(names):
        raise SystemExit("运动参数的零件名应与模型匹配")
    for name,opts in data.items():
        if not isinstance(opts,dict) or not set(opts)<={"move","axis","pivot","pivot_local_mm","turns","swing_deg","color","follow"}:
            raise SystemExit(f"{name} 含未知运动参数")
        for key,val in opts.items():
            if key=="follow":
                ok=isinstance(val,str) and val!=name and val in data and len(opts)==1
            elif key=="swing_deg":
                ok=type(val) in (int,float) and 0<abs(val)<=180 and "turns" not in opts
            elif key=="color":
                ok=isinstance(val,str) and re.fullmatch("#[a-fA-F0-9]{6}",val)
            elif key=="turns":
                ok=type(val) in (int,float) and abs(val)<=1000
            else:
                ok=(isinstance(val,list) and len(val)==3 and
                    all(type(x) in (int,float) and abs(x)<=1e6 for x in val)
                    and (key!="axis" or math.hypot(*val)>1e-9))
            if not ok:
                raise SystemExit(f"{name} 的 {key} 不合法")
        if "pivot_local_mm" in opts:
            if "pivot" in opts or not isinstance(names,dict):
                raise SystemExit(f"{name} 局部支点需提供零件边界且不能与 pivot 并用")
            p=names[name]
            opts["pivot"]=[(a+b)/2+d/1000 for a,b,d in
                           zip(p["bbox_min"],p["bbox_max"],opts.pop("pivot_local_mm"))]
    # 一个刚体组只共享运动，不继承其他零件的颜色。
    for name,opts in data.items():
        if "follow" in opts:
            leader=data[opts["follow"]]
            if "follow" in leader or "pivot" not in leader or not (leader.get("swing_deg") or leader.get("turns")):
                raise SystemExit(f"{name} 需要直接跟随带明确支点的旋转件")
    for name,opts in data.items():
        if "follow" in opts:
            leader=data[opts["follow"]]
            leader.setdefault("move",[0,0,0])
            data[name]={k:v for k,v in leader.items() if k!="color"}
    return data


def tool(name):
    if VIDEO_CONFIG.is_file():
        candidate=Path(VIDEO_CONFIG.read_text("utf8").strip())/VIDEO/"bin"/(name+".exe")
        if candidate.is_file():
            return str(candidate)
    binary=shutil.which(name)
    if binary:
        return binary
    raise SystemExit(f"找不到 {name}，请安装 FFmpeg 或运行 setup_rtx.py 目录 --video-only")


def choose_encoder(ffmpeg,requested):
    for name in (["h264_nvenc","libx264"] if requested=="auto" else [requested]):
        test=subprocess.run([ffmpeg,"-v","error","-f","lavfi","-i","color=s=640x360",
                             "-frames:v","1","-c:v",name,"-f","null","-"],capture_output=True,timeout=30)
        if not test.returncode:
            return name
    raise SystemExit("H.264 编码器不可用 "+test.stderr.decode("utf8","replace")[-500:])


def timeline(source,offset,count,fps):
    # 只替换时间变量，跳过字符串、注释、参数名与更长的标识符。
    values={"frame":f"(frame+{offset})","frames":str(count),"t":f"((frame+{offset})/{fps}.0)"}
    token=r'"(?:\\.|[^"\\])*"|#[^\n]*|\b(?:frame|frames|t)\b(?!\s*=(?!=))'
    return re.sub(token,lambda m:values.get(m[0],m[0]),source.decode()).encode()


def web_frames(page_file,missing,count,args,save):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise SystemExit("WebGL 视频需安装 Python playwright 和 Chromium 或 Chrome")
    with sync_playwright() as p:
        chrome=p.chromium
        options={} if Path(chrome.executable_path).exists() else {"channel":"chrome"}
        browser=chrome.launch(headless=True,**options)
        page=browser.new_page(viewport={"width":960,"height":540},offline=True)
        page.set_content(page_file.read_text("utf8"))
        page.locator("output[hidden]").wait_for(state="attached",timeout=30000)
        loop=args.shot in LOOPS
        for i in missing:
            phase=i/(count if loop else count-1)
            data=page.evaluate("params=>window.yfFrame(...params)",[args.shot,phase,*args.video_size])
            save(i,base64.b64decode(data,validate=True))
        browser.close()


def movie(args,work,source,bob,report,rig,trace):
    ffmpeg,probe=tool("ffmpeg"),tool("ffprobe")
    encoder=choose_encoder(ffmpeg,args.encoder)
    count=round(args.fps*args.seconds)
    size="%dx%d"%tuple(args.video_size)
    native=args.shot=="timeline"
    page=work/"viewer.html"
    cinematic=args.quality=="cinematic"
    suffix="png" if native or cinematic else "jpg"
    extra={}
    if cinematic:
        from cinematic import fingerprint,render_frames
        exposure=report["rendering"]["exposure"]
        key=fingerprint(work,args,rig,exposure)
    else:
        key=hashlib.sha256(source if native else page.read_bytes())
    key.update(str((args.shot,size,count,args.fps,args.video_spp,"1.2.0")).encode())
    if args.shot=="tour":
        key.update(json.dumps(args.tour,sort_keys=True).encode())
    if args.resume and native:
        if re.search(rb'\b(?:load|import)\s*\(|\.hdr',source,re.I):
            raise SystemExit("外部网格或贴图时间轴请关闭 --resume")
        key.update(subprocess.check_output([shutil.which("bob"),"version"],timeout=60))
    cache=(args.resume/key.hexdigest()) if args.resume else work/"frames"
    if cache.is_symlink() or (args.resume and cache.resolve().parent!=args.resume.resolve()):
        raise SystemExit("帧缓存必须位于指定目录")
    cache.mkdir(parents=True,exist_ok=True)
    def image(i):
        return cache/f"{i:06}.{suffix}"
    def valid(i):
        path=image(i)
        stamp=path.with_suffix(".sha256")
        return (not path.is_symlink() and not stamp.is_symlink() and path.is_file() and stamp.is_file() and
                hashlib.sha256(path.read_bytes()).hexdigest()==stamp.read_bytes().decode("ascii","replace"))
    def save(i,data):
        path=image(i)
        if path.is_symlink() or path.with_suffix(".sha256").is_symlink():
            raise SystemExit("缓存不能包含符号链接")
        path.write_bytes(data)
        if args.resume:
            path.with_suffix(".sha256").write_text(hashlib.sha256(data).hexdigest(),encoding="ascii")
    missing=[i for i in range(count) if not args.resume or not valid(i)]
    if args.resume:
        args.completed_cache=(cache,suffix)
    if cinematic:
        extra=render_frames(work,args,report["parts"],rig,exposure,missing,count,save,trace)
    elif native:
        for start in range(0,count,8):
            length=min(8,count-start)
            if not any(i in missing for i in range(start,start+length)):
                continue
            with tempfile.TemporaryDirectory(dir=work) as chunk:
                dest=Path(chunk)/"anim.png"
                bob(timeline(source,start,count,args.fps),args.source.parent,"--size",size,"--spp",str(args.video_spp),
                    "--frames",str(length),"--fps",str(args.fps),"--render",dest)
                for index,path in enumerate(sorted(Path(chunk).glob("anim*.png"))):
                    if start+index in missing:
                        save(start+index,path.read_bytes())
    elif missing:
        web_frames(page,missing,count,args,save)
    if not all(valid(i) if args.resume else image(i).is_file() for i in range(count)):
        raise SystemExit("缺少视频帧，未编码")
    target=work/"motion.mp4"
    quality=["-preset","p5","-rc","vbr","-cq","18","-b:v","0"] if encoder=="h264_nvenc" else ["-crf","18"]
    subprocess.run([ffmpeg,"-nostdin","-v","error","-xerror","-framerate",str(args.fps),
                    "-i",f"%06d.{suffix}","-frames:v",str(count),"-an","-c:v",encoder,*quality,
                    "-pix_fmt","yuv420p","-movflags","+faststart",target],cwd=cache,check=True)
    from temporal import audit
    extra["audit"]=audit(target,ffmpeg,probe,count,args.fps,args.video_size,
                         args.shot in LOOPS)
    return dict(shot=args.shot,engine="Vulkan RTX" if cinematic else "Bob" if native else "Three.js",encoder=encoder,quality=args.quality,**extra,
                frames=count,fps=args.fps,size=args.video_size,resumed=count-len(missing),
                **({"spp":args.video_spp} if native or cinematic else {}))
