"""验证局部亮度反转与单向变化，并核对导出视频边界。"""

from pathlib import Path
import sys
import argparse
import numpy as np
import cv2

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--skill", type=Path, default=root / "skills/yf-3d")
parser.add_argument("--video", type=Path)
args = parser.parse_args()
sys.path.insert(0, str(args.skill.resolve() / "scripts"))
from flicker import sample, scan

cv2.setNumThreads(2)
a = np.random.default_rng(24).integers(25, 180, (180, 220), dtype=np.uint8)
b = a + 30
assert max(sample(a, a, a)) == 0
assert np.median(sample(a, b, a)) >= 25
assert np.median(sample(a, b, b + 30)) == 0
assert sample(a, np.zeros_like(a), a) == []
if args.video:
    roi = [860, 245, 740, 635]
    for box, start, count in ((roi, -1, 6), (roi, 0, 2), ([1900, 20, 100, 80], 0, 8), (roi, 598, 4)):
        try:
            scan(args.video, box, start, count)
        except ValueError:
            continue
        raise AssertionError("未拦截无效时间范围或裁剪越界")
    r = scan(args.video, roi, 457, 129)
    assert 0<r["edge"]<1500
    assert r["tracked_frames"] == 127 and r["samples"] > 1000 and 457 < r["peak"]["frame"] < 585
    print(r)
print("局部闪动与单向亮度变化检查通过")
