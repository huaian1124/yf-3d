"""验证参数锁定、拒识、实际候选渲染与仅对照路径。"""

import argparse
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile

repo = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=repo / "skills/yf-3d")
scripts = parser.parse_args().skill.resolve() / "scripts"
sys.path.insert(0, str(scripts))
from design import PRIMARY, variant
from planner import brief, parse_brief, compile_plan, COLORS
from vision import identify, LABELS, OTHER

assert set(PRIMARY) == set(LABELS)
for name, key in PRIMARY.items():
    text = "深蓝" + name
    base = brief(text)
    original = copy.deepcopy(base)
    for step in (1, 2):
        plan = variant(base, parse_brief(text), [{}] * step, None)
        main = plan["parts"][key]
        assert main["material"] == COLORS["深蓝"]
        assert main["size"][0] == original["parts"][key]["size"][0]
        compile_plan(plan, 4 / 3)
    assert base == original

for exemplar, gap, label in [(0.8, 0.08, "台灯"), (0.92, 0.01, "台灯"), (0.94, 0.08, OTHER[0])]:
    top = dict(product="台灯", score=0.72, exemplar=exemplar, text=0.24)
    ref = dict(summary=dict(matches=[top, dict(score=0.72 - gap)], text_top=[(label, 0.4)]))
    try:
        identify(ref)
    except SystemExit as err:
        assert "候选" in str(err)
    else:
        raise AssertionError("类别不明确时不应强行选择")

photo = repo / "examples/reference-lamp.png"
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)

    def run(source, name, *flags, error=None):
        dest = folder / name
        cmd = [
            sys.executable,
            "-X",
            "utf8",
            scripts / "render.py",
            source,
            dest,
            "--size",
            "400",
            "300",
            "--spp",
            "8",
            *flags,
        ]
        result = subprocess.run(cmd, capture_output=True, encoding="utf8", errors="replace")
        if error:
            assert result.returncode and error in result.stderr and not dest.exists(), result.stderr
            return
        assert result.returncode == 0, result.stderr
        assert (dest / "review.md").is_file()
        return json.loads((dest / "report.json").read_bytes())["vision"]

    empty = folder / "empty.txt"
    empty.write_text("")
    run(empty, "empty", "--design", error="缺少产品名")
    run(photo, "missing", "--design", error="--width-mm")
    speaker = repo / "examples/speaker.txt"
    run(speaker, "conflict", "--design", "--reference", photo, error="参考图更接近")
    audit = run(speaker, "audit", "--reference", photo)
    assert "category_conflict" in audit["advisories"] and "winner" not in audit
    assert json.loads((folder / "audit/plan.json").read_bytes()) == brief(speaker.read_text("utf-8-sig"))
    result = run(photo, "lamp", "--design", "--width-mm", "240")
    assert len(result["options"]) == 3 and result["request"]["product"] == "台灯"
    assert result["final"][0]["foreground"] == "projection"
    assert result["options"][0]["silhouette_iou"] + 0.1 < max(
        x["silhouette_iou"] for x in result["options"]
    )
    lamp = folder / "lamp"
    assert "stem 高度由" in (lamp / "review.md").read_text("utf8")
    winner = lamp / (result["winner"] + ".json")
    assert winner.read_bytes() == (lamp / "plan.json").read_bytes()
    plan = json.loads(winner.read_bytes())
    assert plan["parts"]["shade"]["size"][0] == 240
    assert abs(plan["parts"]["stem"]["size"][1] - 245) < 15
    assert compile_plan(plan, 4 / 3)[0] == (lamp / "source.pipe").read_bytes()
    review = run(winner, "recheck", "--reference", photo)
    assert "winner" not in review and review["final"][0]["silhouette_iou"] > 0.9
    print("设计与复核通过", result["winner"], review["final"][0]["silhouette_iou"])
