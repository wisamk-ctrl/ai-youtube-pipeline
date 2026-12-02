"""A fast stock source is brought down to the episode's frame rate before it is scaled (2026-12-02). The frames
were dropped after the scale, so a 60-a-second source had every frame scaled to the picture's size and half of
them thrown away. Which frames are kept does not depend on where they are dropped: the clip is the same clip."""
import shutil
import subprocess
from pathlib import Path

import pytest

from pipeline.post import visual_assets

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")


def _src(path: Path, rate: str) -> Path:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=640x360:r={rate}:d=3",
                    "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


def _hashes(video: Path) -> list[str]:
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-f", "framemd5", "-"],
                         capture_output=True, text=True, check=True).stdout
    return [line.rsplit(",", 1)[1].strip() for line in out.splitlines() if line and not line.startswith("#")]


def _as_before(src: Path, seconds: float, dest: Path, w: int, h: int, fps: int) -> Path:
    """The clip as it was made until 2026-12-02: frames dropped after the scale."""
    n = max(1, round(seconds * fps))
    visual_assets._ff("-stream_loop", "-1", "-i", str(src), "-vf",
                      f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},"
                      "eq=brightness=-0.03:saturation=0.95,scale=out_range=tv,setsar=1",
                      "-frames:v", str(n), *visual_assets._enc(fps), str(dest))
    return dest


@needs_ffmpeg
@pytest.mark.parametrize("rate", ["60", "50", "60000/1001", "30", "25", "24"])
def test_the_clip_is_frame_for_frame_the_clip_made_before(tmp_path, rate):
    src = _src(tmp_path / "src.mp4", rate)
    new = visual_assets.stock_clip(src, 4.5, tmp_path / "new.mp4", 320, 180, 30)      # longer than the source: it loops
    old = _as_before(src, 4.5, tmp_path / "old.mp4", 320, 180, 30)
    assert len(_hashes(new)) == 135 and _hashes(new) == _hashes(old)


@needs_ffmpeg
def test_only_a_faster_source_has_its_frames_dropped_first(tmp_path, monkeypatch):
    seen = []
    real = visual_assets._ff
    monkeypatch.setattr(visual_assets, "_ff", lambda *a: (seen.append(a[a.index("-vf") + 1]), real(*a))[1])
    visual_assets.stock_clip(_src(tmp_path / "fast.mp4", "60"), 1.0, tmp_path / "a.mp4", 320, 180, 30)
    visual_assets.stock_clip(_src(tmp_path / "slow.mp4", "25"), 1.0, tmp_path / "b.mp4", 320, 180, 30)
    assert seen[0].startswith("fps=30,scale=") and seen[0].count("fps=") == 1
    assert seen[1].startswith("scale=") and seen[1].count("fps=") == 1     # a slower one is scaled first: fewer frames


def test_a_source_whose_rate_cannot_be_read_is_made_as_before(tmp_path):
    assert visual_assets.source_rate(tmp_path / "missing.mp4") == 0.0
