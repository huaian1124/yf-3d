"""核验实解视频时间戳，标记可能的停顿、突变和闪烁。"""

from fractions import Fraction
import json
from statistics import median
import subprocess


def analyze(frames, loop):
    repeats = []
    changes = []
    luminance = []
    previous = None

    def difference(a, b):
        return sum(abs(x - y) for x, y in zip(a, b)) / len(a)

    for index, frame in enumerate(frames):
        luminance.append(sum(frame) / len(frame))
        if previous is not None:
            changes.append(difference(previous, frame))
            if frame == previous:
                repeats.append(index)
        else:
            first = frame
        previous = frame
    # 亮度阶跃用于定位出入室内外时的曝光变化。与物体移动造成的像素差分开报告。
    steps = [abs(b - a) for a, b in zip(luminance, luminance[1:])]
    peak = max(steps)
    typical = median(changes)
    jumps = [i + 1 for i, d in enumerate(changes) if d > max(12, typical * 6)]
    flashes = [
        i
        for i in range(1, len(luminance) - 1)
        if min(abs(luminance[i] - luminance[i - 1]), abs(luminance[i] - luminance[i + 1])) > 12
        and abs(luminance[i - 1] - luminance[i + 1]) < 6
    ]
    seam = difference(previous, first) if loop else None
    return dict(
        decoded=len(luminance),
        max_luma_step=round(peak, 4),
        max_luma_frame=steps.index(peak) + 1,
        repeat_candidates=repeats,
        abrupt=jumps,
        flash=flashes,
        median_delta=round(typical, 4),
        seam_delta=None if seam is None else round(seam, 4),
        seam_warning=loop and seam > max(3, 4 * typical),
    )


def audit(target, ffmpeg, probe, count, fps, size, loop):
    result = subprocess.check_output(
        [
            probe,
            "-v",
            "error",
            "-show_frames",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,width,height,avg_frame_rate,time_base:frame=best_effort_timestamp",
            "-of",
            "json",
            target,
        ]
    )
    info = json.loads(result)
    stream = info["streams"][0]
    ticks = Fraction(stream["time_base"])
    times = [frame.get("best_effort_timestamp") for frame in info["frames"]]
    if (
        [stream["width"], stream["height"]] != list(size)
        or stream["codec_name"] != "h264"
        or len(times) != count
        or stream["avg_frame_rate"] != f"{fps}/1"
        or any(t is None or t * ticks != Fraction(i, fps) for i, t in enumerate(times))
    ):
        raise SystemExit("实解尺寸、编码、帧数、帧率或时间戳不符")
    data = subprocess.check_output(
        [
            ffmpeg,
            "-nostdin",
            "-v",
            "error",
            "-xerror",
            "-i",
            target,
            "-map",
            "0:v:0",
            "-vf",
            "scale=96:54,format=gray",
            "-fps_mode",
            "passthrough",
            "-f",
            "rawvideo",
            "-",
        ]
    )
    step = 96 * 54
    if len(data) != count * step:
        raise SystemExit("逐帧解码不完整")
    return analyze((data[i : i + step] for i in range(0, len(data), step)), loop)
