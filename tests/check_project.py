"""验证组合工程的父子位姿、跨物件接触、快照和坏输入拦截。"""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=root / "skills/yf-3d")
scripts = parser.parse_args().skill.resolve() / "scripts"
sys.path.insert(0, str(scripts))
from project import compose
from render import bob

with tempfile.TemporaryDirectory() as folder:
    wd = Path(folder)
    model = wd / "support.json"
    model.write_text(json.dumps(dict(parts=dict(top=dict(shape="box", size=[120, 80, 12], material="wood")))))
    src = wd / "test.json"
    spec = dict(
        models=dict(block=dict(file=model.name), bottle=dict(brief="墨绿香水瓶 宽45毫米")),
        objects=dict(
            a=dict(model="bottle", on="table.top", xy_mm=[22, 0]),
            b=dict(model="bottle", on="table.top", xy_mm=[-22, 0]),
            table=dict(model="block", xy_mm=[25, 4], yaw=90, scale=1.5),
        ),
    )

    def run(src, out, *extra, bad=False):
        r = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                scripts / "render.py",
                src,
                out,
                "--project",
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
        if bad:
            assert r.returncode and not out.exists() and "装配检查失败" in r.stderr, r.stderr
            return
        assert r.returncode == 0, r.stderr
        return json.loads((out / "report.json").read_bytes())

    for change in (dict(on="a.bottle"), dict(on="missing.top"), dict(scale=True), dict(xy_mm=[0])):
        invalid = deepcopy(spec)
        invalid["objects"]["a"].update(change)
        src.write_text(json.dumps(invalid))
        try:
            compose(src, [], 1, bob)
        except SystemExit:
            continue
        raise AssertionError(change)
    for file in ("../support.json", str(model), "absent.json"):
        invalid = deepcopy(spec)
        invalid["models"]["block"]["file"] = file
        src.write_text(json.dumps(invalid))
        try:
            compose(src, [], 1, bob)
        except SystemExit:
            continue
        raise AssertionError(file)
    src.write_text(json.dumps(spec))
    run(src, wd / "overlap", bad=True)
    run(src, wd / "gap", "--edit", "a.xy_mm=[100,0]", bad=True)
    out = wd / "good"
    report = run(src, out, "--edit", "a.xy_mm=[28,0]", "--edit", "a.bottle.material=#123456")
    assert not report["assembly"]["issues"]
    assert report["project"]["a"]["origin_mm"] == [25, 46, 18]
    assert report["project"]["b"]["origin_mm"] == [25, -29, 18]
    assert report["project"]["a"]["yaw"] == 90 and report["project"]["a"]["scale"] == 1.5
    assert report["project"]["b"]["edits"] == []
    assert report["assembly"]["contacts"]["a__bottle"] == ["table__top"]
    model.unlink()
    again = run(out / "project.json", wd / "repeat")
    assert report["model_sha256"] == again["model_sha256"]
    assert (out / "source.pipe").read_bytes() == (wd / "repeat/source.pipe").read_bytes()
print("通过引用隔离、局部修改、支撑位姿、穿插与悬空拒绝、离线重建")
