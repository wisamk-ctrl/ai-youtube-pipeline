"""Series playlists and the series line on uploaded episodes (founder 2026-12-17)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import series_playlists as sp  # noqa: E402

METAS = {"2026-s2e04-x": {"series_badge": "AI IN THE GULF · EP 4"}, "2026-s2e04-x-en": {"series_badge": "AI IN THE GULF · EP 4"},
         "2026-s2e05-y-en": {"series_badge": "ai in the gulf · ep 5"}, "2026-W50": {}}


def test_only_evergreen_episodes_on_the_channel_are_taken_in_episode_order():
    rel = [{"week": "2026-W50", "video_id": "w"}, {"week": "2026-s2e05-y-en", "video_id": "old", "status": "replaced"},
           {"week": "2026-s2e05-y-en", "video_id": "e5", "status": "waiting"}, {"week": "2026-s2e04-x-en", "video_id": "e4"},
           {"week": "2026-s2e04-x", "video_id": "a4"}, {"week": "2026-s2e04-x", "video_id": "a4"}, {"week": "2026-s2e04-x"}]
    got = sp.episodes(rel, METAS)
    assert [(e["video_id"], e["lang"], e["ep"]) for e in got] == [("a4", "ar", 4), ("e4", "en", 4), ("e5", "en", 5)]
    assert {e["series"] for e in got} == {"AI IN THE GULF"}


def test_the_series_line_goes_after_the_first_paragraph_once():
    desc = "Hook line.\n\nIn this episode:\n00:00 Start\n\n#AI"
    new = sp.with_series(desc, ["Part of X.", "Watch: link"], ["AI in the Gulf", "الذكاء"])
    assert new == "Hook line.\n\nPart of X.\nWatch: link\n\nIn this episode:\n00:00 Start\n\n#AI"
    assert sp.with_series('Hook.\n\nThis video is episode 4 of 7 in the series "AI in the Gulf".', ["x"], ["AI in the Gulf"]) is None
    assert sp.with_series(desc, [], ["AI in the Gulf"]) is None
    assert sp.with_series("x" * 4990, ["a long series line"], ["AI in the Gulf"]) is None     # YouTube's limit
    assert sp.with_series("Only a hook.", ["Part."], ["zz"]) == "Only a hook.\n\nPart."


def test_playlist_names_are_per_edition():
    info = {"name_en": "AI in the Gulf", "name_ar": "الذكاء الاصطناعي في الخليج", "about_en": "who builds", "about_ar": "من يبني",
            "episodes": 7}
    assert sp.playlist_title(info, "en") == "AI in the Gulf: the full series"
    assert sp.playlist_title(info, "ar") == "الذكاء الاصطناعي في الخليج: السلسلة كاملة"
    assert "7-part" in sp.playlist_about(info, "en") and "7 حلقات" in sp.playlist_about(info, "ar")
