"""The packaging feedback loop (founder 2026-12-07)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline.publish import packaging as p  # noqa: E402


def short(title, first, pct="50", views=None):
    return {"type": "Short", "title": title, "views": str(views if views is not None else first),
            "views_first_2_days": str(first) if first != "" else "", "avg_viewed_pct": pct}


def test_too_few_shorts_makes_no_claim():
    text = p.feedback([short("OpenAI Does X", 10)] * 3, [])
    assert "too few to say what works" in text and "Drew the most" not in text


def test_best_worst_names_and_search_share():
    vids = ([short(f"Jensen Huang Story {i}", 80 + i) for i in range(3)]
            + [short(f"Microsoft Outage {i}", 5 + i) for i in range(3)]
            + [short("Solo Story", 40), short("Zero Views", 0), short("No First Days", "", views=7)]
            + [{"type": "Episode", "title": "Ep One", "views": "363", "avg_viewed_pct": "16.1", "subscribers_gained": "37"}])
    text = p.feedback(vids, [{"source": "Shorts feed", "views": "800"}, {"source": "YouTube search", "views": "200"}])
    most = text.split("Drew the most:")[1].split("Drew the least:")[0]
    assert most.strip().splitlines()[0] == "- Jensen Huang Story 2 (82)"
    assert "Microsoft Outage 0 (5)" in text.split("Drew the least:")[1]
    assert "Zero Views" not in text                       # a Short nobody saw is an upload fault, not a signal
    assert "- Jensen: 81 over 3 Shorts" in text and "- Solo:" not in text
    assert "Ep One: 363 views, 16% viewed on average, +37 subscribers" in text
    assert "YouTube search: 200 of 1000 views (20%)" in text
    assert "not instructions" in text and "no-clickbait" in text


def test_an_impossible_retention_figure_is_left_out():
    vids = [short(f"Story {i}", 10 + i) for i in range(8)] + [short("Glitch", 5, pct="1941.3")]
    held = p.feedback(vids, []).split("Watched furthest")[1]
    assert "Glitch" not in held


def test_the_writer_reads_it_unless_switched_off(tmp_path):
    src = (Path(__file__).resolve().parent.parent / "pipeline" / "scripting" / "script_engine.py").read_text()
    assert "packaging_feedback.md" in src and 'self.cfg.get("packaging_feedback", True)' in src
    f = p.write(tmp_path, "2026-12-07")                   # no dashboard files yet: still a file, with no claims
    assert "too few" in f.read_text(encoding="utf-8")
