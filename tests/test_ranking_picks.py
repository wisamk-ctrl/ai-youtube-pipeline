"""The founder's own candidates reach the week's Ranking list whatever their score (founder 2026-12-31)."""
import json
from datetime import datetime, timedelta, timezone

import pytest
import yaml

import run_pipeline
from pipeline.config import load_settings
from pipeline.ingestion.publishers import load_publishers
from pipeline.models import NewsItem
from pipeline.ranking import picks, rank
from pipeline.ranking.cluster import cluster

NOW = datetime(2027, 1, 1, 6, tzinfo=timezone.utc)
WEEK = "2026-W53"


def _item(n, **kw):
    return NewsItem(**{"source": "Reuters", "source_type": "rss", "title": f"Vendor{n} ships Product{n} for enterprise AI",
                       "summary": "enterprise adoption of AI agents", "url": f"https://reuters.com/{n}",
                       "published": NOW - timedelta(hours=9), "score": 9.0, **kw})


@pytest.fixture
def pick(tmp_path):
    p = tmp_path / "picks.yaml"
    p.write_text(yaml.safe_dump({"w": [{"title": "Our own line", "items": [
        {"source": "Semafor", "title": "Quiet Gulf story on chips", "url": "https://semafor.com/x", "summary": "The text.",
         "published": "2026-12-28T12:00:00+00:00", "region": "gulf"}]}]}))
    return p


def test_a_pick_joins_a_full_list_and_the_other_stories_stay(pick):
    cfg = load_settings()
    stories = cluster([_item(n) for n in range(40)], cfg)
    out = picks.add_picks(stories, "w", cfg, path=pick)
    assert [s["id"] for s in out[:-1]] == [s["id"] for s in stories]
    mine = out[-1]
    assert mine["title"] == "Our own line" and mine["founder_pick"] and mine["verified"] and mine["id"].startswith("s")
    assert mine["items"][0]["summary"] == "The text." and "_items" not in mine
    assert picks.add_picks(stories, "another week", cfg, path=pick) == stories


def test_a_pick_already_on_the_list_is_not_listed_twice(pick):
    cfg = load_settings()
    stories = cluster([_item(1), _item(2, source="Semafor", title="Quiet Gulf story on chips", url="https://semafor.com/x")], cfg)
    out = picks.add_picks(stories, "w", cfg, path=pick)
    assert len(out) == len(stories) == 2
    mine = next(s for s in out if s.get("founder_pick"))
    assert [i["url"] for i in mine["items"]] == ["https://semafor.com/x"] and mine["title"] == "Our own line"


def test_the_ranking_shows_the_founders_pick(pick, tmp_path, monkeypatch):
    """The real phase, with the keyword judge: the pick is in the saved ranking and marked in the report."""
    monkeypatch.setattr(picks, "PICKS", pick)
    monkeypatch.setattr(picks.add_picks, "__defaults__", (None, pick))
    monkeypatch.setattr(rank, "DIR", tmp_path / "ranking")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    from pipeline.ingestion import covered
    monkeypatch.setattr(covered, "recent", lambda *a, **k: [])
    out = tmp_path / "w"
    out.mkdir()
    (out / "pool.json").write_text(json.dumps([_item(n).to_dict() for n in range(30)]))
    run_pipeline.phase_rank(load_settings(), out)
    assert any(s.get("founder_pick") for s in rank.load("w")["stories"])
    assert "Our own line" in (out / "ranking.md").read_text() and "**your pick**" in (out / "ranking.md").read_text()


def test_the_g42_deadline_is_a_candidate_for_3_january():
    cfg = load_settings()
    mine = next(s for s in picks.add_picks([], WEEK, cfg) if "G42" in s["title"])
    assert "6 April 2027" in mine["title"] and mine["verified"] and "gulf" in mine["regions"]
    assert mine["items"][0]["source"] == "US Bureau of Industry and Security"
    assert "shall automatically expire on April 6, 2027" in mine["items"][0]["summary"]
    assert load_publishers().tier(NewsItem.from_dict(mine["items"][0])) == "A"
    assert not mine["advice_bait"] and not mine["routine_release"]


def test_the_difc_rules_are_a_candidate_of_their_own_with_text_to_write_from():
    cfg = load_settings()
    both = picks.add_picks([], WEEK, cfg)
    assert len(both) == len({s["id"] for s in both}) == 2
    mine = next(s for s in both if "DIFC" in s["title"])
    assert mine["verified"] and "gulf" in mine["regions"] and not mine["advice_bait"] and not mine["routine_release"]
    text = " ".join(i["summary"] for i in mine["items"])
    assert "Regulation 11" in text and "1 January 2028" in text and "22 December 2026" in text and "cookie" not in text.lower()
