"""The second look (pipeline/scripting/second_look.py): a sceptical model re-reads every sourced claim and must
copy the passage that supports it; code confirms the passage is really in the cited article."""
from datetime import datetime, timezone
from types import SimpleNamespace as NS

from pipeline.models import NewsItem
from pipeline.scripting import second_look as sl
from pipeline.scripting import source_map as sm


def item(i, title, body, source="Reuters"):
    return NewsItem(source=source, source_type="rss", title=title, summary=body, url=f"https://x/{i}",
                    published=datetime(2026, 11, 28, tzinfo=timezone.utc))


ITEMS = [item("a1", "Mira launches in March", "The UAE said its AI assistant Mira will launch for government "
                                              "services in March 2027, covering half of all services."),
         item("b2", "Chips", "The firm plans to buy 12 used NVIDIA chips, a spokesperson said.")]
A1, B2 = ITEMS[0].id, ITEMS[1].id
CLAIMS = [(1, "Mira launches in March 2027.", [A1]), (2, "Mira already serves every government service.", [A1]),
          (3, "The firm bought 12 chips.", [B2]), (4, "Mira covers half of services.", [A1])]


class Client:
    def __init__(self, replies, stop="end_turn"):
        self.replies, self.stop, self.calls = list(replies), stop, []
        self.messages = NS(parse=self.parse)

    def parse(self, **kw):
        self.calls.append(kw)
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return NS(stop_reason=self.stop, parsed_output=sl.Checks(claims=r), usage=None)


def C(n, verdict, quote="", item_id=None, why="w"):
    return sl.Check(n=n, verdict=verdict, item_id=item_id or A1, quote=quote, why=why)


GOOD = [C(1, "supported", "will launch for government services in March 2027"),
        C(2, "contradicted", "covering half of all services", why="the article says half, not every"),
        C(3, "overstated", "plans to buy 12 used NVIDIA chips", B2, "a plan, stated as done"),
        C(4, "supported", "covering   HALF of all services.")]          # spacing and case differ: still the passage


def test_a_claim_passes_only_with_a_passage_that_is_really_in_its_article():
    c = Client([GOOD])
    res = sl.look(CLAIMS, ITEMS, "opus", c)
    assert res.ran and res.checked == 4 and sorted(res.failed) == [2, 3]
    assert res.failed[2] == ("contradicted", "the article says half, not every")
    assert res.failed[3][0] == "overstated"
    kw = c.calls[0]
    assert kw["model"] == "opus" and kw["output_config"] == {"effort": "high"}
    assert "unless you can copy" in kw["system"]
    blocks = kw["messages"][0]["content"]
    # one call only: the sources are not marked for the cache, nobody would read it (2026-12-11)
    assert "cache_control" not in blocks[0] and "March 2027" in blocks[0]["text"]
    assert f"2. [cites {A1}] Mira already serves" in blocks[1]["text"]


def test_a_made_up_or_misplaced_quote_fails_the_claim_in_code():
    res = sl.look(CLAIMS[:2], ITEMS, "opus", Client([[C(1, "supported", "launches worldwide next week"),
                                                        C(2, "supported", "plans to buy 12 used NVIDIA chips")]]))
    assert res.failed[1][0] == "unsupported" and "not in the cited article" in res.failed[1][1]
    assert res.failed[2][0] == "unsupported"           # the passage exists, but in an article the claim does not cite
    res = sl.look(CLAIMS[:1], ITEMS, "opus", Client([[C(1, "supported", "March")]]))
    assert 1 in res.failed and "too short" in res.failed[1][1]


def test_a_claim_nobody_answered_for_is_not_passed_and_an_outage_is_said():
    res = sl.look(CLAIMS, ITEMS, "opus", Client([GOOD[:1], GOOD[3:]]), batch=2)
    assert res.checked == 2 and res.unchecked == [2, 3] and res.failed == {}
    assert "2 claim(s) not re-read" in res.line()
    res = sl.look(CLAIMS, ITEMS, "opus", Client([RuntimeError("529 overloaded")]))
    assert res.ran is False and res.unchecked == [1, 2, 3, 4] and "did not run" in res.line()
    assert sl.look([], ITEMS, "opus", Client([])).line() == "Second look: no sourced claims to re-read"


SCRIPT = "Mira launches in March 2027. Mira already serves every government service. That matters for you."


