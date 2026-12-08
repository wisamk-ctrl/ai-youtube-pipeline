"""Story choice (plan step 5, 2026-11-29): the same story is not drafted twice under another headline, an old
event is not "breaking", and the ranking judge reads the articles, not their first 500 characters."""
from datetime import datetime, timezone
from types import SimpleNamespace as NS

import yaml

from pipeline import breaking
from pipeline.ranking import judge
from pipeline.story_match import is_repeat

NOW = datetime(2026, 11, 28, 11, 20, tzinfo=timezone.utc)


def test_a_follow_up_headline_matches_the_short_already_drafted_on_the_story():
    """28 Nov: "Hackers breach one of US military's largest cloud computing platforms…" became the Short
    air-force-cloud-breach; ten hours later "Pentagon refuses to confirm reported hack of Air Force cloud system"
    became a second Short on the same story. The two headlines share one key word; the Short's own name shares two."""
    done = {"stories": {"a": {"at": "2026-11-28T01:32+00:00", "week": "2026-11-28-brk-air-force-cloud-breach-en",
                              "title": "Hackers breach one of US military’s largest cloud computing platforms, "
                                       "putting sensitive military data at risk"},
                        "b": {"at": "2026-11-27T09:00+00:00", "title": "A draft that failed, no week"},
                        "c": {"at": "2026-11-20T09:00+00:00", "week": "2026-11-20-brk-old-story-en", "title": "Old"}}}
    recent = breaking.recent_titles(done, NOW, 4)
    assert "air force cloud breach" in recent and "old story" not in recent
    assert is_repeat(["Pentagon refuses to confirm reported hack of Air Force cloud system"], recent)
    assert not is_repeat(["OpenAI countersues Apple over App Store terms"], recent)


def test_an_event_older_than_the_limit_is_not_breaking():
    assert breaking.stale("2026-11-15", NOW, 3) == 13            # the AWS outage Short of 24 Nov was 9 days old
    assert breaking.stale("2026-11-27", NOW, 3) is None and breaking.stale("2026-11-28", NOW, 3) is None
    assert breaking.stale("", NOW, 3) is None and breaking.stale("last Sunday", NOW, 3) is None
    assert breaking.stale("2026-12-25", NOW, 3) is None          # a date ahead of us is an announcement, not old news


class Client:
    def __init__(self, draft):
        self.draft, self.calls = draft, 0
        self.messages = NS(parse=self.parse)

    def parse(self, **kw):
        self.calls += 1
        return NS(stop_reason="end_turn", parsed_output=self.draft, usage=None)


def test_the_writer_is_asked_when_it_happened_and_an_old_story_gets_no_short():
    d = breaking.Draft(newsworthy=True, slug="aws-outage", title="AWS Outage Hits Logins", hook="AWS was down",
                       lines=[], question="Q?", linkedin="x", event_date="2026-11-15")
    c = Client(d)
    assert breaking.make([], {"scripting": {"model": "m"}, "breaking": {"max_event_age_days": 3}}, c, [], now=NOW) is None
    assert c.calls == 1                                           # no second try: rewriting does not make it newer
    assert "event_date" in breaking.Draft.model_fields and breaking.Draft.model_fields["event_date"].default == ""


def test_the_judge_reads_the_whole_article():
    body = ("lead " * 150) + "THE REGIONAL DETAIL IS IN PARAGRAPH SIX " + ("tail " * 100)
    story = {"id": "s1", "outlet_count": 1, "tiers": ["A"], "published": "2026-11-28T00:00", "repeat": False,
             "items": [{"source": "Reuters", "published": "2026-11-28T00:00", "title": "T", "summary": body}]}
    assert "PARAGRAPH SIX" not in judge._block([story], body=500)
    assert "PARAGRAPH SIX" in judge._block([story], body=2500) and "PARAGRAPH SIX" in judge._block([story])
    cfg = yaml.safe_load((breaking.ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    assert cfg["ranking"]["body_chars"] == 2500 and cfg["ranking"]["model"] == "claude-sonnet-5-5"
    assert cfg["pricing"][cfg["ranking"]["model"]]["input"] is not None


def test_two_breaking_shorts_a_day_with_one_more_for_a_big_story():
    cfg = yaml.safe_load((breaking.ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    assert (cfg["breaking"]["max_per_day"], cfg["breaking"]["big_story_extra"]) == (1, 1)
    assert cfg["breaking"]["max_event_age_days"] == 3
