"""The weekly YouTube community poll kit (founder 2026-12-07)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.publish import community  # noqa: E402


def test_a_headline_becomes_a_short_option():
    assert community.short("Groq names ex-Google Cloud executive Sachin Gupta CEO") == \
        "Groq names ex-Google Cloud executive Sachin Gupta CEO"
    long = community.short("Exclusive-Chinese AI firms halt IPO plans after Shanghai party chief's downfall, sources say")
    assert len(long) <= community.OPTION_CHARS and long.endswith("…") and not long.startswith("Exclusive")
    assert community.short("Big news - Reuters") == "Big news"


def test_the_kit_has_the_question_options_sources_and_steps():
    stories = [{"title": f"Story {i} long title", "option": f"Story {i}", "outlets": 10 - i,
                "links": [f"https://x/{i}"]} for i in range(1, 5)]
    body = community.kit(stories, "2026-12-10")
    assert community.QUESTION_EN in body and community.QUESTION_AR in body
    assert "1. Story 1\n2. Story 2" in body and "https://x/4" in body and "Create (+)" in body


def test_no_big_story_means_no_poll():
    assert "no poll suggested" in community.kit([], "2026-12-10")


def test_the_biggest_regional_story_gets_a_seat(monkeypatch):
    from datetime import datetime, timezone
    from types import SimpleNamespace as NS
    from pipeline.ingestion import news_watch as nw

    def item(i, src, region="", regional=0.0):
        return NS(id=f"{i}{src}", title=f"Story {i} on AI", source=src, url=f"https://x/{i}", score=1.0,
                  region=region, score_breakdown={"regional": regional})
    items = [item(i, s) for i in range(1, 5) for s in "abcdef"[:7 - i]] + [item(9, "a", "gulf", 4.0)]
    items[-1].title = "Story 9: UAE launches AI agents"
    for i in items[:-1]:
        i.region = "gulf"                 # a Gulf outlet on a global story is not a regional story
    monkeypatch.setattr(nw, "load", lambda: {"items": {i.id: {"flagged": True} for i in items}})
    monkeypatch.setattr(nw, "kept_items", lambda since: items)
    monkeypatch.setattr(nw, "clusters", lambda its: [[i for i in its if i.title == t] for t in
                                                     dict.fromkeys(i.title for i in its)])
    assert not community.AI.search("US military says F-16 went down in the Mideast")
    assert community.REGION.search("Saudi Arabia's HUMAIN") and not community.REGION.search("Groq names a CEO")
    got = community.candidates(datetime(2026, 12, 10, tzinfo=timezone.utc))
    assert [s["option"] for s in got] == ["Story 1 on AI", "Story 2 on AI", "Story 3 on AI",
                                            "Story 9: UAE launches AI agents"]
