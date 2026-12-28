"""比较同机位导览片段的局部闪动。只读两段未裁剪的 1080p120 近景测试视频。"""

import argparse
import sys
import json
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/yf-3d/scripts"))
from flicker import sample, REGIONS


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
    records = path.parent / "regions.json"
    if records.exists():
        saved = json.loads(records.read_bytes())
        assert set(saved) == set(result)
        for index, (name, metrics) in enumerate(result.items()):
            moving = saved[name]["moving"]
            assert all(np.isclose(moving[key], val, atol=0.001) for key, val in metrics.items())
            still = saved[name]["still"]
            assert still["start"] == index * 150 + 136 and still["frames"] == 14
            assert 6 <= still["tracked_frames"] <= 12 and still["samples"] >= 100
        audit = json.loads((path.parent / "audit.json").read_bytes())
        assert audit["decoded"] == audit["distinct"] == 600 and audit["cuts"] == [150, 300, 450]
        assert all(mark not in audit["abrupt"] for mark in audit["cuts"])
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clips", nargs="+", type=Path)
    cv2.setNumThreads(2)
    print(json.dumps([measure(path) for path in parser.parse_args().clips], indent=2))
