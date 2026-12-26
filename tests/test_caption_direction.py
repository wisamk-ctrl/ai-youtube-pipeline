"""W51 draft (founder 2026-12-16): a caption ending in a bracket or a closing quote showed it at the front of the line,
24 of 258 captions, because libass lays a line out left to right unless the style says otherwise."""
import shutil
import subprocess

import pytest

from pipeline.post import pieces, shorts, subtitles
from pipeline.post.visual_assets import title_html


def _has_libass() -> bool:
    if not shutil.which("ffmpeg"):
        return False
    r = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True)
    return " subtitles " in r.stdout


def test_the_episode_captions_take_their_direction_from_the_text(tmp_path, monkeypatch):
    srt = tmp_path / "s.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nوصار «غير مؤكد»\n", encoding="utf-8")
    seen = []
    monkeypatch.setattr(subtitles, "_geometry", lambda v: ("30/1", 1280, 720))
    monkeypatch.setattr(subtitles, "_ffmpeg", lambda *a: seen.append(" ".join(a)))
    subtitles.burn_in(tmp_path / "v.mp4", srt, tmp_path / "out.mp4")
    assert "Encoding=-1" in seen[0]


def test_the_shorts_captions_take_their_direction_from_the_text(tmp_path):
    assert "Encoding=-1" in shorts.filter_graph(30.0, 600, tmp_path / "s.srt", "Noto Sans Arabic")


def test_pieces_kept_from_before_the_fix_are_encoded_again():
    assert pieces.VERSION >= 3


@pytest.mark.skipif(not _has_libass(), reason="needs ffmpeg with libass")
@pytest.mark.parametrize("text, mark", [("وصار «غير مؤكد»", "⁧"), ("بتعمل كلود (Claude)", "⁧"),
                                        ("This is the end (really).", "⁦")])
def test_the_line_is_drawn_in_its_own_direction(tmp_path, text, mark):
    """The same picture as the line with its direction written in: RLI for Arabic, LRI for English."""
    def frame(name: str, line: str) -> bytes:
        srt = tmp_path / f"{name}.srt"
        srt.write_text(f"1\n00:00:00,000 --> 00:00:02,000\n{subtitles.isolate_latin(line)}\n", encoding="utf-8")
        vf = subtitles._subs_filter(str(srt), 700, 80, "PlayResX=700,PlayResY=80,FontSize=32,Alignment=2," + subtitles.TEXT_DIRECTION)
        return subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=700x80:d=1", "-vf", vf,
                               "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    plain = frame("plain", text)
    assert max(plain) > 100                                  # something was drawn
    assert plain == frame("marked", f"{mark}{text}⁩")


def test_an_arabic_card_that_starts_with_a_latin_name_still_reads_right_to_left():
    """GITEX Arabic Short 3: «GovIQ: مهارة جديدة لمساعد «تم» الذكي» was laid out left to right, so its words came in
    the wrong order: the browser's dir="auto" goes by the first letter alone. Every other card keeps its page as it
    was, so the cards already made stay valid."""
    from pipeline.post.visual_assets import name_html, number_html
    assert 'class="p" dir="rtl"' in title_html("GovIQ: مهارة جديدة لمساعد «تم» الذكي", 1280, 720)
    assert 'class="l" dir="rtl"' in number_html("5", "GITEX: ملايين مستخدم", 1280, 720)
    assert 'class="nm" dir="rtl"' in name_html("Core42", "شركة إماراتية", 1280, 720)
    for text in ("GovIQ: a new skill for the TAMM AI Assistant", "مهارة GovIQ الجديدة", "5 ملايين مستخدم"):
        assert 'class="p" dir="auto"' in title_html(text, 1280, 720)


def test_a_quoted_phrase_stays_on_one_line_of_a_title_card():
    page = title_html("من «منخفض» إلى «غير مؤكد»", 1280, 720)
    assert "«غير مؤكد»" in page and "من «منخفض» إلى" in page
    long = "«" + "كلمة " * 8 + "كلمة»"
    assert " " not in title_html(long, 1280, 720)       # a long quote may still wrap


@pytest.mark.parametrize("figure", ["100,000", "1,234,567", "1,234.5", "10:30", "24/7", "2.5%"])
def test_a_figure_is_one_unit_inside_an_arabic_line(figure):
    """2026-12-23: «100,000» was isolated as 100 and 000, and two Arabic captions showed 000,100."""
    assert subtitles.isolate_latin(f"تحوّل {figure} مهندس") == f"تحوّل \u2068{figure}\u2069 مهندس"


def test_punctuation_after_a_figure_or_a_name_stays_with_the_sentence():
    assert subtitles.isolate_latin("في 2026, ثم OpenAI: خبر") == "في \u20682026\u2069, ثم \u2068OpenAI\u2069: خبر"


@pytest.mark.skipif(not _has_libass(), reason="needs ffmpeg with libass")
@pytest.mark.parametrize("figure", ["100,000", "10:30", "24/7"])
def test_a_figure_is_drawn_left_to_right_in_an_arabic_caption(tmp_path, figure):
    """The same picture as the line with every character of the figure forced left to right (LRO)."""
    def frame(name: str, line: str) -> bytes:
        srt = tmp_path / f"{name}.srt"
        srt.write_text(f"1\n00:00:00,000 --> 00:00:02,000\n{line}\n", encoding="utf-8")
        vf = subtitles._subs_filter(str(srt), 700, 80, "PlayResX=700,PlayResY=80,FontSize=32,Alignment=2," + subtitles.TEXT_DIRECTION)
        return subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=700x80:d=1", "-vf", vf,
                               "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    drawn = frame("drawn", subtitles.isolate_latin(f"تحوّل {figure} مهندس"))
    assert max(drawn) > 100
    assert drawn == frame("forced", f"تحوّل \u2068\u202d{figure}\u202c\u2069 مهندس")
