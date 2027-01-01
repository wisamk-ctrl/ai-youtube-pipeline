"""The YouTube Shorts test (reach review and founder's yes, 2027-01-01): full-screen cut, the fact as title, fresh news only."""
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import yaml

from pipeline import breaking
from pipeline.publish import social

CFG = yaml.safe_load(Path("config/settings.yaml").read_text(encoding="utf-8"))
S = CFG["social"]
NOW = datetime(2027, 1, 5, 9, 0, tzinfo=timezone.utc)


def _clip(day="2027-01-04", **kw):
    return {"id": f"{day}-brk-x-en#1", "week": "w", "lang": "en", "title": "Meta AI Chief Says He's Sorry", "due": f"{day}T06:00:00Z",
            "hook": "Meta's AI chief called humans stupid", "approved": True, "file": "usual.mp4", "url": "https://r/usual.mp4",
            "tiktok_file": "full.mp4", "tiktok_url": "https://r/full.mp4", "tiktok_variant": "D",
            "captions": {"youtube": "x", "linkedin": "x"}, "posts": {"youtube": {"status": "queued"}}, **kw}


def test_the_title_is_the_fact_and_falls_back_to_the_headline():
    assert social.youtube_title(_clip(), S) == "Meta's AI chief called humans stupid #Shorts"
    assert social.youtube_title(_clip(hook=""), S) == "Meta AI Chief Says He's Sorry #Shorts"
    assert social.youtube_title(_clip(), {}) == "Meta AI Chief Says He's Sorry #Shorts"


def test_youtube_uploads_the_full_screen_file_itself():
    e, sent, asked = _clip(), {}, []
    fetch = lambda x: asked.append(x["file"]) or Path(x["file"])
    social.post_due([e], CFG, fetch, {"youtube": lambda x, local: sent.update(file=str(local)) or {"url": "u"}}, now=NOW)
    assert sent == {"file": "full.mp4"} and asked[-1] == "full.mp4"
    assert e["posts"]["youtube"]["status"] == "posted" and e["posts"]["youtube"]["cut"] == "D"


def test_news_older_than_three_days_is_not_uploaded():
    rule = lambda e: social.platform_rule(e, "youtube", [e], NOW, S)[0]
    assert rule(_clip("2027-01-01")) == "skip" and rule(_clip("2027-01-02")) == ""
    weekly = {**_clip("2027-01-01"), "id": "2026-W50#1"}
    assert rule(weekly) == ""                                   # only news goes stale
    assert social.platform_rule(_clip("2027-01-01"), "linkedin", [], NOW, S)[0] != "skip"


def test_the_opening_line_is_fact_checked_too():
    seen = []

    class Client:
        messages = SimpleNamespace(parse=lambda **kw: seen.append(kw) or SimpleNamespace(
            parsed_output=breaking.Verdict(unsupported=[0]), usage=None))
    d = breaking.Draft.model_construct(hook="Meta's AI chief called humans stupid", lines=[])
    assert breaking.verdict(d, [], "m", Client()).unsupported == [0]
    assert "0. [the title; any of the articles] Meta's AI chief called humans stupid" in seen[0]["messages"][0]["content"]
    assert "Line 0 is the title" in seen[0]["system"]
