"""The explainer identity «paper» (founder 2026-11-30): loading, per-week choice, every card drawn in it, the
card cache keyed by it, and its text clearing WCAG AA on the light ground. The weekly show stays on the house look."""
from datetime import datetime, timezone
from pathlib import Path

import pytest

from pipeline.language import apply_language
from pipeline.post import charts, overlays, packaging, shorts
from pipeline.post import visual_assets as va
from pipeline.post.theme import (
    HOUSE,
    apply_theme,
    contrast,
    contrast_problems,
    load_theme,
    series_badge,
    theme_for,
    week_theme,
)

PAPER = load_theme("paper")
HOUSE_MARKS = ("#2C0F66", "#1E0A47", "30,10,71", "#D9B13B", "#E4DCF7")   # violet ground and plates, gold, lavender
PAPER_MARKS = ("#F4F4F6", "#17141F", "#5B2BD6")  # light ground, dark text, violet accent


@pytest.fixture(autouse=True)
def _english():
    apply_language({}, "2026-s2e02-uae-ai-whos-who-en")
    yield
    apply_language({}, "2026-W48")


def _item():
    from pipeline.models import NewsItem
    return NewsItem(title="Microsoft invests in G42", url="https://www.reuters.com/x", source="Reuters",
                    source_type="news", summary="", published=datetime(2024, 4, 16, tzinfo=timezone.utc))


def test_paper_loads_with_the_founders_palette():
    t = PAPER
    assert (t.ground, t.panel, t.text, t.quiet, t.accent, t.rule, t.line) == (
        "#F4F4F6", "#FFFFFF", "#17141F", "#6B6680", "#5B2BD6", "#C9A227", "#D9D6E3")
    assert t.light and not HOUSE.light
    assert (t.wordmark, t.wordmark_bold) == ("AI This Week ·", "Explained")
    # fonts unchanged
    assert (t.display, t.body, t.mono) == (HOUSE.display, HOUSE.body, HOUSE.mono)


def test_paper_text_clears_wcag_aa_on_the_light_ground():
    assert contrast_problems(PAPER) == []
    assert contrast(PAPER.accent, PAPER.ground) >= 4.5 and contrast(PAPER.quiet, PAPER.ground) >= 4.5
    assert contrast(PAPER.text, PAPER.ground) >= 7
    assert contrast(PAPER.rule, PAPER.ground) < 4.5      # gold is for thin rules only, never text


def test_a_theme_with_unreadable_text_is_refused(tmp_path):
    (tmp_path / "pale.yaml").write_text("ground: '#F4F4F6'\ntext: '#C9A227'\n", encoding="utf-8")
    with pytest.raises(ValueError, match="WCAG"):
        load_theme("pale", tmp_path)
    (tmp_path / "typo.yaml").write_text("pannel: '#FFFFFF'\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unknown keys pannel"):
        load_theme("typo", tmp_path)


def test_explainer_weeks_wear_paper_and_news_weeks_the_house(tmp_path):
    (tmp_path / "reviewed" / "2026-W48-en").mkdir(parents=True)
    assert week_theme("2026-s2e02-uae-ai-whos-who-en", tmp_path) == "paper"       # by the folder name
    assert week_theme("2026-s9e01-anything-en", tmp_path) == "paper"
    assert week_theme("2026-W48-en", tmp_path) is None
    assert week_theme("2026-11-28-exp-uae-mira-ai-agent-en", tmp_path) is None
    assert theme_for({}, "2026-W48-en") is HOUSE and theme_for({}, "2026-W48") is HOUSE
    assert theme_for({}, "2026-s1e03-training-vs-inference-en").name == "paper"
    # a week's meta.yaml can say so explicitly (and so can an explainer opt out)
    d = tmp_path / "reviewed" / "2026-s3e01-x-en"
    d.mkdir(parents=True)
    (d / "meta.yaml").write_text("theme: house\nseries_badge: 'AI FOR DECISION-MAKERS · EP 1'\n", encoding="utf-8")
    assert week_theme("2026-s3e01-x-en", tmp_path) == "house"
    cfg = apply_theme({"visuals": {}}, "2026-s3e01-x-en", tmp_path)
    assert cfg["visuals"]["theme"] == "house" and cfg["visuals"]["series_badge"] == "AI FOR DECISION-MAKERS · EP 1"
    news = apply_theme({"visuals": {}}, "2026-W48-en", tmp_path)
    assert "theme" not in news["visuals"] and theme_for(news) is HOUSE


