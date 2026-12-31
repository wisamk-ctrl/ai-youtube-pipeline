"""HeyGen's lips run a frame or two ahead of the voice (measured 2026-12-31; the founder chose the corrected side of a
side-by-side). Assembly holds a face clip's first frame that long: the picture comes later, the sound stays put."""
import copy
import shutil
import subprocess

import pytest

from pipeline.config import load_settings
from pipeline.video import voicefirst

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
FACE = {"id": "01-face", "role": "face", "audio": "https://r/a", "video": "https://f/a", "duration": None}


def _cfg(lang="en", **vf):
    cfg = copy.deepcopy(load_settings())
    cfg["language"] = lang
    cfg["visuals"].update(width=320, height=180, fps=30)
    cfg["video"]["voicefirst"].update({"lead_in": 0, "lead_out": 0, "tempo": 1.0, "tempo_en": 1.0, "open_clip": "", **vf})
    return cfg


def test_the_settings_correct_both_editions():
    for lang in ("ar", "en"):
        assert voicefirst.lips_later(FACE, _cfg(lang)).startswith("tpad=start_mode=clone:start_duration=0.0")


def test_each_edition_has_its_own_hold_and_zero_turns_it_off():
    assert "start_duration=0.080," in voicefirst.lips_later(FACE, _cfg("ar", lips_later_ar=0.08, lips_later_en=0.04))
    assert "start_duration=0.040," in voicefirst.lips_later(FACE, _cfg("en", lips_later_ar=0.08, lips_later_en=0.04))
    assert voicefirst.lips_later(FACE, _cfg("en", lips_later_en=0)) == ""
    assert "start_duration=0.200," in voicefirst.lips_later(FACE, _cfg("en", lips_later_en=3))      # a slip of the pen


def test_the_founders_own_footage_is_left_alone():
    own = dict(FACE, audio="https://x/bye.mp4", video="https://x/bye.mp4")      # own_voice open / close
    assert voicefirst.lips_later(own, _cfg("en", lips_later_en=0.08)) == ""


@needs_ffmpeg
@pytest.mark.parametrize("size", ["640x360", "360x640"])            # a wide clip, and an upright one beside its backdrop
@pytest.mark.parametrize("single", [False, True])                   # from parts, and the single encode it falls back to
def test_the_picture_comes_later_and_the_sound_does_not_move(tmp_path, monkeypatch, size, single):
    """The clip turns from black to white at 1.0 s; where that shows in the talking head is where the lips are."""
    clip, wav = tmp_path / "fa.mp4", tmp_path / "a.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=black:s={size}:r=25:d=1", "-f", "lavfi", "-i",
                    f"color=white:s={size}:r=25:d=1", "-f", "lavfi", "-i", "sine=frequency=300:duration=2", "-filter_complex",
                    "[0:v][1:v]concat=n=2[v]", "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-c:a", "aac", str(clip)],
                   check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-vn", str(wav)], check=True)
    monkeypatch.setattr(voicefirst, "download",
                        lambda url, dest: (shutil.copy(clip if url == FACE["video"] else wav, dest), dest)[1])
    if single:
        def broken(*a, **k):
            raise RuntimeError("no parts today")
        monkeypatch.setattr(voicefirst, "_picture_from_parts", broken)

    def turn(name, **vf):
        out = tmp_path / name
        out.mkdir()
        dest = voicefirst.assemble([dict(FACE)], _cfg("en", **vf), out)
        # the presenter's side of the frame: the middle of a wide clip, the right of an upright one (English)
        x = 160 if size == "640x360" else 270
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(dest), "-vf", f"crop=8:8:{x}:86,scale=1:1", "-f", "rawvideo",
                              "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
        sound = (out / "narration.wav").read_bytes()
        return next(i for i, y in enumerate(raw) if y > 128) / 30, len(raw), sound

    before, frames, sound = turn("off", lips_later_en=0)
    after, frames_after, sound_after = turn("on", lips_later_en=0.08)
    assert abs((after - before) - 0.08) <= 1 / 30 + 0.001 and after > before
    assert frames_after == frames and sound_after == sound
    fast_before, _, _ = turn("fast_off", lips_later_en=0, tempo_en=1.25)
    fast, _, _ = turn("fast", lips_later_en=0.16, tempo_en=1.25)          # 0.16 s of the clip is 0.128 s at this pace
    assert abs((fast - fast_before) - 0.128) <= 1 / 30 + 0.001
