"""在指定区域双向跟踪角点，定位可疑的单帧亮度跳变。"""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np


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


def scan(path, roi, start, count):
    x, y, w, h = roi
    if start < 0 or count < 3 or min(x, y) < 0 or min(w, h) < 16:
        raise ValueError("请提供非负帧号、至少三帧和不小于 16×16 的像素区域")
    cap = cv2.VideoCapture(str(path))
    hist = np.zeros(256, dtype=np.int64)
    edges=[]
    recent = []
    peak = None
    usable = 0
    try:
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or not 0 < fps < 10000:
            raise ValueError("无法读取视频或帧率")
        # 从头按解码顺序跳帧，避免关键帧定位带来的序号偏差。
        for i in range(start):
            if not cap.grab():
                raise ValueError("起始帧超出视频")
        for i in range(start, start + count):
            ok, frame = cap.read()
            if not ok:
                raise ValueError(f"视频不足，无法读取第 {i} 帧")
            if x + w > frame.shape[1] or y + h > frame.shape[0]:
                raise ValueError("检查区域超出画面")
            roi_gray=cv2.cvtColor(frame[y : y + h, x : x + w], cv2.COLOR_BGR2GRAY)
            # 对同一窗口并列记录梯度，避免把过度模糊当作稳定性改善。
            dx=cv2.Sobel(roi_gray,cv2.CV_32F,1,0)
            dy=cv2.Sobel(roi_gray,cv2.CV_32F,0,1)
            edges.append(float(cv2.magnitude(dx,dy).mean()))
            recent.append(roi_gray)
            if len(recent) < 3:
                continue
            changes = sample(*recent)
            recent.pop(0)
            if not changes:
                continue
            usable += 1
            hist += np.bincount(changes, minlength=256)
            outliers = sum(v >= 20 for v in changes)
            if peak is None or outliers > peak["points"]:
                peak = dict(frame=i - 1, points=outliers, tracked=len(changes))
    finally:
        cap.release()
    n = int(hist.sum())
    if n < 100 or usable < (count - 2) / 2:
        raise ValueError("有效跟踪点不足，请扩大纹理区域或缩短遮挡片段")

    def value(index):
        return int(np.searchsorted(hist.cumsum(), index + 1))

    q = 0.95 * (n - 1)
    a = int(q)
    return dict(
        start=start,
        frames=count,
        fps=fps,
        roi=roi,
        tracked_frames=usable,
        edge=round(float(np.mean(edges)),3),
        samples=n,
        mean=round(float(hist @ np.arange(256)) / n, 3),
        p95=round(value(a) + (q - a) * (value(a + 1) - value(a)), 3),
        over20_pct=round(100 * int(hist[20:].sum()) / n, 3),
        peak=peak if peak["points"] else None,
    )


REGIONS = (
    ("glass", 180, 200, 1480, 680),
    ("rail", 590, 100, 850, 860),
    ("books", 650, 360, 590, 450),
    ("shelf", 860, 245, 740, 635),
)


def approach(path):
    """在约定的四段近景中分别评估移动和停止后的亮度反转。"""
    cv2.setNumThreads(2)
    return {
        key: {
            phase: scan(path, roi, 150 * i + offset, count)
            for phase, offset, count in (("moving", 7, 129), ("still", 136, 14))
        }
        for i, (key, *roi) in enumerate(REGIONS)
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("video", type=Path)
    p.add_argument("--roi", nargs=4, type=int, required=True, metavar=("X", "Y", "W", "H"))
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--frames", type=int, default=150)
    args = p.parse_args()
    cv2.setNumThreads(2)
    try:
        print(json.dumps(scan(args.video, args.roi, args.start, args.frames), ensure_ascii=False, indent=2))
    except ValueError as exc:
        p.error(str(exc))
