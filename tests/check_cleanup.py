"""隔离测试验收失败保护、链接、发布副本与两版轮换。"""

from pathlib import Path
import sys, tempfile, zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/yf-3d/scripts"))
from cleanup import clear_frames, release_copies, digest

with tempfile.TemporaryDirectory() as temp:
    base = Path(temp)
    frames = base / "Frames"
    frames.mkdir()
    img = frames / "lake_0000.png"
    img.write_bytes(b"png")
    extra = frames / "model.glb"
    extra.write_bytes(b"glb")
    video = base / "Lakeside.mp4"
    video.write_bytes(b"video")
    info = dict(decoded=1, distinct=1, repeat_candidates=[], abrupt=[], flash=[], seam_warning=False)
    for changes in [
        dict(decoded=2),
        dict(distinct=0),
        dict(flash=[0]),
        dict(abrupt=[1]),
        dict(seam_warning=True),
    ]:
        assert not clear_frames(frames, video, {**info, **changes}, 1) and img.exists()
    assert clear_frames(frames, video, info, 1) == 3 and not img.exists()
    assert extra.exists() and video.read_bytes() == b"video"
    cache = base / ("a" * 64)
    cache.mkdir()
    f = cache / "000000.jpg"
    f.write_bytes(b"test")
    stamp = f.with_suffix(".sha256")
    stamp.write_text("bad")
    video.touch()
    assert not clear_frames(cache, video, info, 1, "jpg") and f.exists()
    stamp.write_text(digest(f))
    video.touch()
    assert clear_frames(cache, video, info, 1, "jpg") == 68 and not cache.exists()
    ue = base / "unreal"
    ue.mkdir()
    for tag in ["v4.2.0", "v4.9.0", "v4.10.0"]:
        d = base / tag
        for k in ("release", "verified", "test", "unpacked/yf-3d"):
            (d / k).mkdir(parents=True)
        package = d / "release" / f"yf-3d-{tag}.zip"
        with zipfile.ZipFile(package, "w") as z:
            z.writestr("yf-3d/SKILL.md", b"test")
        (d / "verified" / package.name).write_bytes(package.read_bytes())
        (d / "release/movie.mp4").write_bytes(b"original")
        (d / "verified/movie.mp4").write_bytes(b"modified")
        (d / "unpacked/yf-3d/SKILL.md").write_bytes(b"test")
        (d / "unpacked/yf-3d/custom.py").write_bytes(b"keep")
        (d / "test/profile.csv").write_bytes(b"EVENTS," + b"Counter," * 1200 + b"RHI/DrawCalls")
        (d / "test/game.log").write_text("Log file open, test\nLogWindows: test", encoding="utf-8-sig")
        (d / "test/custom.csv").write_bytes(b"notes\nEVENTS,RHI/DrawCalls")
        project = ue / tag
        (project / "Intermediate").mkdir(parents=True)
        (project / ".yf-test-version").write_text(tag)
        (project / "YFShore.uproject").touch()
        (project / "Intermediate/CachedAssetRegistryDiscovery.bin").write_bytes(b"cache")
    outside = base / "outside"
    outside.mkdir()
    (outside / "movie.mp4").write_bytes(b"original")
    try:
        (base / "v4.2.0/verified/external").symlink_to(outside, target_is_directory=True)
        (base / "v4.2.0/verified/link").symlink_to(outside / "movie.mp4")
        (base / "v4.2.0/release/link").write_bytes(b"original")
    except OSError:
        pass
    preview = release_copies(base, False, ue)
    assert (base / "v4.2.0/test/profile.csv").exists()
    result = release_copies(base, True, ue)
    assert result["kept"] == ["v4.10.0", "v4.9.0"] and result["bytes"] == preview["bytes"] > 0
    for d in base.glob("v*.*.*"):
        keep = d.name in result["kept"]
        assert (d / "unpacked/yf-3d/SKILL.md").exists() == keep
        assert (d / "test/profile.csv").exists() == keep
        assert (d / "test/game.log").exists() == keep
        assert (d / "test/custom.csv").exists()
        assert (ue / d.name / "Intermediate/CachedAssetRegistryDiscovery.bin").exists() == keep
        assert (d / "unpacked/yf-3d/custom.py").exists() and (d / "verified/movie.mp4").exists()
        assert not list((d / "verified").glob("*.zip"))
        assert (d / "release/movie.mp4").read_bytes() == b"original"
    assert (outside / "movie.mp4").exists()
    assert release_copies(base, True, ue)["bytes"] == 0
print("验收保护、保留两版、重复运行和副本比对通过")
