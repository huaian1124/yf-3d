"""只清理由本次编码确认的帧和校验一致的发布副本。"""

import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import zipfile


def plain(path):
    # 不穿越符号链接、Windows 目录联接或其他重解析点。
    for p in (path, *path.parents):
        s = p.lstat()
        if (
            stat.S_ISLNK(s.st_mode)
            or getattr(s, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            return False
    return True


def digest(path):
    with path.open("rb") as src:
        h = hashlib.sha256()
        for chunk in iter(lambda: src.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def accepted(info, count):
    return (
        count > 0
        and info.get("decoded") == count
        and info.get("distinct", count) == count
        and all(info.get(k) == [] for k in ("repeat_candidates", "abrupt", "flash"))
        and info.get("seam_warning") is False
    )


def discard(paths, apply):
    total = 0
    for p in paths:
        if not p.is_file() or not plain(p):
            continue
        total += p.stat().st_size
        if apply:
            p.unlink()
    return total


def empty(folder):
    if folder.is_dir() and plain(folder) and not any(folder.iterdir()):
        folder.rmdir()


def clear_frames(folder, video, info, count, suffix=None):
    """只由刚完成验收的编码流程调用。未知文件及其他镜头的缓存不动。"""
    if not accepted(info, count) or not video.is_file() or not plain(video) or not video.stat().st_size:
        return 0
    if not folder.is_dir() or not plain(folder):
        return 0
    if suffix is None:
        if folder != video.parent / "Frames" or video.name != "Lakeside.mp4":
            return 0
        paths = [folder / f"lake_{i:04}.png" for i in range(count)]
    else:
        if suffix not in ("jpg", "png") or not re.fullmatch("[a-f0-9]{64}", folder.name):
            return 0
        paths = []
        for i in range(count):
            p = folder / f"{i:06}.{suffix}"
            stamp = p.with_suffix(".sha256")
            if (
                not all(x.is_file() and plain(x) for x in (p, stamp))
                or digest(p).encode() != stamp.read_bytes()
            ):
                return 0
            paths.extend((p, stamp))
    cutoff = video.stat().st_mtime_ns
    if any(not p.is_file() or not plain(p) or p.stat().st_mtime_ns > cutoff for p in paths):
        return 0
    size = discard(paths, True)
    empty(folder)
    return size


def ue_cache(root, expired, apply):
    """只触碰带版本标记的测试工程中可重建的本地缓存。"""
    if not plain(root) or root == root.parent:
        raise ValueError("无效的 UE 测试目录")
    total = 0
    for project in root.iterdir():
        marker = project / ".yf-test-version"
        if not project.is_dir() or not plain(project) or not marker.is_file() or not plain(marker):
            continue
        if marker.read_text("ascii").strip() not in expired or not (project / "YFShore.uproject").is_file():
            continue
        for folder, pattern in (
            ("Intermediate", "CachedAssetRegistryDiscovery.bin"),
            ("Intermediate/CachedAssetRegistry", "CachedAssetRegistry_*.bin"),
            ("Intermediate/CachedAssetRegistry", "CachedAssetRegistry_*.ref"),
            ("DerivedDataCache/VT", "TEXTURE_*_VTCHUNK*"),
            ("Saved/Profiling/CSV", "Profile(*).csv"),
            ("Saved/Logs", "YFShore*.log"),
        ):
            d = project / folder
            if d.is_dir() and plain(d):
                total += discard(list(d.glob(pattern)), apply)
                if apply:
                    empty(d)
    return total


def release_copies(base, apply=False, unreal=None):
    """按正式包版本排序。保留最近两版的展开环境和测试数据。"""
    base = base.absolute()
    if not plain(base) or base == base.parent:
        raise ValueError("无效的发布工作区")
    versions = []
    for d in base.iterdir():
        m = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", d.name)
        if m and d.is_dir() and plain(d):
            package = d / "release" / f"yf-3d-{d.name}.zip"
            if package.is_file() and plain(package) and zipfile.is_zipfile(package):
                with zipfile.ZipFile(package) as z:
                    if "yf-3d/SKILL.md" in z.namelist() and z.testzip() is None:
                        versions.append((tuple(map(int, m.groups())), d))
    ordered = [d for _, d in sorted(versions, reverse=True)]
    total = 0
    for d in [base, *ordered] if (base / "release" / "yf-3d-v1.0.0.zip").is_file() else ordered:
        release = d / "release"
        verified = d / "verified"
        if verified.is_dir() and plain(verified):
            for f in verified.iterdir():
                original = release / f.name
                if (
                    f.is_file()
                    and plain(f)
                    and original.is_file()
                    and plain(original)
                    and digest(f) == digest(original)
                ):
                    total += discard([f], apply)
            if apply:
                empty(verified)
    for d in ordered[2:]:
        # 仅去除能从本版正式包逐字节还原的展开副本。
        unpack = d / "unpacked"
        if unpack.is_dir() and plain(unpack):
            for package in (d / "release").glob("yf-3d*.zip"):
                if not plain(package):
                    continue
                with zipfile.ZipFile(package) as z:
                    if z.testzip() is not None:
                        continue
                    for entry in z.infolist():
                        name = Path(entry.filename)
                        if name.anchor or ".." in name.parts or ":" in entry.filename or entry.is_dir():
                            continue
                        f = unpack / name
                        if (
                            f.is_file()
                            and plain(f)
                            and f.stat().st_size == entry.file_size
                            and digest(f) == hashlib.sha256(z.read(entry)).hexdigest()
                        ):
                            total += discard([f], apply)
            if apply:
                for p in sorted(unpack.rglob("*"), key=lambda p: len(p.parts), reverse=True):
                    if p.is_dir():
                        empty(p)
                empty(unpack)
        test = d / "test"
        if test.is_dir() and plain(test):
            for p in test.iterdir():
                if p.suffix not in (".csv", ".log") or not p.is_file() or not plain(p):
                    continue
                with p.open("rb") as src:
                    # 不同引擎版本会带 BOM，性能计数器也可能排到数千列之后。
                    header = (
                        src.readline(1024 * 1024) if p.suffix == ".csv" else src.read(4096)
                    ).removeprefix(b"\xef\xbb\xbf")
                if (
                    p.suffix == ".log" and header.startswith(b"Log file open,") and b"LogWindows:" in header
                ) or (
                    p.suffix == ".csv"
                    and header.startswith(b"EVENTS,")
                    and b"RHI/DrawCalls" in header.rstrip().split(b",")
                ):
                    total += discard([p], apply)
            if apply:
                empty(test)
    if unreal is not None:
        total += ue_cache(unreal, {d.name for d in ordered[2:]}, apply)
    return {"kept": [v.name for v in ordered[:2]], "bytes": total, "applied": apply}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--unreal", type=Path, help="包含已标记测试工程的目录")
    args = parser.parse_args()
    print(
        json.dumps(
            release_copies(
                args.workspace.absolute(), args.apply, args.unreal.absolute() if args.unreal else None
            )
        )
    )
