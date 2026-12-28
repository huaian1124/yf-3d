"""在固定的移门横穿机位复核门缝亮带与查询延迟，不适用于其他机位。"""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

ROI = (810, 88, 162, 320)


def window(path):
    video = cv2.VideoCapture(str(path))
    try:
        if (
            not video.isOpened()
            or abs(video.get(cv2.CAP_PROP_FPS) - 120) > 0.001
            or video.get(cv2.CAP_PROP_FRAME_COUNT) != 600
        ):
            raise ValueError("需要 600 帧 120 FPS 近景原片")
        x, y, w, h = ROI
        result = []
        for i in range(259):
            if not video.grab():
                raise ValueError("近景片段不完整")
            if i >= 245:
                ok, frame = video.retrieve()
                if not ok or frame.shape[:2] != (1080, 1920):
                    raise ValueError("需要 1080p 近景原片")
                result.append(cv2.cvtColor(frame[y : y + h, x : x + w], cv2.COLOR_BGR2GRAY))
        return np.asarray(result, dtype=np.int16)
    finally:
        video.release()


def measure(a, b):
    result = {}
    for name, clip in (("standard", a), ("buffered", b)):
        result[name] = dict(
            mean=clip.mean(axis=(1, 2)).round(3).tolist(),
            bright_pct=((clip > 120).mean(axis=(1, 2)) * 100).round(4).tolist(),
        )
    result["different_pct"] = ((abs(a - b) > 32).mean(axis=(1, 2)) * 100).round(4).tolist()
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("original", "buffered", "updated", "updated_buffered"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    cv2.setNumThreads(2)
    old = measure(window(args.original), window(args.buffered))
    new = measure(window(args.updated), window(args.updated_buffered))
    print(json.dumps(dict(roi=ROI, frames=[245, 258], before=old, after=new), indent=2))
    for mode in ("standard", "buffered"):
        assert max(new[mode]["bright_pct"][3:9]) < 1 < max(old[mode]["bright_pct"][3:9])
    assert max(new["different_pct"]) < max(old["different_pct"])