def test_a_week_can_set_its_own_music_level(tmp_path):
    d = tmp_path / "reviewed" / "2026-s2e02-x"
    d.mkdir(parents=True)
    (d / "meta.yaml").write_text("music_db: -32\n", encoding="utf-8")
    cfg = apply_theme({"post": {"audio": {"music_db": -24, "lra": 7}}}, "2026-s2e02-x", tmp_path)
    assert cfg["post"]["audio"] == {"music_db": -32.0, "lra": 7}
    other = apply_theme({"post": {"audio": {"music_db": -24}}}, "2026-s2e03-x", tmp_path)
    assert other["post"]["audio"]["music_db"] == -24


def test_every_explainer_folder_names_its_theme_and_badge():
    import re

    import yaml

    from pipeline.post.theme import ROOT
    folders = sorted((ROOT / "reviewed").glob("2026-s*-en"))
    assert folders
    for d in folders:
        meta = yaml.safe_load((d / "meta.yaml").read_text(encoding="utf-8"))
        ep = re.match(r"^\d{4}-s\d+e(\d+)", d.name).group(1)
        assert meta["theme"] == "paper", d.name
        assert meta["series_badge"].endswith(f"· EP {int(ep)}"), d.name
        assert series_badge({}, d.name) == meta["series_badge"]
    assert series_badge({}, "2026-s2e02-uae-ai-whos-who-en") == "AI IN THE GULF · EP 2"
    assert series_badge({}, "2026-s1e01-gpu-cpu-tpu-npu-en") == "AI EXPLAINED · EP 1"


def _pages(theme):
    w, h = 1280, 720
    spec = charts.load_charts(charts.charts_path(Path("output") / "2026-s2e02-uae-ai-whos-who-en"))
    return {
        "title": va.title_html("G42, a family of companies", w, h, theme),
        "number": va.number_html("$1.5B", "Microsoft's stake", w, h, theme),
        "source": va.source_html(_item(), w, h, theme),
        "name": va.name_html("Peng Xiao", "G42 Group CEO", w, h, theme),
        "backdrop": va.backdrop_html("data", w, h, theme),
        "timeline": charts.chart_html("timeline", spec["timelines"]["building_the_system"], w, h, "en", theme),
        "map": charts.chart_html("map", spec["maps"]["g42_family"], w, h, "en", theme),
        "label": overlays.card_html("Three institutions", "onscreen", w, h, theme),
        "chip": overlays.card_html("G42", "topic", w, h, theme),
        "thumb": packaging.thumbnail_html("Who runs *AI*?", "AI This Week", None, theme=theme, badge="AI IN THE GULF · EP 2"),
        "end": packaging.end_card_html("AI This Week", w, h, portrait=False, theme=theme),
        "opening": packaging.opening_backdrop_html("AI This Week", "WHO RUNS AI", "line", 400, w, h, theme),
        "short_end": shorts.end_html("AI This Week", "x", None, theme),
        "short_hook": shorts.hook_html("Hook", "AI This Week", theme),
    }


def test_paper_weeks_draw_every_card_in_paper():
    for kind, page in _pages(PAPER).items():
        for mark in HOUSE_MARKS:
            assert mark not in page, f"{kind} still carries the house colour {mark}"
        assert PAPER.ground in page or PAPER.panel in page or PAPER.plate in page, kind
        assert PAPER.text in page or PAPER.accent in page, kind
    pages = _pages(PAPER)
    for kind in ("title", "number", "source", "timeline", "map", "backdrop"):
        assert "AI This Week ·" in pages[kind] and "<b>Explained</b>" in pages[kind], kind
    assert "AI IN THE GULF · EP 2" in pages["thumb"] and "<b>AI</b>" in pages["thumb"]
    assert "Explained" in pages["thumb"]


def test_news_weeks_keep_the_house_cards():
    for kind, page in _pages(HOUSE).items():
        assert any(m in page for m in HOUSE_MARKS) or "30,10,71" in page, kind
        for mark in ("#F4F4F6", "#5B2BD6", "Explained"):
            assert mark not in page, f"{kind} picked up the paper colour {mark}"