def _map_client(second):
    """Answers the source map (Sonnet) and then the second look (Opus)."""
    first = sm.SourceMap(sentences=[sm.Attribution(n=1, kind="claim", item_ids=[A1], support="direct"),
                                    sm.Attribution(n=2, kind="claim", item_ids=[A1], support="direct"),
                                    sm.Attribution(n=3, kind="analysis", item_ids=[], support="none")])
    calls = []

    def parse(**kw):
        calls.append(kw)
        if kw["output_format"] is sm.SourceMap:
            return NS(stop_reason="end_turn", parsed_output=first, usage=None)
        return NS(stop_reason="end_turn", parsed_output=sl.Checks(claims=second), usage=None)
    return NS(messages=NS(parse=parse)), calls


def test_in_warn_mode_the_source_map_lists_the_doubt_without_holding_the_render():
    client, calls = _map_client(GOOD[:2])
    sents, smap = sm.build(SCRIPT, ITEMS, "sonnet", client, lang="en", second={"model": "opus", "mode": "warn"})
    md = sm.render_md(sents, smap, ITEMS)
    assert [c["model"] for c in calls] == ["sonnet", "opus"]
    assert sm.stats(smap)["unsourced"] == 0 and sm.stats(smap)["second_look"] == 1
    assert "## Second look" in md and "(2) Mira already serves every government service." in md
    assert "contradicted: the article says half, not every" in md
    assert md.index("## Second look") < md.index("| # | sentence")
    assert "Second look: 2 claim(s) re-read, 1 did not hold" in md
    assert "**0 unsourced claims**" in md


def test_in_block_mode_a_failed_claim_counts_as_unsourced_and_the_gate_holds_it():
    client, _ = _map_client(GOOD[:2])
    sents, smap = sm.build(SCRIPT, ITEMS, "sonnet", client, lang="en", second={"model": "opus", "mode": "block"})
    md = sm.render_md(sents, smap, ITEMS)
    assert sm.stats(smap)["unsourced"] == 1 and "**1 unsourced claims**" in md
    assert "(2) Mira already serves every government service. — second look: contradicted" in md


def test_without_the_setting_the_source_map_is_as_before():
    client, calls = _map_client([])
    sents, smap = sm.build(SCRIPT, ITEMS, "sonnet", client, lang="en")
    assert len(calls) == 1 and "Second look" not in sm.render_md(sents, smap, ITEMS)


def test_the_settings_turn_it_on_in_warn_mode_with_the_main_model():
    import yaml
    cfg = yaml.safe_load((sl.ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    assert sl.options(cfg) == {"model": cfg["scripting"]["model"], "mode": "warn", "batch": 30}
    off = {"scripting": {"model": "m", "second_look": {"enabled": False}}}
    assert sl.options(off) is None


# ── Shorts ────────────────────────────────────────────────────────────────────
def _short(lines):
    from pipeline import breaking
    return breaking.Draft(newsworthy=True, slug="mira-launch", title="UAE Sets Mira Launch", hook="Mira has a date",
                          lines=[breaking.Line(text=t, visual="title: Mira", sources=src) for t, src in lines],
                          question="Would you use it?", linkedin="x")


def test_a_short_gets_the_second_look_and_the_legal_flags(tmp_path):
    from pipeline import breaking
    d = _short([("Mira launches in March 2027.", [A1]), ("Mira already serves every service.", [A1]),
                ("You should buy the stock now.", [])])
    client = Client([GOOD[:2]])
    notes = breaking.extra_checks(d, ITEMS, {"model": "opus", "mode": "warn", "batch": 30}, client)
    assert "Second look: 2 claim(s) re-read, 1 did not hold" in notes.text
    assert "line 2 (contradicted)" in notes.text and "legal, line 3 [major] advice" in notes.text
    assert notes.problems == []                                   # warn: written down, the Short still goes on
    client = Client([GOOD[:2]])
    notes = breaking.extra_checks(d, ITEMS, {"model": "opus", "mode": "block", "batch": 30}, client)
    assert len(notes.problems) == 2 and "line 2" in notes.problems[0] and "line 3" in notes.problems[1]
    d._checks = notes.text
    week = breaking.write(d, ITEMS, datetime(2026, 11, 29, tzinfo=timezone.utc), {}, tmp_path)
    assert "line 2 (contradicted)" in (tmp_path / "reviewed" / week / "second_look.md").read_text(encoding="utf-8")
