"""Shorts covers (founder 2026-12-01): three styles in the episode-thumbnail look, one picked per Short by rule."""

from __future__ import annotations

import pytest

import re

from pipeline.post import short_cover as sc

NUMBER_SCRIPT = """[Section: Anthropic Delays AI Model]

[Visual: number 6-week | Anthropic AI model delay]
Anthropic has delayed an AI model by 6 weeks.

[Visual: photo Jeff Richards | Jeff Richards, Managing Partner, Notable Capital]
Yahoo Finance discussed the move with Jeff Richards of Notable Capital.
"""

SCENE_SCRIPT = """[Section: Sam Altman Urges AI Power Limits]

[Visual: photo Sam Altman | Sam Altman, OpenAI]
OpenAI's Sam Altman wants limits on superintelligence.

[Visual: photo Dario Amodei | Dario Amodei, CEO of Anthropic]
Anthropic CEO Dario Amodei said its next model slips at least 6 weeks.
"""


def test_a_short_that_opens_on_a_number_card_gets_the_number_cover():
    assert sc.style_for(NUMBER_SCRIPT) == "number"
    assert sc.opening_number(NUMBER_SCRIPT) == ("6", "week")


def test_a_number_later_in_the_script_does_not_make_a_number_cover():
    """Only the opening card counts: a figure in line six is not what the Short is about."""
    later = SCENE_SCRIPT + "\n[Visual: number 6-week | delay]\nIt slips six weeks.\n"
    assert sc.style_for(later) == "scene" and sc.opening_number(later) is None


def test_the_face_cover_is_only_ever_the_founders_choice():
    assert sc.style_for(SCENE_SCRIPT) == "scene"
    assert sc.style_for(SCENE_SCRIPT, wanted="face") == "face"
    assert sc.style_for(NUMBER_SCRIPT, wanted="face") == "face"
    assert sc.style_for(NUMBER_SCRIPT, wanted="scene") == "scene"
    assert sc.style_for(SCENE_SCRIPT, wanted="number") == "scene"      # no opening number to show: never invent one


def test_the_number_is_read_from_the_script_never_made_up():
    for marker, want in (("number $81.3B | Anthropic IPO", ("$81.3B", "")), ("number 40% | price cut", ("40%", "")),
                         ("number 400MW | Sharjah data centre", ("400", "MW")), ("number 6-week | delay", ("6", "week")),
                         ("number 100,000 | Arab women", ("100,000", ""))):
        assert sc.opening_number(f"[Section: x]\n\n[Visual: {marker}]\nLine.\n") == want


def test_the_title_splits_into_a_subject_line_and_a_yellow_line():
    assert sc.split_title("Anthropic Delays AI Model") == ("Anthropic", "Delays AI Model")
    assert sc.split_title("Sam Altman Urges AI Power Limits") == ("Sam Altman", "Urges AI Power Limits")
    assert sc.split_title("UAE Launches AI Agent") == ("UAE", "Launches AI Agent")
    assert sc.split_title("Outage") == ("Outage", "")
    assert sc.split_title("What Is Sovereign AI") == ("What Is", "Sovereign AI")          # no verb up front: an even break
    assert sc.split_title("Microsoft 365 Outage Hits Gulf Banks") == ("Microsoft 365 Outage", "Hits Gulf Banks")
    assert sc.split_title("Sovereign AI / Explained") == ("Sovereign AI", "Explained")     # the founder's own break


def test_the_object_comes_from_a_fixed_table_with_a_default():
    assert sc.object_for("Anthropic Delays AI Model", "delayed an AI model by 6 weeks") == "hourglass"
    assert sc.object_for("Microsoft 365 outage hits Gulf banks", "") == "warning"
    assert sc.object_for("Nvidia ships new chips", "GPU data centre") == "chip"
    assert sc.object_for("Something with no keyword", "") == "spark"
    # only the title and the first spoken line decide: a "billion" deep in the script is not what the Short is about
    deep = "[Section: x]\n\n[Visual: photo Jensen Huang]\nThe White House defended his return.\n\nNvidia is worth billions.\n"
    assert sc.object_for("White House Backs Huang's Return", deep) == "spark"
    assert set(sc.OBJECT_WORDS) <= set(sc.OBJECTS)       # every keyword points at a drawing that exists


def _px(page: str, cls: str) -> float:
    return float(re.search(rf"\.{cls}\{{[^}}]*?font-size:([\d.]+)px", page).group(1))


