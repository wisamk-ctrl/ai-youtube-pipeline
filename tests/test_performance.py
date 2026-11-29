"""What viewers watched (pipeline/performance.py): the Short writer sees which past Shorts did best and worst
where the reach is, computed in code from the weekly reach read, as a hint for the title and the opening."""
from datetime import datetime, timezone
from types import SimpleNamespace as NS

from pipeline import breaking, performance

HEAD = "read_at,platform,metric,value,title,date,url,id\n"
ROWS = [("TikTok", 431, "Microsoft Teams Suffers Outage", "2026-11-24"), ("TikTok", 339, "OpenAI Pays Locals to Teach AI", "2026-11-25"),
        ("TikTok", 315, "Anthropic Falls Below IPO Price", "2026-11-25"), ("TikTok", 239, "CIA System Hit by Breach", "2026-11-25"),
        ("TikTok", 170, "Google Books Blue Origin Launch", "2026-11-26"), ("TikTok", 117, "Microsoft Shares Fall 13%", "2026-11-26"),
        ("TikTok", 95, "Jakub Pachocki Urges AI Limits", "2026-11-23"), ("TikTok", 94, "CrowdStrike Buys Zscaler: $44B", "2026-11-24"),
        ("TikTok", 19, "Air Force Cloud Hack Reported", "2026-11-28"),        # posted the day of the read: too new to judge
        ("TikTok", 2, "Hand-posted, no date", ""), ("LinkedIn", 719, "The episode", "2026-11-22"),
        ("Instagram", 62, "Nvidia Halts Asia Chip Shipments", "2026-11-26")]


def write(tmp_path, rows=ROWS):
    f = tmp_path / "reach.csv"
    f.write_text(HEAD + "".join(f"2026-11-28,{p},views,{v},\"{t}\",{d},,x\n" for p, v, t, d in rows), encoding="utf-8")
    return f


def test_best_and_worst_are_picked_in_code_from_posts_old_enough_to_judge(tmp_path):
    text = performance.evidence(write(tmp_path), top=3, min_days=2, min_posts=6)
    best, worst = text.split("Watched least")
    assert "TikTok" in text and "views" in text
    assert [ln.rsplit(": ", 1)[0].removeprefix("- ") for ln in best.splitlines() if ln.startswith("- ")] == [
        "Microsoft Teams Suffers Outage", "OpenAI Pays Locals to Teach AI", "Anthropic Falls Below IPO Price"]
    assert "431 views" in best
    assert [ln.rsplit(": ", 1)[0].removeprefix("- ") for ln in worst.splitlines() if ln.startswith("- ")] == [
        "Microsoft Shares Fall 13%", "Jakub Pachocki Urges AI Limits", "CrowdStrike Buys Zscaler: $44B"]
    assert "Air Force Cloud Hack" not in text and "Hand-posted" not in text and "The episode" not in text
    assert "small sample" in text and "never a reason to change a fact" in text


def test_too_few_posts_or_no_file_gives_no_evidence(tmp_path):
    assert performance.evidence(write(tmp_path, ROWS[:4]), min_posts=6) == ""
    assert performance.evidence(tmp_path / "missing.csv") == ""


class Client:
    def __init__(self):
        self.calls = []
        self.messages = NS(parse=self.parse)

    def parse(self, **kw):
        self.calls.append(kw)
        d = breaking.Draft(newsworthy=False, slug="x", title="t", hook="h", lines=[], question="q?", linkedin="l")
        return NS(stop_reason="end_turn", parsed_output=d, usage=None)


def test_the_short_writer_is_shown_the_evidence_as_data(tmp_path, monkeypatch):
    monkeypatch.setattr(performance, "REACH", write(tmp_path))
    c = Client()
    breaking.make([], {"scripting": {"model": "m"}}, c, [], now=datetime(2026, 11, 29, tzinfo=timezone.utc))
    msg = c.calls[0]["messages"][0]["content"]
    assert "<what_viewers_watched>" in msg and "Microsoft Teams Suffers Outage: 431 views" in msg
    monkeypatch.setattr(performance, "REACH", tmp_path / "none.csv")
    c = Client()
    breaking.make([], {"scripting": {"model": "m"}}, c, [])
    assert "<what_viewers_watched>" not in c.calls[0]["messages"][0]["content"]
