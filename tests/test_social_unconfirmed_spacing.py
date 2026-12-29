"""Founder 2026-12-29, "time them so that they don't go out in one shot". On 28 Dec TikTok was slow to confirm one Short,
its record said `unconfirmed`, the gaps did not count it, and the next Short went out in the same minute."""
from datetime import datetime, timezone

import pytest

from pipeline.publish import social

NOW = datetime(2026, 12, 28, 13, 28, tzinfo=timezone.utc)
CFG = {"social": {"min_gap_hours": 20, "twin_gap_hours": 24, "per_platform": {
    "tiktok": {"hour_utc": 13, "until_hour_utc": 19, "min_gap_hours": 3, "own_spacing": True},
    "instagram": {"lead_lang": "ar", "lead_wait_hours": 12, "own_spacing": True, "min_gap_hours": 10}}}}


def _e(id_, p, due="2026-12-28T09:00:00Z", **post):
    return {"id": id_, "week": id_.split("#")[0], "lang": "ar" if "-ar#" in id_ else "en", "approved": True, "due": due,
            "file": "x.mp4", "title": "t", "posts": {p: {"status": "queued", **post}}}


def _slow(e, path):
    raise social.Unconfirmed("still sending after 120 s", "ref1", "buffer")


@pytest.mark.parametrize("platform", ["tiktok", "youtube", "instagram"])
def test_a_post_still_being_confirmed_holds_the_next_short(tmp_path, platform):
    q = [_e("2026-12-28-brk-one-ar#1", platform), _e("2026-12-28-brk-two-ar#1", platform, due="2026-12-28T08:00:00Z")]
    social.post_due(q, CFG, lambda e: tmp_path / "x.mp4", {platform: _slow}, now=NOW)
    assert [e["posts"][platform]["status"] for e in q] == ["unconfirmed", "queued"]


def test_english_waits_a_day_after_an_arabic_reel_still_being_confirmed():
    ar = _e("2026-12-27-brk-one-ar#1", "instagram", due="2026-12-27T01:00:00Z", status="unconfirmed", at="2026-12-28T02:00:00Z")
    en = _e("2026-12-27-brk-one-en#1", "instagram", due="2026-12-27T01:00:00Z")
    assert social.platform_rule(en, "instagram", [ar, en], NOW, CFG["social"])[0] == "wait"
