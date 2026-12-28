"""为同一路线的两份 UE 近景检查输出离线同步复核页。"""

import argparse
import json
import os
from pathlib import Path
from urllib.parse import quote


def inspection(folder, output):
    folder = folder.resolve(strict=True)

    def read(name):
        return json.loads((folder / name).read_bytes())

    movie = read("movie.json")
    audit = read("audit.json")
    regions = read("regions.json")
    clip = folder / "Lakeside.mp4"
    if not (
        clip.is_file()
        and movie.get("success")
        and movie["fps"] == 120
        and movie["frames"] == 600
        and audit["decoded"] == audit["distinct"] == 600
        and audit.get("cuts") == [150, 300, 450]
    ):
        raise SystemExit("需要已验收的 600 帧近景原片和统计记录")
    for i, key in enumerate(("glass", "rail", "books", "shelf")):
        for part, offset, count in (("moving", 7, 129), ("still", 136, 14)):
            rec = regions[key][part]
            if (rec["start"], rec["frames"], rec["fps"]) != (i * 150 + offset, count, 120) or not 0 <= rec[
                "over20_pct"
            ] <= 100:
                raise SystemExit("近景区域或帧范围不匹配")
    return dict(src=quote(Path(os.path.relpath(clip, output.parent)).as_posix()), regions=regions)


def compare(before, after, output):
    if output.suffix.lower() != ".html" or output.exists():
        raise SystemExit("请使用新的 HTML 文件名")
    pair = [inspection(folder, output) for folder in (before, after)]
    if pair[0]["src"] == pair[1]["src"]:
        raise SystemExit("请选择不同的近景记录")
    for key in ("glass", "rail", "books", "shelf"):
        for phase in ("moving", "still"):
            if pair[0]["regions"][key][phase]["roi"] != pair[1]["regions"][key][phase]["roi"]:
                raise SystemExit("两组检查区域不同")
    template = (Path(__file__).resolve().parents[1] / "assets/compare.html").read_text("utf8")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf8") as dest:
        dest.write(template.replace("__DATA__", json.dumps(pair, allow_nan=False).replace("<", r"\u003c")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    compare(args.before, args.after, args.output.resolve())
