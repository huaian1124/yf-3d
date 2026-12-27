"""准备隔离的 UE 项目并在已有编辑器中运行场景导入和重开验收。"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from planner import require
from render import bob
from studio import read_glb


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage(source, dest, hdr=None, studio=False):
    source = source.resolve(strict=True)
    dest = dest.resolve()
    require(not dest.exists(), "UE 交付目录必须是新目录")
    report = json.loads((source / "report.json").read_bytes())
    require(not studio or (hdr is None and not report.get("room")), "产品棚拍不能与房间或湖岸 HDR 混用")
    glb = source / "model.glb"
    require(digest(glb) == report["model_sha256"], "模型与报告不一致")
    scene, _ = read_glb(glb)
    require(not report.get("warnings") and scene.get("scenes"), "需要无 Bob 警告的完整场景")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        root = Path(tmp) / "YFShore"
        data = root / "SourceArt"
        for folder in (data, root / "Config", root / "Content"):
            folder.mkdir(parents=True)
        shutil.copyfile(glb, data / "Shore.glb")
        scale = data / "Scale.glb"
        bob(b"meter = box(1,0.5,0.25,z0=0)\n", data, "--scene", "--out", scale)
        read_glb(scale)
        project = {
            "FileVersion": 3,
            "EngineAssociation": "",
            "Category": "Architecture",
            "Plugins": [
                {"Name": n, "Enabled": True}
                for n in ("PythonScriptPlugin", "EditorScriptingUtilities", "Interchange")
            ],
        }
        if hdr is not None:
            require(
                hdr.is_file() and hdr.suffix.lower() == ".hdr" and report.get("room", {}).get("shore"),
                "拍摄需要湖岸场景和 HDR 文件",
            )
            project["Plugins"].append({"Name": "HDRIBackdrop", "Enabled": True})
            shutil.copyfile(hdr, data / "Environment.hdr")
        if hdr is not None or studio:
            shutil.copyfile(Path(__file__).with_name("ue_capture.py"), root / "ue_capture.py")
        (root / "YFShore.uproject").write_text(json.dumps(project, indent=2), encoding="utf8")
        (root / "Config/DefaultEngine.ini").write_text(
            "[/Script/Engine.RendererSettings]\nr.GenerateMeshDistanceFields=True\nr.DynamicGlobalIlluminationMethod=1\nr.ReflectionMethod=1\nr.DefaultFeature.AutoExposure=True\n"
            "[/Script/EngineSettings.GameMapsSettings]\nEditorStartupMap=/Engine/Maps/Entry\n",
            encoding="utf8",
        )
        manifest = {
            "files": {p.name: digest(p) for p in (scale, data / "Shore.glb")},
            "studio": studio,
            "meshes": len(scene["meshes"]),
            "full_precision_uv": report.get("uv_precision", {}).get("risk", []),
            "instances": sum("mesh" in n for n in scene["nodes"]),
            "room": report.get("room"),
            "scale_cm": [25, 50, 100],
        }
        if hdr is not None:
            manifest["files"]["Environment.hdr"] = digest(data / "Environment.hdr")
        (data / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
        shutil.copyfile(Path(__file__).with_name("ue_import.py"), root / "ue_import.py")
        root.rename(dest)
    return manifest


def run(dest, editor):
    project = dest / "YFShore.uproject"
    require(
        editor.is_file() and editor.name.lower() == "unrealeditor.exe", "需要 UnrealEditor.exe 的完整路径"
    )
    manifest = json.loads((dest / "SourceArt/manifest.json").read_bytes())
    for name in ("Scale.glb", "Shore.glb"):
        require(digest(dest / "SourceArt" / name) == manifest["files"][name], "UE 输入已改变 " + name)
    script = dest / "ue_import.py"
    require(
        digest(script) == digest(Path(__file__).with_name("ue_import.py")), "请使用本版本创建的导入脚本"
    )
    cache = dest.parent / "YFDerivedDataCache"
    cache.mkdir(exist_ok=True)
    modes = ["import", "verify"]
    if "Environment.hdr" in manifest["files"]:
        require(
            digest(dest / "SourceArt/Environment.hdr") == manifest["files"]["Environment.hdr"],
            "环境文件已改变",
        )
    if manifest.get("studio") or "Environment.hdr" in manifest["files"]:
        modes.append("capture")
    for mode in modes:
        if mode == "capture":
            script = dest / "ue_capture.py"
            require(digest(script) == digest(Path(__file__).with_name("ue_capture.py")), "拍摄脚本不匹配")
        result = dest / (mode + ".json")
        require(not result.exists(), "已有导入记录，请使用新建项目")
        env = dict(os.environ, YF_UE_PHASE=mode)
        env["UE-LocalDataCachePath"] = str(cache)
        env["TEMP"] = env["TMP"] = str(cache)
        env["UE-ZenDataPath"] = str(cache / "Zen")
        subprocess.run(
            [
                editor,
                project,
                "-RenderOffscreen",
                "-unattended",
                "-NoSplash",
                "-NoSound",
                f"-ExecutePythonScript={script}",
            ],
            cwd=editor.parent,
            env=env,
            check=True,
            timeout=2700,
        )
        require(result.is_file(), "编辑器未写入验收记录，请查看工程 Saved/Logs")
        status = json.loads(result.read_bytes())
        require(status.get("success"), str(status))
        print(mode, status, flush=True)
    config = dest / "Config/DefaultEngine.ini"
    text = config.read_text("utf-8-sig")
    config.write_text(
        text.replace("EditorStartupMap=/Engine/Maps/Entry", "EditorStartupMap=/Game/Shore"), encoding="utf8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("project", type=Path)
    parser.add_argument("--editor", type=Path)
    parser.add_argument("--studio",action="store_true",help="按实际静态网格范围拍摄产品和沙盘")
    parser.add_argument("--hdr", type=Path, help="湖岸工程可选的环境光和 UE 静帧拍摄")
    args = parser.parse_args()
    stage(args.source, args.project, args.hdr, args.studio)
    print("已准备 UE 项目", args.project)
    if args.editor:
        run(args.project.resolve(), args.editor.resolve())
