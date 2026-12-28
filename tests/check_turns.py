"""从急转样例原始帧复算三处缺件和一处残差，核对逐帧汇总。"""

import argparse
import csv
from pathlib import Path

import cv2

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("gallery", type=Path)
folder = parser.parse_args().gallery


def frame(mode, index):
    path = folder / f"{mode}-{index}.png"
    image = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if image is None or image.shape != (540, 960):
        raise ValueError(f"原始帧尺寸不符 {path}")
    return image


def check(mode):
    with (folder / f"{mode}.csv").open(encoding="utf8") as source:
        rows = list(csv.DictReader(source))
    assert [int(row["frame"]) for row in rows] == list(range(60, 840))
    counts = {int(row["frame"]): int(row["pixels_gt32"]) for row in rows}
    assert all(0 <= n <= 960 * 540 for n in counts.values())
    for index in (223, 229, 235, 688, 754):
        delta = cv2.absdiff(frame(mode, index), frame("capnoc", index))
        assert counts[index] == int((delta > 32).sum())
    print(mode, "全段累计", sum(counts.values()), "单帧最高", max(counts.values()))
    return counts


old = check("capbuf")
new = check("capnearbuf")
assert sum(new.values()) < sum(old.values())
for index in (223, 235, 688, 754):
    assert new[index] < old[index], index
