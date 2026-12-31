import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.short_check import caption_faults  # noqa: E402

SRT = """1
00:00:01,000 --> 00:00:03,000
in July and hacked into the AI platform Hugging

2
00:00:03,000 --> 00:00:03,800
Face

3
00:00:04,000 --> 00:00:05,000
Why?

4
00:00:05,000 --> 00:00:14,000
a caption that stays far too long
"""


def test_caption_faults():
    bad = caption_faults(SRT)
    assert any("alone" in b and "Face" in b for b in bad)
    assert not any("Why?" in b for b in bad)
    assert any("held 9.0 s" in b for b in bad)


# ── The file itself (2026-12-31: five broken files all got "Automatic check passed") ──
import shutil  # noqa: E402
import subprocess  # noqa: E402

import pytest  # noqa: E402

from scripts.breaking_auto import PASSED  # noqa: E402
from scripts.short_check import check, freezes, report  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs ffmpeg")
MOVING, STILL, BLACK = "testsrc2=s={s}:r=10", "color=c=orange:s={s}:r=10", "color=c=black:s={s}:r=10"


def made(tmp_path, picture=MOVING, size="270x480", seconds=20, sound=True, end_card=0):
    f = tmp_path / "short_01.mp4"
    vf = f"tpad=stop_mode=clone:stop_duration={end_card}" if end_card else "null"
    args = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-t", str(seconds), "-i", picture.format(s=size)]
    if sound:
        args += ["-f", "lavfi", "-t", str(seconds + end_card), "-i", "sine=f=300:r=48000", "-af", "loudnorm=I=-14:TP=-2:LRA=7", "-ar", "48000"]
    subprocess.run([*args, "-vf", vf, "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", str(f)], check=True)
    return f


@needs_ffmpeg
def test_a_good_short_passes_with_its_still_end_card(tmp_path):
    f = made(tmp_path, end_card=5)
    assert check(f)[0] == []
    assert report(f).startswith(PASSED)


@needs_ffmpeg
@pytest.mark.parametrize("what, said", [
    ({"picture": STILL, "seconds": 30}, "picture frozen"),
    ({"picture": STILL, "seconds": 16}, "picture frozen"),
    ({"picture": BLACK}, "black picture"),
    ({"sound": False}, "no sound track"),
    ({"size": "480x270"}, "not upright"),
    ({"seconds": 6}, "cut short"),
    ({"end_card": 20}, "picture frozen"),
])
def test_a_broken_short_is_held(tmp_path, what, said):
    f = made(tmp_path, **what)
    assert any(said in x for x in check(f)[0]), check(f)
    assert not report(f).startswith(PASSED)


@needs_ffmpeg
def test_a_file_that_is_not_a_video_or_is_missing_is_held(tmp_path):
    f = tmp_path / "short_01.mp4"
    assert "cannot be read" in report(f)
    f.write_bytes(bytes(range(256)) * 4)
    assert "cannot be read" in report(f)


def test_a_freeze_that_lasts_to_the_end_is_counted():
    log = "lavfi.freezedetect.freeze_start: 2\nlavfi.freezedetect.freeze_duration: 12\nlavfi.freezedetect.freeze_end: 14\nlavfi.freezedetect.freeze_start: 20\n"
    assert freezes(log, 45.0) == [(2.0, 12.0), (20.0, 25.0)]
