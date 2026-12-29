"""A line whose HeyGen link has died is cut from the last render's narration, the last line of the episode too
(2026-12-29: S2 ep 3's draft stopped on its sign-off)."""
import json
import shutil
import subprocess

import pytest

from pipeline.video import voicefirst as vf

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
LEAD, GAP, OUT = 0.5, 0.25, 1.5
IDS = [("01-face", 2.0), ("02-voice", 3.0), ("03-face", 1.0)]


@pytest.fixture
def last(tmp_path):
    total = LEAD + sum(d for _, d in IDS) + 2 * GAP + OUT
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine=duration={total}", str(tmp_path / "narration.wav")], check=True)
    joins, t = [], LEAD
    for i, d in IDS[:-1]:
        joins.append({"after": i, "at": t + d, "gap": GAP})
        t += d + GAP
    (tmp_path / "voice_joins.json").write_text(json.dumps(joins))
    (tmp_path / "talking_head.source.txt").write_text("".join(f"{i}: https://h/{i}.wav\n" for i, _ in IDS))
    return tmp_path, [{"id": i, "audio": f"https://h/{i}.wav", "duration": d} for i, d in IDS]


def test_every_line_is_found_the_last_one_without_the_closing_silence(last):
    d, entries = last
    takes = vf._last_takes(entries, d, LEAD, OUT)
    assert takes["01-face"] == pytest.approx((0.5, 2.5)) and takes["02-voice"] == pytest.approx((2.75, 5.75))
    assert takes["03-face"] == pytest.approx((6.0, 7.0), abs=0.02)
    assert vf._retake(entries[2], takes, d, d / "x.wav", 1.0)
    assert vf._duration(d / "x.wav") == pytest.approx(1.0, abs=0.02)


def test_another_lead_out_or_another_take_is_refused(last):
    d, entries = last
    assert not vf._retake(entries[2], vf._last_takes(entries, d, LEAD, 0.5), d, d / "x.wav", 1.0)
    entries[2]["audio"] = "https://h/new.wav"
    assert "03-face" not in vf._last_takes(entries, d, LEAD, OUT)