def test_the_house_animation_has_a_light_variant():
    html_paper = va.TECH_MOTION_HTML.format(w=10, h=10, seed=1, line=PAPER.motion_line, dot=PAPER.motion_dot,
                                            pulse=PAPER.motion_pulse, k=va.MOTION_ALPHA[True])
    assert "232,178,74" not in html_paper and PAPER.motion_line in html_paper
    assert va.MOTION_ALPHA[False] == "0.5"     # the house network is drawn as before


def test_card_cache_key_includes_the_theme():
    parts = (("card", "<page>"),)
    house = va.card_key(parts, 1280, 720, 30, HOUSE)
    paper = va.card_key(parts, 1280, 720, 30, PAPER)
    assert house != paper
    assert house == va.card_key(parts, 1280, 720, 30)              # the house key is the default
    # the number card's key holds only the figure and label: the theme alone must change it
    num = (("number", "$1.5B", "stake"),)
    assert va.card_key(num, 1280, 720, 30, HOUSE) != va.card_key(num, 1280, 720, 30, PAPER)


def test_explainer_end_card_says_more_explainers_not_weekly():
    import re
    from pipeline.post.packaging import end_card_html
    from pipeline.post.theme import load_theme
    from pipeline.language import ui
    note = lambda h: re.findall(r'class="note">([^<]*)', h)
    assert note(end_card_html("x", theme=load_theme("paper"))) == [ui("explainers")]
    assert note(end_card_html("x")) == [ui("weekly")]


# ── An Arabic explainer's thumbnail carries Arabic labels (founder 2026-12-08) ─────────────────────────────────
SHOW_AR = "أسبوع الذكاء الاصطناعي"


def test_arabic_badge_uses_the_series_arabic_name_and_western_digits():
    from pipeline.post.theme import ROOT, badge_ar
    assert badge_ar("AI EXPLAINED · EP 5") == "الذكاء الاصطناعي ببساطة · الحلقة 5"
    assert badge_ar("AI IN THE GULF · EP 2") == "الذكاء الاصطناعي في الخليج · الحلقة 2"  # MSA on thumbnails (founder 2026-12-16)
    assert badge_ar("AI FOR DECISION-MAKERS · EP 4") == "الذكاء الاصطناعي لأصحاب القرار · الحلقة 4"
    assert badge_ar("SOME NEW SERIES · EP 1") == "SOME NEW SERIES · EP 1"      # no Arabic name known: never invented
    assert series_badge({}, "2026-s1e05-ai-agents", "ar") == "الذكاء الاصطناعي ببساطة · الحلقة 5"
    assert series_badge({}, "2026-s1e05-ai-agents-en", "en") == "AI EXPLAINED · EP 5"
    assert series_badge({}, "2026-s1e05-ai-agents") == "AI EXPLAINED · EP 5"   # no language asked: as written
    # every Arabic explainer folder's badge has an Arabic form (a new series needs its name in SERIES_AR)
    folders = [d for d in sorted((ROOT / "reviewed").glob("2026-s*")) if not d.name.endswith("-en")]
    assert folders
    for d in folders:
        badge = series_badge({}, d.name, "ar")
        assert "الحلقة" in badge and "EP" not in badge, d.name


