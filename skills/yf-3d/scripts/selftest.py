"""在临时目录验证当前安装的建模、改稿重建与可选高帧率视频。"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from planner import require
from studio import read_glb


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="追加实体检查、120 FPS 短片和帧缓存核验")
    args = parser.parse_args()
    entry = Path(__file__).with_name("render.py")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        src = root / "验收.json"
        src.write_text(
            json.dumps(
                dict(
                    parts=dict(
                        base=dict(shape="box", size=[160, 50, 10], material="wood"),
                        pad=dict(
                            shape="box",
                            size=[22, 22, 4],
                            parent="base",
                            material="matte",
                            repeat=dict(grid=[2, 1], pitch=[120, 0]),
                        ),
                        handle=dict(
                            shape="sweep",
                            size=[12],
                            material="steel",
                            path=[[-60, 0, 14], [-60, 0, 65], [60, 0, 65], [60, 0, 14]],
                            bend=25,
                        ),
                    )
                )
            ),
            encoding="utf8",
        )

        def render(source, dest, extra=()):
            proc = subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    entry,
                    source,
                    dest,
                    "--web",
                    "--size",
                    "320",
                    "240",
                    "--spp",
                    "4",
                    *extra,
                ],
                capture_output=True,
                encoding="utf8",
            )
            require(proc.returncode == 0, proc.stderr)
            r = json.loads((dest / "report.json").read_bytes())
            model = dest / "model.glb"
            require(len(read_glb(model)[0]["meshes"]) == 4 and "handle" in r["sweeps"], "零件核验失败")
            require(hashlib.sha256(model.read_bytes()).hexdigest() == r["model_sha256"], "模型与报告不匹配")
            require((dest / "viewer.html").stat().st_size > model.stat().st_size, "交互页缺失")
            return r

        out = root / "初版"
        cache = root / "frames"
        extras = [
            "--assembly",
            "strict",
            "--mp4",
            "--seconds",
            "0.5",
            "--video-size",
            "320",
            "240",
            "--fps",
            "120",
            "--resume",
            cache,
        ]
        first = render(src, out, extras if args.full else [])
        again = render(out / "layout.json", root / "重建")
        require(first["model_sha256"] == again["model_sha256"], "从可编辑源稿重建的几何不一致")
        if args.full:
            video = first["video"]
            require(
                video["fps"] == 120 and video["audit"]["decoded"] == 60 and not first["assembly"]["issues"],
                "装配或视频验证失败",
            )
            require(not any(cache.rglob("*.jpg")), "成片未达到清理标准")
        print(
            json.dumps(
                dict(
                    meshes=4,
                    rebuild=True,
                    video_frames=60 if args.full else 0,
                    model_sha256=first["model_sha256"],
                )
            )
        )


if __name__ == "__main__":
    main()
