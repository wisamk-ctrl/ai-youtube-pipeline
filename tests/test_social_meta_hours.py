"""Founder 2026-12-30: "limit Instagram and Facebook to set hours too". An Arabic Short had gone out on Instagram at 02:26
and on Facebook at 04:42 Gulf. They now post 09:00-23:00 Gulf only (05:00-19:00 UTC), still two a day, 10 h apart.
LinkedIn has the same hours ("Yes, LinkedIn too", the same day)."""
from datetime import datetime, timedelta, timezone

import pytest
import yaml

from pipeline.publish import social

S = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))["social"]
META = ("instagram", "facebook")
SET_HOURS = (*META, "linkedin")


def _e(id_, due, p, **post):
    return {"id": id_, "week": id_.split("#")[0], "lang": "ar" if "-ar#" in id_ else "en", "approved": True, "due": due,
            "file": "x.mp4", "title": "t", "posts": {p: {"status": "queued", **post}}}


def _rule(e, p, *t, queue=()):
    return social.platform_rule(e, p, [e, *queue], datetime(2026, 12, *t, tzinfo=timezone.utc), S)


@pytest.mark.parametrize("p", SET_HOURS)
def test_posts_between_nine_and_twenty_three_gulf_only(p):
    e = _e("2026-12-29-brk-one-ar#1", "2026-12-29T20:00:00Z", p)
    for t in ((29, 22, 26), (30, 0, 42), (30, 4, 59), (30, 19, 0)):
        rule, why = _rule(e, p, *t)
        assert rule == "wait" and "between 5:00 and 19:00 UTC" in why, t
    for t in ((30, 5, 0), (30, 12, 0), (30, 18, 59)):
        assert _rule(e, p, *t) == ("", ""), t


@pytest.mark.parametrize("p", SET_HOURS)
def test_news_that_comes_in_during_the_day_goes_out_the_same_day(p):
    """TikTok's hour_utc moves a clip due after its first hour to the next day; here that would hold the news a day."""
    e = _e("2026-12-30-brk-one-ar#1", "2026-12-30T09:00:00Z", p)
    assert _rule(e, p, 30, 9, 26) == ("", "")


@pytest.mark.parametrize("p", META)
def test_two_reels_a_day_still_fit(p):
    queue = [_e(f"2026-12-29-brk-s{i}-ar#1", f"2026-12-29T0{i}:00:00Z", p) for i in range(6)]
    out, now = [], datetime(2026, 12, 30, 0, 30, tzinfo=timezone.utc)
    while now < datetime(2027, 1, 2, tzinfo=timezone.utc):
        social.post_due(queue, {"social": S}, lambda e: None, {p: lambda e, f: out.append(now) or {}}, now=now)
        now += timedelta(hours=1)
    assert [f"{t:%d %H}" for t in out] == ["30 05", "30 15", "31 05", "31 15", "01 05", "01 15"]


def test_the_other_platforms_keep_their_hours():
    pp = S["per_platform"]
    assert (pp["tiktok"]["hour_utc"], pp["tiktok"]["until_hour_utc"]) == (13, 19)
    assert not any("hours_utc" in (pp.get(p) or {}) for p in ("youtube", "tiktok"))


def test_linkedin_keeps_twenty_hours_when_a_night_post_waits_for_the_morning():
    """The shared gap counts from the first platform. YouTube at 01:27 Gulf and again at 21:27 is 20 h, but LinkedIn
    would have had the first at 09:27 and the second 12 h later."""
    def both(id_, due):
        e = _e(id_, due, "youtube")
        e["posts"]["linkedin"] = {"status": "queued"}
        return e
    queue = [both(f"2026-12-29-brk-s{i}-en#1", f"2026-12-29T0{i}:00:00Z") for i in range(4)]
    out, now = {"youtube": [], "linkedin": []}, datetime(2026, 12, 29, 21, 27, tzinfo=timezone.utc)
    while now < datetime(2027, 1, 4, tzinfo=timezone.utc):
        social.post_due(queue, {"social": S}, lambda e: None,
                        {p: lambda e, f, p=p: out[p].append(now) or {} for p in out}, now=now)
        now += timedelta(hours=1)
    assert len(out["linkedin"]) == 4 and all(5 <= t.hour < 19 for t in out["linkedin"])
    assert all(b - a >= timedelta(hours=20) for a, b in zip(out["linkedin"], out["linkedin"][1:]))
    assert out["youtube"][0].hour == 21                 # YouTube is not held to these hours
