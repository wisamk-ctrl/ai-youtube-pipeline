

def test_long_figures_fit_on_one_line():
    """W48-en: "more than $30 billion" wrapped to three lines and ran off the top of the frame."""
    from pipeline.post.visual_assets import number_size
    assert number_size("80%", 1920, 1080) == 1080 * 0.3
    long = number_size("more than $30 billion", 1920, 1080)
    assert long * 0.58 * len("more than $30 billion") <= 1920 * 0.84 + 1


def test_off_topic_footage_is_refused_even_when_asked_for():
    """W48-en: an alien, the moon and an 'on air' desk reached a news episode."""
    from pipeline.post.visual_assets import relevance
    assert relevance("alien technology", "alien, sci-fi, technology") is None
    assert relevance("moon space data", "moon, space, data") is None
    assert relevance("server room data center", "server, data, center, rack") == 3


def test_religious_calligraphy_and_cartoons_are_never_stock():
    """2026-11-30: Arabic religious calligraphy played behind 'language' lines in two explainer drafts."""
    from pipeline.post.visual_assets import NEVER
    for word in ("calligraphy", "islamic", "quran", "bismillah", "cartoon", "anime", "chalkboard", "matrix"):
        assert word in NEVER



def test_a_war_or_verdict_headline_never_goes_on_a_source_card():
    """Founder 2026-11-29 (official sources only on conflict) and the 2026-11-30 drafts."""
    from datetime import datetime, timezone
    from pipeline.models import NewsItem
    from pipeline.post.visual_assets import card_headline
    def item(title):
        return NewsItem(source="The Register", source_type="rss", title=title, summary="", url="https://x/1",
                        published=datetime(2026, 3, 5, tzinfo=timezone.utc))
    assert card_headline(item("AWS 'unable to restore access' to data centers hit by Iran strikes")) == \
        "Report by The Register, March 2026"
    assert card_headline(item("Saudi AI firm Humain is pouring billions into data centers. Will it pay off?")).startswith("Report by")
    assert card_headline(item("AWS says drones hit two of its datacenters in UAE")) == "AWS says drones hit two of its datacenters in UAE"


def test_a_country_clip_needs_the_country_in_the_line():
    """2026-11-30: a map of India behind the US export rules."""
    from pipeline.post.visual_assets import relevance
    assert relevance("export rules map", "map, india, digital, export") is None
    assert relevance("india data centre map", "map, india, digital") is not None


def test_cached_stock_from_older_footage_rules_is_picked_again():
    """2026-11-30: clips cached before the NEVER words came back in second drafts."""
    import inspect
    from pipeline.post import visual_assets
    src = inspect.getsource(visual_assets.build)
    assert 'meta.get("rules") != STOCK_RULES' in src and '"rules": STOCK_RULES' in src


def test_a_long_search_needs_two_shared_words():
    from pipeline.post.visual_assets import relevance
    # 2026-12-01 drafts: a DNA helix (tag "research") under a research-institute line
    assert relevance("modern research institute building", "dna, research, biology") is None
    assert relevance("modern research institute building", "building, research, modern") == 3
    assert relevance("data centre", "data, server") is None             # 2026-12-12: a two-word search needs both
    assert relevance("data centre", "data center, server") == 2         # British search, US-spelled tags


def test_pixabay_asks_for_film_even_when_animations_came_back(monkeypatch):
    from pipeline.post import visual_assets as va
    asked = []

    def fake(query, key, per_page, video_type, ident=""):
        asked.append(video_type)
        return [{"id": f"{video_type}_{n}"} for n in range(5)]
    monkeypatch.setattr(va, "_pixabay", fake)
    out = va.pixabay_search("people typing on a laptop", "k")
    assert asked == ["animation", "film"] and len(out) == 10


def test_a_gulf_place_in_the_search_must_be_in_the_tags():
    from pipeline.post.visual_assets import relevance
    assert relevance("Dubai financial district towers at dusk", "city, towers, dusk, skyline") is None
    assert relevance("Dubai financial district towers at dusk", "dubai, towers, dusk") is not None
    assert relevance("Kuwait City towers at sunset", "kuwait, city, sunset") is not None


def test_a_search_for_a_city_view_or_people_at_work_keeps_the_clips_it_asked_for():
    """2026-12-12 (W50 draft, measured with scripts/stock_diag.py): 15 of 59 stock shots became a plain backdrop.
    "Dubai skyline" kept 2 of 31 Dubai clips (the rest fell to "cityscape", "sky", "sea"); staff clips fell to "woman"."""
    from pipeline.post.visual_assets import relevance
    # real tag sets from the measurement
    assert relevance("Dubai skyline at dusk", "dubai, uae, city, desert, tourism, skyline, sand, arab, urban, cityscape") is not None
    assert relevance("Dubai skyline", "Dubai, United Arab Emirates, skyline, skyscraper, Burj Al Arab, cityscape, sea") is not None
    assert relevance("retail staff using a tablet in a shop", "woman, tablet, shop, retail, store") is not None
    assert relevance("small team working on laptops in a bright office", "office, team, people, laptop") is not None
    # only for the search that asks: a server search still drops people and city views
    assert relevance("rows of servers inside a data centre hall", "server, data, woman, rack") is None
    assert relevance("neural network animation", "network, cityscape, animation") is None
    # the rules that never give way still stand
    assert relevance("Dubai skyline", "ufo, alien, dubai, skyline, clouds") is None            # NEVER
    assert relevance("Dubai skyline at dusk", "city, skyline, sunset, cityscape") is None       # no Dubai tag
    assert relevance("telecommunications tower against a city skyline", "CN Tower, Toronto, Canada, tower, cityscape") is None   # another country
    assert relevance("retail staff using a tablet in a shop", "woman, portrait, fashion, shopping") is None   # not asked for
    assert relevance("office team meeting", "team, office, chart, people") is None              # unvetted figures


