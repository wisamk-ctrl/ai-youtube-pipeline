"""Segment render (founder 2026-11-22: change a segment, never the whole video). The final pass is cut into
pieces at the section boundaries; a re-render takes every piece whose inputs are unchanged from the last
final by copy, and encodes only the pieces a review change touched."""
import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

from pipeline.post import pieces
from tests.test_render_speed import captions_or_null  # noqa: F401 — the fixture

ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


# ── pure parts ───────────────────────────────────────────────────────────────────────────────────────

def test_spans_cut_at_frames_and_skip_cuts_too_close_together():
    # 10 s at 30 fps; a cut at 0.2 s (too near the start), 4.01 s, 4.5 s (too near the last) and 9.9 s (near the end)
    assert pieces.spans([0.2, 4.01, 4.5, 9.9, 6.0], frames=300, fps=30.0) == [(0, 120), (120, 180), (180, 300)]


def test_spans_without_cuts_is_one_piece():
    assert pieces.spans([], frames=90, fps=30.0) == [(0, 90)]


SRT = """1
00:00:01,000 --> 00:00:02,000
one

2
00:00:03,500 --> 00:00:04,500
two crosses

3
00:00:06,000 --> 00:00:07,000
three
"""


def test_srt_window_keeps_the_captions_in_the_span_on_its_own_clock():
    win = pieces.srt_window(SRT, 4.0, 8.0)
    assert win == ("1\n00:00:00,000 --> 00:00:00,500\ntwo crosses\n\n"
                   "2\n00:00:02,000 --> 00:00:03,000\nthree\n")
    assert pieces.srt_window(SRT, 8.0, 9.0) == ""


@dataclass
class _Card:
    at: float
    seconds: float
    png: Path


def test_cards_window_clips_each_card_to_the_span(tmp_path):
    cards = [_Card(1.0, 2.0, tmp_path / "a.png"), _Card(3.5, 2.0, tmp_path / "b.png"), _Card(9.0, 1.0, tmp_path / "c.png")]
    win = pieces.cards_window(cards, 4.0, 8.0)
    assert [(round(c.at, 3), round(c.seconds, 3), c.png.name) for c in win] == [(0.0, 1.5, "b.png")]


def test_key_changes_with_any_input_and_only_then(tmp_path):
    png = tmp_path / "a.png"
    png.write_bytes(b"one")
    base = dict(packets="p", srt="s", cards=[_Card(0.0, 1.0, png)], settings={"crf": 16})
    k = pieces.piece_key(**base)
    assert k == pieces.piece_key(**base)
    assert k != pieces.piece_key(**{**base, "packets": "q"})
    assert k != pieces.piece_key(**{**base, "srt": "t"})
    assert k != pieces.piece_key(**{**base, "settings": {"crf": 18}})
    png.write_bytes(b"two")                       # the same card file, new picture
    assert k != pieces.piece_key(**base)


# ── on real video ────────────────────────────────────────────────────────────────────────────────────

def _segment(dest: Path, seconds: float, pattern: str, size="320x180") -> Path:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"{pattern}=size={size}:rate=30",
                    "-t", f"{seconds}", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(dest)], check=True)
    return dest


def _cut(tmp: Path, name: str, parts: list[Path]) -> Path:
    """An edited cut as edit.compose makes one: separately encoded segments joined by copy."""
    lst = tmp / f"{name}.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in parts), encoding="utf-8")
    dest = tmp / f"{name}.mp4"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-c", "copy", str(dest)], check=True)
    return dest


def _tone(dest: Path, seconds: float) -> Path:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
                    "-t", f"{seconds}", str(dest)], check=True)
    return dest


def _frames(path: Path) -> list[str]:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path), "-map", "0:v", "-f", "framemd5", "-"],
                       capture_output=True, text=True, check=True)
    return [ln.rsplit(",", 1)[1].strip() for ln in r.stdout.splitlines() if ln and not ln.startswith("#")]


def _duration(path: Path, stream: str) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", stream, "-show_entries", "stream=duration", "-of", "csv=p=0",
                        str(path)], capture_output=True, text=True, check=True)
    return float(r.stdout.split()[0])


@pytest.fixture
def week(tmp_path, captions_or_null):
    a = _segment(tmp_path / "a.mp4", 2.0, "testsrc")
    b = _segment(tmp_path / "b.mp4", 2.0, "smptebars")
    c = _segment(tmp_path / "c.mp4", 2.0, "rgbtestsrc")
    srt = tmp_path / "s.srt"
    srt.write_text("1\n00:00:00,500 --> 00:00:01,500\nfirst\n\n2\n00:00:04,500 --> 00:00:05,500\nlast\n", encoding="utf-8")
    out = tmp_path / "out"
    out.mkdir()
    return tmp_path, (a, b, c), srt, out


def _render(tmp, cut, srt, out, cuts, **kw):
    return pieces.render(cut, srt, out / "final_subtitled.mp4", cuts=cuts, audio=_tone(tmp / "mix.wav", _duration(cut, "v:0")),
                         preset="ultrafast", crf=23, **kw)