def test_arabic_explainer_thumbnail_has_arabic_labels_and_the_others_are_unchanged():
    badge_en = "AI EXPLAINED · EP 5"
    try:
        apply_language({}, "2026-s1e05-ai-agents")
        before = packaging.thumbnail_html("يتصرّف. أتثق به؟", SHOW_AR, None, theme=PAPER, badge=badge_en)
        page = packaging.thumbnail_html("يتصرّف. أتثق به؟", SHOW_AR, None, theme=PAPER,
                                        badge=series_badge({"visuals": {"series_badge": badge_en}}, None, "ar"), lang="ar")
        from pipeline.post.theme import DOT_AR
        assert f'<div class="badge" dir="rtl">الذكاء الاصطناعي ببساطة {DOT_AR} الحلقة 5</div>' in page
        # the name mirrors the English one: the show in quiet type, the series' word «ببساطة» in bold
        assert f'<div class="brand"><span dir="rtl">{SHOW_AR} {DOT_AR} <b>ببساطة</b></span></div>' in page
        assert "font-family:Sans" in DOT_AR and "font-weight:900" in DOT_AR     # Kufi's own «·» is lost at phone size
        for english in ("AI EXPLAINED", "EP 5", "AI This Week", "Explained"):
            assert english not in page, english
        # tracking and capitals break Arabic joining: the Arabic labels switch both off and lead with the Arabic face
        rule = page.split(".badge{font-family:")[1].split("}")[0]
        assert rule.startswith("Kufi,") and "letter-spacing:0" in rule and "text-transform:none" in rule
        assert ".brand{font-family:Kufi," in page
        assert before != page and "AI This Week" in before          # without lang the page is the old one
    finally:
        apply_language({}, "2026-s2e02-uae-ai-whos-who-en")
    # an English explainer: the same page with or without the language, English labels, no Arabic rules
    en = packaging.thumbnail_html("IT ACTS. TRUST IT?", "AI This Week", None, theme=PAPER, badge=badge_en, lang="en")
    assert en == packaging.thumbnail_html("IT ACTS. TRUST IT?", "AI This Week", None, theme=PAPER, badge=badge_en)
    assert '<div class="badge">AI EXPLAINED · EP 5</div>' in en and "AI This Week · <b>Explained</b>" in en
    assert "Kufi,Mono" not in en and 'dir="rtl"' not in en and "letter-spacing:.18em;text-transform:uppercase" in en
    # the weekly (house) thumbnail takes no notice of the language argument
    assert (packaging.thumbnail_html("80 ألف موظف. سنتين.", SHOW_AR, lang="ar")
            == packaging.thumbnail_html("80 ألف موظف. سنتين.", SHOW_AR))


def test_render_thumbnail_asks_for_the_badge_in_the_episode_language(tmp_path, monkeypatch):
    import json
    seen = []

    class FakeRenderer:
        def __init__(self, *a): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def still(self, page, dest):
            seen.append(page)
            Path(dest).write_bytes(b"png")
            return dest

    monkeypatch.setattr(va, "Renderer", FakeRenderer)
    monkeypatch.setattr(packaging, "portrait_still", lambda: None)
    try:
        for week, lang in (("2026-s1e05-ai-agents", "ar"), ("2026-s1e05-ai-agents-en", "en")):
            out = tmp_path / week
            out.mkdir()
            (out / "plan.json").write_text(json.dumps({"thumbnail_text_ar": "يتصرّف. أتثق به؟",
                                                       "thumbnail_text_en": "IT ACTS. TRUST IT?"}), encoding="utf-8")
            cfg = apply_theme(apply_language({"scripting": {"channel_name": SHOW_AR, "channel_name_en": "AI This Week"}},
                                             week), week)
            assert cfg["language"] == lang
            seen.clear()
            packaging.render_thumbnail(out, cfg)
            arabic = "الذكاء الاصطناعي ببساطة" in seen[0] and "الحلقة 5" in seen[0] and "<b>ببساطة</b>" in seen[0]
            english = "AI EXPLAINED · EP 5" in seen[0] and "<b>Explained</b>" in seen[0]
            assert (arabic, english) == ((True, False) if lang == "ar" else (False, True)), week
    finally:
        apply_language({}, "2026-s2e02-uae-ai-whos-who-en")


# ── Inside the video: cards, opening frame and end card of an Arabic explainer (founder 2026-12-09) ───────────
ENGLISH_LABELS = ("AI This Week", "Explained", "AI EXPLAINED", "AI IN THE GULF", "DECISION-MAKERS")


def _video_pages(lang):
    """Every in-video page that carries the theme's name, as an episode in `lang` draws it in «paper»."""
    w, h = 1280, 720
    cfg = {"language": lang}
    spec = charts.load_charts(charts.charts_path(Path("output") / "2026-s2e02-uae-ai-whos-who-en"))
    return {
        "title": va.title_html("الوكيل يخطّط ثم ينفّذ", w, h, PAPER),
        "number": va.number_html("1 من 5", "مهام أُنجزت كاملة", w, h, PAPER),
        "source": va.source_html(_item(), w, h, PAPER),
        "backdrop": va.backdrop_html("data", w, h, PAPER),
        "map": charts.chart_html("map", spec["maps"]["g42_family"], w, h, lang, PAPER),
        "opening": packaging.opening_backdrop_html(packaging._brand(cfg, PAPER), "يتصرّف. أتثق به؟", "سطر", 400, w, h, PAPER, lang),
        "end": packaging.end_card_html(packaging._brand(cfg, PAPER), w, h, portrait=False, theme=PAPER, lang=lang),
    }


