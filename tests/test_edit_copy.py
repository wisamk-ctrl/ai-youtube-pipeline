"""A finished clip goes into the cut as it is (2026-12-01). The edit decoded every visual clip and encoded it
again at the same size, rate and settings: 840 s of a 4K render on GitHub's machine (W48-en, 131 segments),
and a second generation of loss on every visual. A clip that already matches the cut is now cut to its frame
count by copy. That is exact only for a clip without B-frames, so the clips are made without them."""
import shutil
import subprocess
from pathlib import Path

import pytest

from pipeline.post import edit, visual_assets, visuals

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
CFG = {"visuals": {"width": 320, "height": 180, "fps": 25}}


def _run(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def _hashes(video: Path, first: int = 0, count: int | None = None) -> list[str]:
    """One hash per decoded frame, in the order they are shown."""
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:v:0", "-f", "framemd5", "-"],
                         capture_output=True, text=True, check=True).stdout
    rows = [line.rsplit(",", 1)[1].strip() for line in out.splitlines() if line and not line.startswith("#")]
    return rows[first:] if count is None else rows[first:first + count]


def _head(tmp_path: Path, seconds: int = 6) -> Path:
    th = tmp_path / "th.mp4"
    _run("-f", "lavfi", "-i", f"testsrc2=s=320x180:r=25:d={seconds}", "-f", "lavfi", "-i", f"sine=d={seconds}",
         "-shortest", "-pix_fmt", "yuv420p", str(th))
    return th


def _finished(tmp_path: Path, seconds: float = 2.6, name: str = "clip.mp4") -> Path:
    """A clip as the visuals stage makes one: the cut's size and rate, a little longer than its shot."""
    src = tmp_path / "src.mp4"
    _run("-f", "lavfi", "-i", "mandelbrot=s=640x360:r=25", "-t", "4", "-pix_fmt", "yuv420p", str(src))
    return visual_assets.stock_clip(src, seconds, tmp_path / name, 320, 180, 25)


def _three(tmp_path: Path) -> list:
    return [visuals.Shot("face", "", "", 0, 2), visuals.Shot("visual", "stock", "x", 2, 4), visuals.Shot("face", "", "", 4, 6)]


@needs_ffmpeg
def test_clips_are_made_without_b_frames(tmp_path):
    """With B-frames a clip cut by copy at a given frame count shows the wrong frames about half the time
    (measured 2026-12-01: 98, 101 and 103 frames wrong, 97, 99 and 102 right); without them, never."""
    assert edit.video_facts(_finished(tmp_path))["has_b_frames"] == 0


@needs_ffmpeg
@pytest.mark.parametrize("frames", [47, 48, 49, 50, 51])
def test_a_clip_cut_by_copy_shows_exactly_its_first_frames(tmp_path, frames):
    clip = _finished(tmp_path)
    shots = [visuals.Shot("face", "", "", 0, 2), visuals.Shot("visual", "stock", "x", 2, 2 + frames / 25),
             visuals.Shot("face", "", "", 2 + frames / 25, 6)]
    out = edit.compose(_head(tmp_path), shots, {1: clip}, CFG, tmp_path)
    assert _hashes(tmp_path / "segments" / "seg_001.mp4") == _hashes(clip, 0, frames)
    assert len(_hashes(out)) == 150


@needs_ffmpeg
def test_a_finished_clip_is_in_the_cut_frame_for_frame(tmp_path):
    """The picture under a visual shot is the clip's own picture, not a second encode of it, and the presenter's
    segments on either side are where they were."""
    clip = _finished(tmp_path)
    out = edit.compose(_head(tmp_path), _three(tmp_path), {1: clip}, CFG, tmp_path)
    cut = _hashes(out)
    assert len(cut) == 150
    assert cut[50:100] == _hashes(clip, 0, 50)
    assert cut[:50] == _hashes(tmp_path / "segments" / "seg_000.mp4")
    assert cut[100:] == _hashes(tmp_path / "segments" / "seg_002.mp4")
    assert abs(edit.duration(out) - 6.0) < 0.1


@needs_ffmpeg
def test_only_a_clip_that_matches_the_cut_is_copied(tmp_path):
    clip = _finished(tmp_path)
    assert edit.copyable(clip, 320, 180, 25, 50)
    assert not edit.copyable(clip, 320, 180, 25, 66)        # 65 frames: too short for the shot
    assert not edit.copyable(clip, 640, 360, 25, 50)        # another size
    assert not edit.copyable(clip, 320, 180, 30, 50)        # another rate
    old = tmp_path / "old.mp4"                              # a clip kept from before: made with B-frames
    _run("-i", str(clip), "-c:v", "libx264", "-bf", "3", "-pix_fmt", "yuv420p", str(old))
    assert not edit.copyable(old, 320, 180, 25, 50)
    assert not edit.copyable(tmp_path / "missing.mp4", 320, 180, 25, 50)


@needs_ffmpeg
def test_a_clip_that_does_not_match_is_encoded_as_before(tmp_path):
    blue = tmp_path / "blue.mp4"                            # twice the size, B-frames, and shorter than its shot
    _run("-f", "lavfi", "-i", "color=c=blue:s=640x360:r=25:d=1.5", "-pix_fmt", "yuv420p", str(blue))
    out = edit.compose(_head(tmp_path), _three(tmp_path), {1: blue}, CFG, tmp_path)
    assert len(_hashes(out)) == 150
    assert edit.video_facts(tmp_path / "segments" / "seg_001.mp4")["width"] == 320


@needs_ffmpeg
def test_a_copy_that_comes_out_short_is_encoded_instead(tmp_path, monkeypatch):
    """The copy is checked by its frame count; a short one would shorten the whole cut (W45)."""
    short = _finished(tmp_path, seconds=1.6)                # 40 frames for a 50-frame shot
    monkeypatch.setattr(edit, "copyable", lambda *a: True)
    out = edit.compose(_head(tmp_path), _three(tmp_path), {1: short}, CFG, tmp_path)
    assert len(_hashes(out)) == 150


@needs_ffmpeg
def test_a_copied_clip_still_dissolves_at_a_section(tmp_path):
    cfg = {"visuals": dict(CFG["visuals"], dissolve_frames=10)}
    clip = _finished(tmp_path)
    out = edit.compose(_head(tmp_path), _three(tmp_path), {1: clip}, cfg, tmp_path, sections=[4.0])
    assert len(_hashes(out)) == 150
    assert _hashes(tmp_path / "segments" / "seg_001.mp4") == _hashes(clip, 0, 60)   # runs on through the dissolve
