"""Founder 2026-12-29, on three Arabic Shorts: the openings were word for word, «كلها» was said the Lebanese way,
«فرق الحماية» (teams) was said as "difference", and the dots of two card lines ran into each other."""
import re

from pipeline import breaking_ar
from pipeline.post import shorts
from pipeline.post.visual_assets import title_html
from tests.test_breaking import FakeClient, good_draft
from tests.test_breaking_ar import ON, _ids, ar_draft

AR, EN = "غوغل تمنع استخدام جيميناي لاختراق التشفير", "Google bars Gemini from breaking encryption"


def _cards(text):
    v = shorts.variants()[0]
    return {"title": shorts.title_html(text, v, 600), "hook": shorts.hook_html(text, "s"),
            "overlay": shorts.hook_overlay_html(text, 600), "ask": shorts.end_html("s", ask=text),
            "end": shorts.end_html("s", text=text), "face": shorts.end_face_html("s", "n", ask=text),
            "card": title_html(text, 1920, 1080)}


def _leading(page, text):
    """The line height of the block that holds the text."""
    cls = re.search(r'class="(\w+)"[^>]*>' + re.escape(text), page).group(1)
    return float(re.search(r"\." + cls + r"\{font:800 [\d.]+px/([\d.]+)|\." + cls + r"\{[^}]*font:800 [\d.]+px/([\d.]+)",
                           page).group(1) or re.search(r"\." + cls + r"\{[^}]*?px/([\d.]+)", page).group(1))


def test_arabic_card_lines_stand_apart_and_english_ones_are_unchanged():
    for name, page in _cards(AR).items():
        assert _leading(page, AR) >= 1.4, name
    for name, page in _cards(EN).items():
        assert _leading(page, EN) <= 1.1, name


def test_a_word_the_voice_keeps_saying_wrong_is_sent_back():
    lines = ar_draft().lines
    lines[4] = lines[4].model_copy(update={"spoken": "وهالأعطال كلها صارت بنفس الأسبوع."})
    problems = breaking_ar.mechanical(ar_draft(lines=lines), good_draft(_ids()))
    assert any("كلها" in p for p in problems)


def test_teams_are_not_read_as_difference():
    from pipeline.video.eleven_tts import eleven_fixes, respell
    said = respell("بس فرق الحماية، وفرق الأمن", eleven_fixes())
    assert said.count("فِرَق") == 2 and "فرق " not in said


def test_a_word_for_word_line_is_translated_again():
    fine = breaking_ar.Fidelity(unfaithful=[])
    client = FakeClient([ar_draft(), breaking_ar.Fidelity(unfaithful=[], literal=[1], literal_notes="the hook"),
                         ar_draft(), fine])
    assert breaking_ar.make(good_draft(_ids()), ON, client) is not None
    assert client.outputs == []          # the second try was asked for


def test_wording_alone_never_loses_the_twin():
    stiff = breaking_ar.Fidelity(unfaithful=[], literal=[0])
    client = FakeClient([ar_draft(), stiff, ar_draft(), stiff])
    assert breaking_ar.make(good_draft(_ids()), ON, client) is not None


def test_a_wrong_fact_still_does():
    bad = breaking_ar.Fidelity(unfaithful=[2], literal=[0])
    client = FakeClient([ar_draft(), bad, ar_draft(), bad])
    assert breaking_ar.make(good_draft(_ids()), ON, client) is None


def test_trusts_is_not_written_with_the_word_that_also_reads_documents():
    """Founder 2026-12-29: «بيوثق» (trusts) was said as «بيوثّق» (documents)."""
    lines = ar_draft().lines
    lines[7] = lines[7].model_copy(update={"spoken": "طيب، بعد هالخبر، شركتك بتوثق بهالحماية؟"})
    assert any("بتوثق" in p for p in breaking_ar.mechanical(ar_draft(lines=lines), good_draft(_ids())))


def test_words_heard_wrong_in_the_gemini_short_are_sent_back():
    """Founder 2026-12-29: «بيضعف» (weakens) was said "doubles", and «مطمّن» was said wrong."""
    for spoken, word in (("ممنوع أي إشي بيضعف التشفير.", "بيضعف"), ("فريقكم مطمّن للحماية؟", "مطمن")):
        lines = ar_draft().lines
        lines[4] = lines[4].model_copy(update={"spoken": spoken})
        assert any(f"«{word}»" in p for p in breaking_ar.mechanical(ar_draft(lines=lines), good_draft(_ids())))
