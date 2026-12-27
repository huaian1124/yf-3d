"""回下载校验 GitHub Release，成功后执行本地清理。"""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/yf-3d/scripts"))
from cleanup import digest, plain, release_copies

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("version", type=Path, help="已发布的 vX.Y.Z 工作目录")
parser.add_argument("--unreal", type=Path)
args = parser.parse_args()
folder = args.version.absolute()
tag = folder.name
release = folder / "release"
if not re.fullmatch(r"v\d+\.\d+\.\d+", tag) or not plain(release):
    raise SystemExit("无效的版本目录")
repo = "huaian1124/yf-3d"
result = json.loads(
    subprocess.check_output(
        ["gh", "release", "view", tag, "-R", repo, "--json", "isDraft,isPrerelease,assets"]
    )
)
assets = {a["name"]: a["digest"] for a in result["assets"]}
if (
    result["isDraft"]
    or result["isPrerelease"]
    or not {f"yf-3d-{tag}.zip", "SHA256SUMS"} <= assets.keys()
    or set(assets) != {p.name for p in release.iterdir() if p.is_file()}
):
    raise SystemExit("正式发布附件不完整")
mirror = folder / "verified"
mirror.mkdir(exist_ok=True)
if not plain(mirror):
    raise SystemExit("拒绝链接目录")
for name, expected in assets.items():
    original = release / name
    copy = mirror / name
    if not plain(original) or "sha256:" + digest(original) != expected:
        raise SystemExit("本地文件与远端不一致 " + name)
    if not copy.exists() and not copy.is_symlink():
        subprocess.run(["gh", "release", "download", tag, "-R", repo, "-D", mirror, "-p", name], check=True)
    if not plain(copy) or "sha256:" + digest(copy) != expected:
        raise SystemExit("验证副本不一致，已保留 " + name)
    print("已核验", name, flush=True)
print(release_copies(folder.parent, True, args.unreal.absolute() if args.unreal else None))
