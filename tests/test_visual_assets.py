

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