def test_paper_theme_has_an_arabic_name():
    assert PAPER.mark("ar") == ("أسبوع الذكاء الاصطناعي ·", "ببساطة")
    assert PAPER.mark("en") == PAPER.mark() == ("AI This Week ·", "Explained")
    assert HOUSE.mark("ar") == ("", "") and not HOUSE.arabic_mark("ar") and not PAPER.arabic_mark("en")
    assert packaging._brand({"language": "ar"}, PAPER) == "أسبوع الذكاء الاصطناعي · ببساطة"
    assert packaging._brand({"language": "en"}, PAPER) == "AI This Week · Explained"


def test_arabic_explainer_video_pages_carry_no_english_label():
    from pipeline.post.theme import DOT_AR
    try:
        apply_language({}, "2026-s1e05-ai-agents")
        pages = _video_pages("ar")
        for kind, page in pages.items():
            shown = page.split("</style>")[-1]                 # what the page draws, without its style sheet
            for english in ENGLISH_LABELS:
                assert english not in shown, f"{kind} still shows {english}"
            assert "ببساطة" in shown and SHOW_AR.split()[0] in shown, kind
        for kind in ("title", "number", "source", "backdrop", "map"):        # the corner name on every card
            assert f'<div class="tag">{SHOW_AR} {DOT_AR} <b>ببساطة</b></div>' in pages[kind], kind
            rule = pages[kind].split(".tag{font:500 ")[1].split("}")[0]
            assert "Kufi," in rule and "letter-spacing:0" in rule and "text-transform:none" in rule and "direction:rtl" in rule
        assert f'<div class="show">{SHOW_AR} {DOT_AR} ببساطة</div>' in pages["opening"]
        rule = pages["opening"].split(".show{font-family:")[1].split("}")[0]
        assert rule.startswith("Kufi,") and "letter-spacing:0" in rule and "text-transform:none" in rule
        assert f'<div class="show">{SHOW_AR}<br>ببساطة</div>' in pages["end"]
        assert ".show{font-family:Kufi," in pages["end"] and ".name,.note{font-family:Kufi," in pages["end"]
        # cards kept from a render with the English name are drawn again; other episodes keep their cards
        parts = ("title", "x")
        arabic_key = va.card_key(parts, 1280, 720, 30, PAPER)
        house_ar = va.card_key(parts, 1280, 720, 30, HOUSE)
    finally:
        apply_language({}, "2026-s2e02-uae-ai-whos-who-en")
    assert arabic_key != va.card_key(parts, 1280, 720, 30, PAPER)
    assert house_ar == va.card_key(parts, 1280, 720, 30, HOUSE)             # the weekly show: one key in both languages


def test_english_explainer_video_pages_are_the_old_ones():
    pages = _video_pages("en")
    for kind, page in pages.items():
        assert "ببساطة" not in page and "Kufi,Sans" not in page and "Kufi,Mono" not in page and "Kufi,Display" not in page, kind
    for kind in ("title", "number", "source", "backdrop", "map"):
        assert '<div class="tag">AI This Week · <b>Explained</b></div>' in pages[kind], kind
    assert '<div class="show">AI This Week · Explained</div>' in pages["opening"]
    assert '<div class="show">AI This Week · Explained</div>' in pages["end"]
    # the language argument changes nothing for English or for the house look
    assert pages["opening"] == packaging.opening_backdrop_html("AI This Week · Explained", "يتصرّف. أتثق به؟", "سطر", 400, 1280, 720, PAPER)
    assert pages["end"] == packaging.end_card_html("AI This Week · Explained", 1280, 720, portrait=False, theme=PAPER)
    assert (packaging.end_card_html(SHOW_AR, 1280, 720, portrait=False, lang="ar")
            == packaging.end_card_html(SHOW_AR, 1280, 720, portrait=False))
    assert (packaging.opening_backdrop_html(SHOW_AR, "كلمتين", "سطر", 400, 1280, 720, lang="ar")
            == packaging.opening_backdrop_html(SHOW_AR, "كلمتين", "سطر", 400, 1280, 720))