def test_every_style_keeps_its_words_inside_the_centre_square():
    """Profile grids crop a cover to the centre 1:1 (y 420-1500): nothing readable may sit outside it."""
    for style in ("face", "number", "scene"):
        page = sc.cover_html(style, "Anthropic Delays AI Model", number=("6", "week"), obj="hourglass",
                             face_png=b"x" if style == "face" else None)
        tops = [float(t) for t in re.findall(r"class=\"(?:words|num|unit|line|pill)[^\"]*\" style=\"top:([\d.]+)px", page)]
        assert tops and min(tops) >= 420 and max(tops) <= 1500, style
        assert "Anthropic" in page and "<script" not in page


def test_long_words_shrink_instead_of_running_off_the_cover():
    short = sc.cover_html("scene", "UAE Launches AI Agent", obj="spark")
    long = sc.cover_html("scene", "Superintelligence Regulation Negotiations Collapse", obj="spark")
    assert _px(long, "l1") < _px(short, "l1")


def test_the_face_cover_needs_the_cut_out_and_falls_back_without_it():
    assert "data:image/png;base64," in sc.cover_html("face", "Anthropic Delays AI Model", obj="hourglass", face_png=b"x")
    assert sc.style_for(SCENE_SCRIPT, wanted="face", have_face=False) == "scene"


def test_text_from_the_script_is_escaped():
    page = sc.cover_html("scene", "<b>Altman</b> & Co Urge Limits", obj="spark")
    assert "<b>Altman</b>" not in page and "&amp;" in page


def test_explainers_carry_no_breaking_tag():
    assert "BREAKING" in sc.cover_html("scene", "Sam Altman Urges AI Power Limits", obj="spark", breaking=True)
    assert "BREAKING" not in sc.cover_html("scene", "What Is Sovereign AI", obj="spark", breaking=False)


def test_arabic_covers_read_right_to_left():
    page = sc.cover_html("scene", "أنثروبيك بتأجّل الموديل", obj="hourglass", rtl=True)
    assert 'dir="rtl"' in page and "text-transform:uppercase" not in page


@pytest.fixture(autouse=True)
def _no_real_footage(tmp_path, monkeypatch):
    """No test reads the real reviewed/ folder or downloads a clip."""
    monkeypatch.setattr(sc, "REVIEWED", tmp_path / "reviewed")


class _FakeRenderer:
    def __init__(self):
        self.pages: dict[str, str] = {}

    def still(self, page, dest, transparent=False):
        self.pages[dest.name] = page
        return dest


def test_each_short_gets_a_cover_recorded_beside_it(tmp_path):
    out = tmp_path / "2026-12-01-brk-anthropic-model-delay-en"
    made = [{"title": "Anthropic Delays AI Model", "file": "short_01.mp4"}]
    r = _FakeRenderer()
    sc.render(r, made, NUMBER_SCRIPT, out)
    assert made[0]["cover"] == "short_01_cover.png" and made[0]["cover_style"] == "number"
    page = r.pages["short_01_cover.png"]
    assert ">6<" in page and "weeks" in page and "BREAKING" in page


def test_only_breaking_shorts_say_breaking(tmp_path):
    r = _FakeRenderer()
    sc.render(r, [{"title": "What Is Sovereign AI", "file": "short_01.mp4"}], "[Section: What Is Sovereign AI]\n\nLine.\n",
              tmp_path / "2026-12-01-exp-sovereign-ai-en")
    assert "BREAKING" not in r.pages["short_01_cover.png"]


def test_an_episodes_shorts_each_read_their_own_section(tmp_path):
    made = [{"title": "Sam Altman Urges AI Power Limits", "file": "short_01.mp4"},
            {"title": "Anthropic Delays AI Model", "file": "short_02.mp4"}]
    sc.render(_FakeRenderer(), made, SCENE_SCRIPT + "\n" + NUMBER_SCRIPT, tmp_path / "2026-W49-en")
    assert [m["cover_style"] for m in made] == ["scene", "number"]


def test_a_number_cover_without_a_unit_still_shows_an_object():
    page = sc.cover_html("number", "Anthropic IPO Raises Record Sum", number=("$81.3B", ""), obj="money")
    assert "<svg" in page


