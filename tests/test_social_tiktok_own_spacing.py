"""Founder 2026-12-25: TikTok keeps its own rhythm (17:00-23:00 Dubai, 3 h apart, so at most two a day) and no longer
waits for the 20 h gap the other platforms share. The Arabic version still goes out a day after the English one."""
from datetime import datetime, timezone

import yaml

from pipeline.publish import social

TT = {"hour_utc": 13, "until_hour_utc": 19, "min_gap_hours": 3, "own_spacing": True}
CFG = {"publish": {}, "social": {"min_gap_hours": 20, "twin_gap_hours": 24, "per_platform": {"tiktok": TT}}}
ALL = ("instagram", "tiktok")


def _e(id_, due, at=None, **kw):
    posts = {p: ({"status": "posted", "at": at[p]} if (at or {}).get(p) else {"status": "queued"}) for p in ALL}
    return {"id": id_, "week": id_.split("#")[0], "lang": "ar" if "-ar#" in id_ else "en", "due": due,
            "approved": True, "title": id_, "posts": posts, "captions": {p: "x" for p in ALL}, **kw}


def _run(queue, *t, cfg=CFG):
    sent = []
    posters = {p: (lambda p: lambda e, local: sent.append((e["id"], p)) or {})(p) for p in ALL}
    social.post_due(queue, cfg, lambda e: None, posters, now=datetime(2026, 12, *t, tzinfo=timezone.utc))
    return sent


def test_english_at_17_then_yesterdays_arabic_at_20_dubai():
    day1 = {"instagram": "2026-12-25T06:34:00Z", "tiktok": "2026-12-25T13:23:00Z"}
    queue = [_e("2026-12-25-brk-a-en#1", "2026-12-25T01:00:00Z", at=day1),
             _e("2026-12-25-brk-a-ar#1", "2026-12-25T02:00:00Z"),
             _e("2026-12-26-brk-b-en#1", "2026-12-26T05:00:00Z", at={"instagram": "2026-12-26T06:00:00Z"})]
    assert _run(queue, 26, 13, 23) == [("2026-12-26-brk-b-en#1", "tiktok")]
    assert _run(queue, 26, 14, 23) == []
    assert _run(queue, 26, 16, 24) == [("2026-12-25-brk-a-ar#1", "tiktok")]     # Instagram still holds it


def test_the_other_platforms_keep_their_20_hours_after_a_tiktok_only_post():
    queue = [_e("2026-12-26-brk-b-en#1", "2026-12-26T05:00:00Z", at={"instagram": "2026-12-26T06:00:00Z",
                                                                    "tiktok": "2026-12-26T13:23:00Z"}),
             _e("2026-12-25-brk-a-ar#1", "2026-12-25T02:00:00Z", at={"tiktok": "2026-12-26T16:24:00Z"})]
    assert _run(queue, 26, 17, 23) == []                                          # out on TikTok is not "out" here
    assert _run(queue, 27, 2, 23) == [("2026-12-25-brk-a-ar#1", "instagram")]


def test_a_tiktok_post_does_not_hold_the_other_platforms():
    queue = [_e("2026-W51#1", "2026-12-24T15:00:00Z", at={"tiktok": "2026-12-25T13:23:00Z"}),
             _e("2026-12-25-brk-c-en#1", "2026-12-25T14:00:00Z")]
    assert ("2026-12-25-brk-c-en#1", "instagram") in _run(queue, 25, 14, 23)


def test_tiktok_never_posts_outside_its_evening_window():
    queue = [_e("2026-W51#1", "2026-12-24T15:00:00Z", at={"instagram": "2026-12-24T15:23:00Z"})]
    for t in ((25, 2, 23), (25, 12, 59), (25, 19, 0), (25, 23, 23)):
        assert _run(queue, *t) == []
    assert _run(queue, 25, 18, 59) == [("2026-W51#1", "tiktok")]


def test_the_arabic_version_waits_a_day_on_tiktok_too():
    queue = [_e("2026-12-25-brk-a-en#1", "2026-12-25T01:00:00Z", at={"instagram": "2026-12-25T06:34:00Z",
                                                                    "tiktok": "2026-12-25T13:23:00Z"}),
             _e("2026-12-25-brk-a-ar#1", "2026-12-25T02:00:00Z")]
    assert _run(queue, 25, 17, 23) == []


def test_an_unapproved_arabic_version_never_goes_out():
    queue = [_e("2026-12-25-brk-a-ar#1", "2026-12-24T02:00:00Z", approved=False)]
    assert _run(queue, 26, 16, 23) == []


def test_without_own_spacing_nothing_changes():
    cfg = {"publish": {}, "social": {"min_gap_hours": 20, "per_platform": {"tiktok": {"hour_utc": 13, "min_gap_hours": 20}}}}
    queue = [_e("2026-12-26-brk-b-en#1", "2026-12-26T05:00:00Z", at={"instagram": "2026-12-26T06:00:00Z"}),
             _e("2026-W51#1", "2026-12-24T15:00:00Z")]
    queue[0]["posts"].pop("tiktok")
    assert _run(queue, 26, 16, 23, cfg=cfg) == []


def test_the_live_settings_hold_the_founders_rule():
    tt = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))["social"]["per_platform"]["tiktok"]
    assert (tt["hour_utc"], tt["until_hour_utc"], tt["min_gap_hours"], tt["own_spacing"]) == (13, 19, 3, True)