@ffmpeg
def test_a_rerender_encodes_only_the_changed_section(week):
    tmp, (a, b, c), srt, out = week
    first = _render(tmp, _cut(tmp, "cut1", [a, b, c]), srt, out, cuts=[2.0, 4.0])
    assert (first["encoded"], first["reused"]) == (3, 0)
    before = _frames(out / "final_subtitled.mp4")
    assert len(before) == 180
    manifest = json.loads((out / "final_pieces.json").read_text())
    assert [p["frames"] for p in manifest["pieces"]] == [60, 60, 60]

    # a review re-voices the middle section: new picture, a second longer
    b2 = _segment(tmp / "b2.mp4", 3.0, "mandelbrot")
    srt.write_text("1\n00:00:00,500 --> 00:00:01,500\nfirst\n\n2\n00:00:05,500 --> 00:00:06,500\nlast\n", encoding="utf-8")
    second = _render(tmp, _cut(tmp, "cut2", [a, b2, c]), srt, out, cuts=[2.0, 5.0])
    assert (second["encoded"], second["reused"]) == (1, 2)
    after = _frames(out / "final_subtitled.mp4")
    assert len(after) == 210
    assert after[:60] == before[:60]                 # the opening, untouched
    assert after[150:] == before[120:]               # the last section, moved a second later, the same picture
    assert after[60:150] != before[60:120] + before[60:90]
    assert abs(_duration(out / "final_subtitled.mp4", "a:0") - 7.0) < 0.1
    assert not list(out.glob("*.prev.mp4")) and not (out / "pieces").exists()


@ffmpeg
def test_a_changed_caption_re_encodes_only_its_section(week):
    tmp, (a, b, c), srt, out = week
    cut = _cut(tmp, "cut", [a, b, c])
    _render(tmp, cut, srt, out, cuts=[2.0, 4.0])
    srt.write_text("1\n00:00:00,500 --> 00:00:01,500\nfirst\n\n2\n00:00:04,500 --> 00:00:05,500\nlast, fixed\n", encoding="utf-8")
    again = _render(tmp, cut, srt, out, cuts=[2.0, 4.0])
    assert (again["encoded"], again["reused"]) == (1, 2)


@ffmpeg
def test_sting_tail_and_upload_master_are_pieces_too(week):
    tmp, (a, b, c), srt, out = week
    cut = _cut(tmp, "cut", [a, b, c])
    sting = _segment(tmp / "sting.mp4", 1.0, "testsrc2")
    tail = _segment(tmp / "tail.mp4", 1.0, "testsrc2", size="640x360")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(tail), "-f", "lavfi", "-i",
                    "sine=frequency=660:sample_rate=48000", "-t", "1", "-c:v", "copy", "-c:a", "aac", str(tmp / "tail_a.mp4")], check=True)
    mix = _tone(tmp / "mix.wav", 7.0)                # the programme's sound with the sting's second in it
    kw = dict(cuts=[4.0], audio=mix, insert=(2.0, sting), tail=tmp / "tail_a.mp4",
              master=(out / "final_360p.mp4", 360, "ultrafast"), preset="ultrafast", crf=23)
    first = pieces.render(cut, srt, out / "final_subtitled.mp4", **kw)
    # programme 0–2, sting, programme 2–4, programme 4–6, end card
    assert (first["encoded"], first["reused"]) == (5, 0)
    assert len(_frames(out / "final_subtitled.mp4")) == 240
    assert len(_frames(out / "final_360p.mp4")) == 240
    assert abs(_duration(out / "final_subtitled.mp4", "a:0") - 8.0) < 0.1
    again = pieces.render(cut, srt, out / "final_subtitled.mp4", **kw)
    assert (again["encoded"], again["reused"]) == (0, 5)
    assert len(_frames(out / "final_360p.mp4")) == 240


@ffmpeg
def test_no_reuse_from_a_final_made_at_other_settings(week):
    tmp, (a, b, c), srt, out = week
    cut = _cut(tmp, "cut", [a, b, c])
    _render(tmp, cut, srt, out, cuts=[2.0, 4.0])
    other = pieces.render(cut, srt, out / "final_subtitled.mp4", cuts=[2.0, 4.0], audio=_tone(tmp / "m.wav", 6.0),
                          preset="ultrafast", crf=30)
    assert (other["encoded"], other["reused"]) == (3, 0)


@ffmpeg
def test_an_end_card_made_again_from_the_same_recipe_is_kept(week):
    """2026-12-08: the end card is drawn and encoded afresh on every run, so its bytes differ although nothing on it
    changed, and the segment render re-encoded it each time. A clip with a `.recipe` beside it is keyed on that recipe."""
    tmp, (a, b, c), srt, out = week
    cut = _cut(tmp, "cut", [a, b, c])
    tail = tmp / "tail.mp4"

    def card(pattern):                                          # an end card always has its own sound
        _segment(tmp / "pic.mp4", 1.0, pattern)
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(tmp / "pic.mp4"), "-f", "lavfi",
                        "-i", "sine=frequency=660:sample_rate=48000", "-t", "1", "-c:v", "copy", "-c:a", "aac", str(tail)],
                       check=True)
    card("testsrc2")
    tail.with_suffix(".recipe").write_text("recipe-1")
    kw = dict(cuts=[2.0, 4.0], tail=tail)
    _render(tmp, cut, srt, out, **kw)
    card("rgbtestsrc")                                         # made again: other bytes, same recipe
    again = _render(tmp, cut, srt, out, **kw)
    assert (again["encoded"], again["reused"]) == (0, 4)
    tail.with_suffix(".recipe").write_text("recipe-2")            # the card itself changed
    changed = _render(tmp, cut, srt, out, **kw)
    assert (changed["encoded"], changed["reused"]) == (1, 3)
