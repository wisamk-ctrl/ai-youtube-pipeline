"""The series line in an evergreen episode's description (founder 2026-12-17)."""
from pathlib import Path

import yaml

from pipeline.publish import description as d

ROOT = Path(__file__).resolve().parent.parent
CFG = {"social": {"channel_url": "https://www.youtube.com/@AIThisWeekME/"}, "publish": {"series": {
    "AI IN THE GULF": {"name_en": "AI in the Gulf", "name_ar": "الذكاء الاصطناعي في الخليج",
                       "about_en": "who is building AI in the Gulf", "about_ar": "من يبني الذكاء الاصطناعي في الخليج",
                       "episodes": 7, "playlist_en": "", "playlist_ar": "https://youtube.com/playlist?list=PLar"}}}}


def test_the_series_line_follows_the_hook_and_points_to_the_channel():
    plan = {"cold_open_hook_en": "Hook.", "series_badge": "AI IN THE GULF · EP 6"}
    out = d.build_description(plan, [], CFG, lang="en").splitlines()
    assert out[0] == "Hook."                                    # the first line stays the episode's own
    assert 'This video is episode 6 of 7 in the series "AI in the Gulf": who is building AI in the Gulf.' in out
    assert ("Watch the whole series, including the episodes already out: "
            "https://www.youtube.com/@AIThisWeekME/playlists") in out


def test_arabic_uses_the_arabic_name_and_the_series_playlist_when_it_has_a_link():
    lines = d.series_lines({"series_badge": "ai in the gulf · ep 2"}, CFG, "ar")
    assert lines[0] == "هذا الفيديو هو الحلقة 2 من 7 من سلسلة «الذكاء الاصطناعي في الخليج»: من يبني الذكاء الاصطناعي في الخليج."
    assert lines[1].endswith("https://youtube.com/playlist?list=PLar")


def test_a_weekly_episode_or_an_unknown_series_gets_no_series_line():
    assert d.series_lines({}, CFG, "en") == []
    assert d.series_lines({"series_badge": "SOMETHING ELSE · EP 1"}, CFG, "en") == []
    assert d.series_lines({"series_badge": "AI IN THE GULF · EP 6"}, {"publish": {}}, "en") == []
    assert "series" not in d.build_description({"cold_open_hook_en": "Hook."}, [], CFG, lang="en")


def test_every_series_badge_in_the_reviewed_episodes_is_in_the_settings():
    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    known = cfg["publish"]["series"]
    badges = set()
    for f in (ROOT / "reviewed").glob("*/meta.yaml"):
        meta = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        if meta.get("series_badge"):
            badges.add(meta["series_badge"])
            lang = "en" if f.parent.name.endswith("-en") else "ar"
            assert d.series_lines(meta, cfg, lang), f.parent.name
    assert badges and {b.split("·")[0].strip() for b in badges} <= set(known)
    for name, info in known.items():
        eps = {int(b.split("EP")[1]) for b in badges if b.startswith(name)}
        assert max(eps) == info["episodes"], name