def test_scene_covers_come_in_more_than_one_light_and_a_short_keeps_its_own():
    titles = ["Sam Altman Urges AI Power Limits", "Anthropic Denies Claude Sabotage", "White House Backs Huang's Return",
              "What Is Sovereign AI", "UAE Launches AI Agent", "Microsoft 365 Outage Hits Gulf Banks"]
    assert len({sc._ground("scene", t) for t in titles}) >= 2
    assert sc._ground("scene", titles[0]) == sc._ground("scene", titles[0])


def test_arabic_breaking_covers_say_ajil_not_breaking():
    """Founder 2026-12-15: an Arabic cover's tag is «عاجل»; the English word stays on English covers."""
    page = sc.cover_html("scene", "ميتا: انقطاع واتساب", obj="spark", breaking=True, rtl=True)
    assert "عاجل" in page and "BREAKING" not in page
    assert "عاجل" not in sc.cover_html("scene", "Meta Outage", obj="spark", breaking=True)


def test_the_founder_can_drop_the_tag_on_a_story_that_is_no_longer_news(tmp_path, monkeypatch):
    """Founder 2026-12-15: Shorts posted days after the story are not «عاجل». `tag: none` in shorts.yaml drops it."""
    name = "2026-12-14-brk-meta-whatsapp-instagram-outage-ar"
    (tmp_path / "reviewed" / name).mkdir(parents=True)
    (tmp_path / "reviewed" / name / "shorts.yaml").write_text("tag: none\n", encoding="utf-8")
    monkeypatch.setattr(sc, "REVIEWED", tmp_path / "reviewed")
    r = _FakeRenderer()
    sc.render(r, [{"title": "ميتا", "file": "short_01.mp4"}], "[Section: ميتا]\n\nسطر.\n", tmp_path / name, rtl=True)
    page = r.pages["short_01_cover.png"]
    assert "عاجل" not in page and 'class="pill"' not in page


# founder 2026-12-15 (option A): a breaking Short's cover is a frame of its own footage, headline in the lower third
JPEG = b"\xff\xd8fake-jpeg"


def test_the_footage_cover_shows_the_shot_and_splits_the_company_from_the_headline():
    page = sc.cover_html("footage", "ميتا: انقطاع واتساب في الإمارات", footage=JPEG, breaking=False, rtl=True)
    assert "data:image/jpeg;base64," in page and 'class="kicker' in page
    kicker = re.search(r'class="kicker[^"]*"[^>]*>([^<]*)<', page).group(1)
    assert kicker == "ميتا" and "انقطاع" in page and "<svg" not in page and 'class="rays"' not in page


def test_a_title_without_a_colon_has_no_company_line():
    page = sc.cover_html("footage", "أنثروبيك تكتشف ثغرات بالتشفير", footage=JPEG, rtl=True)
    assert 'class="kicker' not in page and "أنثروبيك" in page


def test_the_footage_cover_keeps_its_words_inside_the_centre_square():
    page = sc.cover_html("footage", "ميتا: انقطاع واتساب في الإمارات", footage=JPEG, rtl=True)
    tops = [float(t) for t in re.findall(r'class="(?:kicker|head|pill)[^"]*" style="top:([\d.]+)px', page)]
    assert len(tops) == 3 and min(tops) >= 420 and max(tops) <= 1500
    head = re.search(r'class="head[^"]*" style="top:([\d.]+)px', page)
    lines = re.findall(r'<div class="h\d">', page)
    assert float(head.group(1)) + 2 * _px(page, "head") * 1.2 <= 1500 and len(lines) <= 2


def test_the_cover_shot_is_the_founders_pick_else_the_first_clip(tmp_path, monkeypatch):
    name = "2026-12-14-brk-meta-whatsapp-instagram-outage-ar"
    d = tmp_path / "reviewed" / name
    d.mkdir(parents=True)
    (d / "visuals.yaml").write_text("network ring:\n- https://x/ring.mp4\nserver hall with one dark row:\n- https://x/hall.mp4\n",
                                   encoding="utf-8")
    monkeypatch.setattr(sc, "REVIEWED", tmp_path / "reviewed")
    assert sc.cover_clip_url(tmp_path / name) == "https://x/ring.mp4"
    (d / "shorts.yaml").write_text("cover_shot: Server Hall\n", encoding="utf-8")
    assert sc.cover_clip_url(tmp_path / name) == "https://x/hall.mp4"
    assert sc.cover_clip_url(tmp_path / "2026-12-01-brk-nothing-en") is None