def test_green_as_a_colour_tag_no_longer_drops_a_clip_but_key_plates_still_do():
    """2026-12-12 (founder): "green" dropped 132 clips across 30 W50 searches; keyed() checks the pixels instead."""
    from pipeline.post.visual_assets import OFF_TOPIC, relevance
    assert relevance("AI processor on a circuit board close-up", "circuit board, processor, chip, green, technology") is not None
    assert "green" not in OFF_TOPIC
    for tag in ("greenscreen", "chroma", "chromakey", "keying"):     # a tagged key plate is still refused outright
        assert relevance("server room data center", f"server, data, center, {tag}") is None


def test_the_arabic_edition_shows_a_translated_headline_marked_as_a_translation(tmp_path):
    """Founder 2026-12-12: the Arabic edition's source cards were in English."""
    from datetime import datetime
    from pipeline.models import NewsItem
    from pipeline.post.visual_assets import source_html
    item = NewsItem(title="Meta launches Muse personal AI agent in the UAE", url="https://thenationalnews.com/x",
                    source="The National", source_type="rss", summary="", published=datetime(2026, 12, 10))
    page = source_html(item, 1280, 720, translated="ميتا تطلق وكيل الذكاء الاصطناعي الشخصي Muse في الإمارات", lang="ar")
    assert "ميتا تطلق وكيل" in page and "ترجمة" in page and "Meta launches" not in page
    assert "ترجمة" not in source_html(item, 1280, 720)                                    # English edition: as published
    q = NewsItem(title="Meta's Muse goes live: what can it do?", url="https://gulfnews.com/x", source="Gulf News",
                 source_type="rss", summary="", published=datetime(2026, 12, 10))
    assert "تقرير من Gulf News" in source_html(q, 1280, 720, translated="", lang="ar")     # a question headline is never shown


def test_a_two_word_search_needs_both_words_in_the_tags():
    """2026-12-12 (W50-en draft): each of these clips shared only the ambiguous word."""
    from pipeline.post.visual_assets import relevance
    assert relevance("retail tablet", "pills, tablet, medicine, capsule") is None
    assert relevance("shop staff", "music, staff, notes, melody") is None
    assert relevance("graphics card", "thank you, card, ending, text") is None
    assert relevance("cell tower", "dna, cell, biology, blood") is None
    assert relevance("cell tower", "cell tower, antenna, telecommunication") == 2
    assert relevance("data center", "data center, server, rack") == 2
    assert relevance("microchip", "microchip, processor") == 1          # one word: one is enough


def test_a_list_card_names_each_thing_in_order_and_reads_in_its_language():
    """Founder 2026-12-15: when the narration names several things (six layers, four reasons), all of them appear on
    one card, numbered in the order they are said."""
    from pipeline.post import visual_assets as va
    from pipeline.script_format import parse_shot
    assert parse_shot("Visual: list Four reasons | Security | Economy | Language | Rules") == (
        "visual", "list", "Four reasons | Security | Economy | Language | Rules")
    title, items = va.list_items("الطبقات | الشرايح | مراكز البيانات | الكلاود | الموديلات | البيانات | الناس | زيادة")
    assert title == "الطبقات" and len(items) == va.LIST_MAX and items[0] == "الشرايح"
    page = va.list_html(title, items, 1280, 720)
    assert 'dir="rtl"' in page and page.index("الشرايح") < page.index("الناس") and "زيادة" not in page
    assert 'dir="ltr"' in va.list_html("Four reasons", ["Security", "Economy"], 1280, 720)
    assert va.list_intro(6) > va.list_intro(2)


def test_a_list_card_counts_as_a_card_for_holding_and_the_shot_check():
    from pipeline.post import shot_gate, visuals
    assert "list" in visuals.CARDS and "list" in visuals.CHARTS and "list" in shot_gate.CARDS


def test_stock_search_uses_every_provider_with_a_key_in_order(monkeypatch):
    """Founder 2026-12-15: more real footage. Pixabay stays first; Pexels fills in where Pixabay has nothing."""
    from pipeline.post import visual_assets as va
    monkeypatch.setitem(va.PROVIDERS, "pixabay", ("PIXABAY_API_KEY", lambda q, k: [{"id": "pixabay_1"}]))
    monkeypatch.setitem(va.PROVIDERS, "pexels", ("PEXELS_API_KEY", lambda q, k: [{"id": "pexels_9"}]))
    monkeypatch.setenv("PIXABAY_API_KEY", "a")
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    name, search = va.stock_search({})
    assert name == "pixabay" and [h["id"] for h in search("x")] == ["pixabay_1"]
    monkeypatch.setenv("PEXELS_API_KEY", "b")
    name, search = va.stock_search({})
    assert name == "pixabay+pexels" and [h["id"] for h in search("x")] == ["pixabay_1", "pexels_9"]


def test_an_english_card_names_an_arabic_feed_in_english():
    """W53-en, 2027-01-01: the Saudi Press Agency's name was in Arabic on an English source card."""
    from datetime import datetime
    from pipeline.models import NewsItem
    from pipeline.post.visual_assets import source_html
    item = NewsItem(title="CST Issues AI Services Report", url="https://www.spa.gov.sa/en/N1", summary="",
                    source="وكالة الأنباء السعودية", source_type="rss", published=datetime(2026, 12, 28))
    en = source_html(item, 1280, 720)
    assert en.count("Saudi Press Agency") == 2 and "وكالة" not in en
    assert source_html(item, 1280, 720, lang="ar").count("وكالة الأنباء السعودية") == 2
