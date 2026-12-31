"""The two-week Instagram test (reach review and founder's yes, 2026-12-31): full-screen cut, English only for Gulf stories."""
from datetime import datetime, timezone
from pathlib import Path

import yaml

from pipeline.publish import social

CFG = yaml.safe_load(Path("config/settings.yaml").read_text(encoding="utf-8"))
S = CFG["social"]
NOW = datetime(2027, 1, 5, 9, 0, tzinfo=timezone.utc)


def _clip(title, lang="en", **kw):
    return {"id": f"2027-01-03-brk-x-{lang}#1", "week": "w", "lang": lang, "title": title, "due": "2027-01-03T06:00:00Z",
            "approved": True, "file": "usual.mp4", "url": "https://r/usual.mp4", "tiktok_file": "full.mp4", "tiktok_url": "https://r/full.mp4",
            "tiktok_variant": "D", "captions": {"instagram": "x", "facebook": "x"},
            "posts": {"instagram": {"status": "queued"}, "facebook": {"status": "queued"}}, **kw}


def test_english_goes_to_instagram_only_for_gulf_stories_and_only_during_the_test():
    rule = lambda e, p="instagram", now=NOW: social.platform_rule(e, p, [e], now, S)[0]
    assert rule(_clip("Oracle to Buy OpenAI's AI Chips")) == "skip"
    assert rule(_clip("A Woman Sues OpenAI")) == "skip"                       # "Oman" inside a word is not Oman
    assert rule(_clip("Iran Threatens Gulf AI Sites")) == ""
    assert rule(_clip("Abu Dhabi's TAMM Gets GovIQ")) == ""
    assert rule(_clip("أوراكل ستشتري رقائق", lang="ar")) == ""
    assert rule(_clip("Anthropic Cuts SpaceX Off Claude", keep_on=["instagram"])) == ""
    assert rule(_clip("Oracle to Buy OpenAI's AI Chips"), "facebook") == ""   # Facebook is not part of the test
    assert rule(_clip("Oracle to Buy OpenAI's AI Chips"), now=datetime(2027, 1, 15, 9, 0, tzinfo=timezone.utc)) == ""


def test_instagram_gets_the_full_screen_cut_and_facebook_the_usual_file():
    e, sent = _clip("Iran Threatens Gulf AI Sites"), {}
    posters = {p: (lambda p: lambda x, local: sent.update({p: x["url"]}) or {"url": "u"})(p) for p in ("instagram", "facebook")}
    social.post_due([e], CFG, lambda x: Path("x"), posters, now=NOW)
    assert sent == {"instagram": "https://r/full.mp4", "facebook": "https://r/usual.mp4"}
    assert e["posts"]["instagram"]["status"] == "posted" and e["posts"]["instagram"]["cut"] == "D"
    assert "cut" not in e["posts"]["facebook"] and e["url"] == "https://r/usual.mp4"      # the clip itself is unchanged


def test_a_clip_without_a_full_screen_cut_posts_its_usual_file():
    e = _clip("Iran Threatens Gulf AI Sites")
    del e["tiktok_url"]
    assert social.for_platform(e, "instagram", S) is e


def test_facebook_keeps_every_rule_it_had():
    fb, ig = S["per_platform"]["facebook"], S["per_platform"]["instagram"]
    assert fb == {"lead_lang": "ar", "lead_wait_hours": 12, "own_spacing": True, "min_gap_hours": 10, "hours_utc": [5, 19]}
    assert all(ig[k] == v for k, v in fb.items())