def test_breaking_shorts_get_the_footage_cover_and_fall_back_without_footage(tmp_path, monkeypatch):
    out = tmp_path / "2026-12-14-brk-meta-whatsapp-instagram-outage-ar"
    monkeypatch.setattr(sc, "cover_footage", lambda out_dir: JPEG)
    r, made = _FakeRenderer(), [{"title": "ميتا: انقطاع", "file": "short_01.mp4"}]
    sc.render(r, made, "[Section: ميتا: انقطاع]\n\nسطر.\n", out, rtl=True)
    assert made[0]["cover_style"] == "footage" and "data:image/jpeg;base64," in r.pages["short_01_cover.png"]
    monkeypatch.setattr(sc, "cover_footage", lambda out_dir: None)
    sc.render(r, made, "[Section: ميتا: انقطاع]\n\nسطر.\n", out, rtl=True)
    assert made[0]["cover_style"] == "scene"


def test_explainer_shorts_keep_their_cover_and_never_fetch_footage(tmp_path, monkeypatch):
    def boom(out_dir):
        raise AssertionError("fetched")
    monkeypatch.setattr(sc, "cover_footage", boom)
    made = [{"title": "What Is Sovereign AI", "file": "short_01.mp4"}]
    sc.render(_FakeRenderer(), made, "[Section: What Is Sovereign AI]\n\nLine.\n", tmp_path / "2026-12-01-exp-sovereign-ai-en")
    assert made[0]["cover_style"] == "scene"


# ── Founder 2026-12-17: topic accent, language tag, the presenter on some covers ───────────────────────────────
def test_footage_covers_take_the_topics_accent_and_a_language_tag():
    page = sc.cover_html("footage", "Anthropic: AI Finds Encryption Flaws", footage=JPEG, accent=sc.ACCENTS["security"],
                         lang_tag=True)
    assert sc.ACCENTS["security"] in page and sc.GOLD not in page and '>EN<' in page
    assert ">عربي<" in sc.cover_html("footage", "أنثروبيك تكتشف ثغرات", footage=JPEG, rtl=True, lang_tag=True)
    assert sc.GOLD in sc.cover_html("footage", "Mira Lab: Agents", footage=JPEG)            # no topic: gold as before


def test_the_topic_is_read_from_the_same_words_the_posting_rules_use():
    words = {"security": ["breach", "ثغر"], "money": ["stock", "أسهم"]}
    assert sc.topic_for("DoorDash Data Hit in AI Breach", "", words) == "security"
    assert sc.topic_for("أنثروبيك تكتشف ثغرات", "", words) == "security"
    assert sc.topic_for("Oracle Stock Falls 61%", "", words) == "money"
    assert sc.topic_for("Mira Lab", "", words) == ""


def test_the_presenter_is_on_some_covers_and_both_editions_agree(tmp_path, monkeypatch):
    monkeypatch.setattr(sc, "REVIEWED", tmp_path / "reviewed")
    names = [f"2026-12-{d:02d}-brk-story-{d}" for d in range(1, 31)]
    picked = [n for n in names if sc.wants_face(tmp_path / f"{n}-en", 3)]
    assert 0 < len(picked) < len(names)                                      # some, not all
    assert all(sc.wants_face(tmp_path / f"{n}-ar", 3) for n in picked)
    assert not any(sc.wants_face(tmp_path / f"{n}-en", 0) for n in names)
    d = tmp_path / "reviewed" / f"{names[0]}-en"
    d.mkdir(parents=True)
    (d / "shorts.yaml").write_text("cover_face: yes\n", encoding="utf-8")
    assert sc.wants_face(tmp_path / f"{names[0]}-en", 0)


def test_the_presenter_stands_above_the_words_inside_the_square():
    page = sc.cover_html("footage", "Anthropic: AI Finds Encryption Flaws", footage=JPEG, face_png=b"png")
    face_top = float(re.search(r'class="face"[^>]*style="top:([\d.]+)px', page).group(1))
    kick_top = float(re.search(r'class="kicker[^"]*" style="top:([\d.]+)px', page).group(1))
    assert face_top >= 420 and face_top < kick_top


def test_a_short_arabic_line_stays_on_the_cover():
    page = sc.cover_html("footage", "أوراكل: السهم يهبط ٦١٪", footage=JPEG, rtl=True)
    assert _px(page, "head") * 0.68 * len("السهم يهبط ٦١٪") <= 940
