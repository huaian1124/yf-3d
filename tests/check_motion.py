"""比较同机位导览片段的局部闪动。只读两段未裁剪的 1080p120 近景测试视频。"""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

REGIONS = (
    ("glass", 180, 200, 1480, 680),
    ("rail", 590, 100, 850, 860),
    ("books", 650, 360, 590, 450),
    ("shelf", 860, 245, 740, 635),
)


def sample(first, center, last):
    # 在角点上双向跟踪。重投影误差过大时，遮挡和运动很容易被误报为闪烁。
    h, w = center.shape
    points = cv2.goodFeaturesToTrack(center, 240, 0.01, 8)
    if points is None:
        return []

    def track(other):
        dest, ok, _ = cv2.calcOpticalFlowPyrLK(center, other, points, None)
        back, valid, _ = cv2.calcOpticalFlowPyrLK(other, center, dest, None)
        error = np.max(np.abs(back - points), axis=2)
        px, py = dest[:, :, 0], dest[:, :, 1]
        mask = (ok > 0) & (valid > 0) & (error < 0.65) & (px >= 1) & (px < w - 1) & (py >= 1) & (py < h - 1)
        return cv2.remap(other, dest, None, cv2.INTER_LINEAR).astype(np.int16), mask

    a, m = track(first)
    c, n = track(last)
    b = cv2.remap(center, points, None, cv2.INTER_LINEAR).astype(np.int16)
    # 只计中间帧的局部极值，单向明暗变化的贡献为零。
    delta = np.maximum(0, np.maximum(np.minimum(b - a, b - c), np.minimum(a - b, c - b)))
    return delta[m & n].tolist()


def measure(path):
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened() or abs(cap.get(cv2.CAP_PROP_FPS) - 120) > 0.01:
        raise ValueError("需要未变速的 120 FPS 测试视频")
    result = {}
    for name, x, y, w, h in REGIONS:
        prev = []
        values = []
        for i in range(150):
            ok, frame = cap.read()
            if not ok or frame.shape[:2] != (1080, 1920):
                raise ValueError("需要四段各 150 帧的 1080p 测试视频")
            if 7 <= i <= 135:
                prev.append(cv2.cvtColor(frame[y : y + h, x : x + w], cv2.COLOR_BGR2GRAY))
                if len(prev) == 3:
                    values.extend(sample(*prev))
                    prev.pop(0)
        if len(values) < 1000:
            raise ValueError("有效跟踪点不足 " + name)
        result[name] = dict(
            samples=len(values),
            mean=round(float(np.mean(values)), 3),
            p95=float(np.percentile(values, 95)),
            over20_pct=round(float(np.mean(np.array(values) >= 20) * 100), 3),
        )
    if cap.read()[0]:
        raise ValueError("测试视频长度不符")
    cap.release()
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clips", nargs="+", type=Path)
    cv2.setNumThreads(2)
    print(json.dumps([measure(path) for path in parser.parse_args().clips], indent=2))
