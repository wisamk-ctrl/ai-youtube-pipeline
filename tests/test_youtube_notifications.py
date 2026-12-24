"""Founder 2026-12-24: subscribers got no alerts. Shorts send none, and YouTube gets at most 3 uploads in any 24 h."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from pipeline.config import load_settings
from pipeline.publish import social
from pipeline.publish import youtube_upload as yu

NOW = datetime(2026, 12, 24, 9, 23, tzinfo=timezone.utc)
S = {"min_gap_hours": 0, "twin_gap_hours": 0, "per_platform": {"youtube": {"max_per_24h": 3}}}


def _z(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _e(id_, at=None, status="posted"):
    r = {"status": status, "at": _z(at)} if at else {"status": "queued"}
    return {"id": id_, "week": id_.split("#")[0], "lang": "en", "due": "2026-12-24T07:00:00Z", "approved": True,
            "posts": {"youtube": r}, "captions": {"youtube": "x"}}


@pytest.fixture
def releases(tmp_path, monkeypatch):
    f = tmp_path / "releases.json"
    monkeypatch.setattr(social, "RELEASES", f)
    return lambda *rows: f.write_text(json.dumps(list(rows)), encoding="utf-8")


def _waiting(h):
    return {"status": "waiting", "release_at": _z(NOW + timedelta(hours=h))}


def _rule(queue, now=NOW):
    return social.platform_rule(queue[0], "youtube", queue, now, S)[0]


def test_two_episodes_to_come_leave_room_for_one_short(releases):
    releases(_waiting(4), _waiting(5))
    assert _rule([_e("new#1")]) == ""
    assert _rule([_e("new#1"), _e("old#1", NOW - timedelta(hours=2))]) == "wait"


def test_uploads_more_than_a_day_apart_do_not_add_up(releases):
    releases(_waiting(4), _waiting(5))     # the old Short is 20 h back: over 24 h from the second episode, not the first
    assert _rule([_e("new#1"), _e("old#1", NOW - timedelta(hours=20))]) == ""
    assert _rule([_e("new#1"), _e("old#1", NOW - timedelta(hours=18))]) == "wait"


def test_past_episodes_and_unsure_posts_count_and_the_short_goes_later(releases):
    releases({"status": "public", "at": _z(NOW - timedelta(hours=3))}, {"status": "replaced", "release_at": _z(NOW)})
    queue = [_e("new#1"), _e("a#1", NOW - timedelta(hours=5)), _e("b#1", NOW - timedelta(hours=1), "unconfirmed")]
    assert _rule(queue) == "wait"
    assert _rule(queue, NOW + timedelta(hours=20)) == ""


def test_a_late_episode_still_counts(releases):
    releases(_waiting(-1), _waiting(-2))
    assert _rule([_e("new#1"), _e("old#1", NOW - timedelta(hours=2))]) == "wait"


def test_a_held_short_still_goes_to_the_other_platforms(releases):
    releases(_waiting(4), _waiting(5), _waiting(6))
    e = _e("new#1")
    e["posts"]["instagram"] = {"status": "queued"}
    ok = lambda _e, _p: {"url": "u"}  # noqa: E731
    social.post_due([e], {"social": S}, lambda _e: Path("s.mp4"), {"youtube": ok, "instagram": ok}, now=NOW)
    assert e["posts"]["youtube"]["status"] == "queued" and "3 uploads" in e["posts"]["youtube"]["note"]
    assert e["posts"]["instagram"]["status"] == "posted"


class _YT:
    def videos(self):
        return self

    def insert(self, **kw):
        self.kw = kw
        return self

    def next_chunk(self):
        return None, {"id": "v"}


@pytest.fixture
def yt(monkeypatch):
    monkeypatch.setattr(yu, "_media", lambda *a, **k: None)
    return _YT()


def test_an_episode_alerts_subscribers(yt):
    yu._insert(yt, {"snippet": {}, "status": {}}, Path("x.mp4"))
    assert "notifySubscribers" not in yt.kw      # YouTube's default is to alert


def test_a_queued_short_does_not(yt, monkeypatch):
    from pipeline import google_auth
    from pipeline.publish import playlists
    monkeypatch.setattr(google_auth, "client", lambda *_a, **_k: yt)
    monkeypatch.setattr(yu, "set_short_cover", lambda *a, **k: "")
    monkeypatch.setattr(playlists, "place", lambda *a, **k: [])
    monkeypatch.setattr(social, "ask_first", lambda *a, **k: "")
    cfg = load_settings()
    assert cfg["social"]["per_platform"]["youtube"]["max_per_24h"] == 3
    social.youtube_poster(cfg)({**_e("x#1"), "title": "T", "file": "x.mp4"}, Path("x.mp4"))
    assert yt.kw["notifySubscribers"] is False
