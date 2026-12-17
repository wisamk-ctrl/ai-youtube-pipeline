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


class _Call:
    def __init__(self, fn):
        self.fn = fn

    def execute(self):
        return self.fn()


class FakeYT:
    """Playlists and their items in memory; records every insert."""
    def __init__(self, lists=None, items=None):
        self.lists, self.items, self.inserted, self.made = dict(lists or {}), {k: list(v) for k, v in (items or {}).items()}, [], []

    def playlists(self):
        yt = self

        class P:
            def list(self, **kw):
                return _Call(lambda: {"items": [{"id": i, "snippet": {"title": t}} for t, i in yt.lists.items()]})

            def insert(self, part, body):
                def go():
                    pid = f"PL{len(yt.lists)}"
                    yt.lists[body["snippet"]["title"]] = pid
                    yt.made.append(body)
                    return {"id": pid}
                return _Call(go)
        return P()

    def playlistItems(self):
        yt = self

        class I:
            def list(self, part, playlistId, maxResults=50, pageToken=None, videoId=None):
                got = [v for v in yt.items.get(playlistId, []) if videoId in (None, v)]
                return _Call(lambda: {"items": [{"id": v, "contentDetails": {"videoId": v}} for v in got]})

            def insert(self, part, body):
                def go():
                    sn = body["snippet"]
                    yt.items.setdefault(sn["playlistId"], []).insert(sn["position"], sn["resourceId"]["videoId"])
                    yt.inserted.append((sn["playlistId"], sn["position"], sn["resourceId"]["videoId"]))
                    return {}
                return _Call(go)
        return I()


def _root(tmp_path):
    import json
    for week, ep in (("2026-s2e04-a-en", 4), ("2026-s2e05-b-en", 5), ("2026-s2e02-c-en", 2), ("2026-s2e06-d", 6)):
        d = tmp_path / "reviewed" / week
        d.mkdir(parents=True)
        (d / "meta.yaml").write_text(f'series_badge: "AI IN THE GULF · EP {ep}"\n', encoding="utf-8")
    (tmp_path / "reviewed" / "2026-W50").mkdir()
    (tmp_path / "reviewed" / "2026-W50" / "meta.yaml").write_text("episode_title_en: x\n", encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "releases.json").write_text(json.dumps([
        {"week": "2026-s2e04-a-en", "video_id": "v4"}, {"week": "2026-s2e05-b-en", "video_id": "v5"},
        {"week": "2026-s2e02-c-en", "video_id": "v2"}]), encoding="utf-8")
    return tmp_path


SERIES_CFG = {"publish": {"series": {"AI IN THE GULF": {"name_en": "AI in the Gulf", "name_ar": "الذكاء الاصطناعي في الخليج",
                                                         "about_en": "a", "about_ar": "ب", "episodes": 7}}}}


def test_a_released_evergreen_episode_takes_its_place_in_episode_order(tmp_path):
    from pipeline.publish import playlists as pl
    root = _root(tmp_path)
    yt = FakeYT({"AI in the Gulf: the full series": "PLen"}, {"PLen": ["v4", "v5"]})
    assert pl.place_series(yt, "v2", "2026-s2e02-c-en", SERIES_CFG, root=root) == "AI in the Gulf: the full series"
    assert yt.items["PLen"] == ["v2", "v4", "v5"]                 # released third, but it is episode 2
    assert pl.place_series(yt, "v2", "2026-s2e02-c-en", SERIES_CFG, root=root) and len(yt.inserted) == 1   # once only


def test_the_arabic_edition_gets_its_own_playlist_made_on_first_use(tmp_path):
    from pipeline.publish import playlists as pl
    yt = FakeYT()
    title = pl.place_series(yt, "a6", "2026-s2e06-d", SERIES_CFG, root=_root(tmp_path))
    assert title == "الذكاء الاصطناعي في الخليج: السلسلة كاملة" and yt.made[0]["status"] == {"privacyStatus": "public"}
    assert yt.inserted == [("PL0", 0, "a6")]


def test_a_weekly_episode_or_an_unknown_series_touches_nothing(tmp_path):
    from pipeline.publish import playlists as pl
    yt, root = FakeYT(), _root(tmp_path)
    assert pl.place_series(yt, "w", "2026-W50", SERIES_CFG, root=root) == ""
    assert pl.place_series(yt, "x", "2026-s2e04-a-en", {"publish": {}}, root=root) == ""
    assert pl.place_series(yt, "y", "no-such-week", SERIES_CFG, root=root) == ""
    assert not yt.inserted and not yt.made


def test_the_release_puts_an_evergreen_episode_in_its_series_playlist():
    src = (ROOT / "scripts" / "release.py").read_text(encoding="utf-8")
    assert 'playlists.place_series(yt, e["video_id"], e.get("week", ""), cfg)' in src
