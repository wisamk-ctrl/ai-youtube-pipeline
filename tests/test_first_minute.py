"""Where viewers leave in the first minute (founder 2026-12-16)."""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.publish import first_minute as fm  # noqa: E402

# 600 s episode: everyone at 0 s, 70% at 30 s, 40% at 60 s, 20% at 300 s
CURVE = [(0.0, 1.0), (0.05, 0.7), (0.1, 0.4), (0.5, 0.2)]


def ep(title="Ep", views=100, chapters=((0, "Intro"), (45, "Story one"))):
    return fm.row(title, "vid", views, CURVE, 600, list(chapters) if chapters else None)


def test_a_row_reads_the_curve_at_fifteen_thirty_and_sixty_seconds():
    r = ep()
    assert (r["watching_15s_pct"], r["watching_30s_pct"], r["watching_60s_pct"]) == (85.0, 70.0, 40.0)
    assert r["first_story_seconds"] == 45 and r["watching_first_story_pct"] == 55.0
    assert r["edition"] == "English" and ep("حلقة")["edition"] == "Arabic"


def test_no_chapters_leaves_the_first_story_cells_empty():
    r = ep(chapters=None)
    assert r["first_story_seconds"] is None and r["watching_first_story_pct"] is None


def test_a_second_past_the_curve_is_empty_not_a_guess():
    r = fm.row("Short ep", "v", 50, [(0.0, 1.0), (0.1, 0.5)], 100)      # the curve ends at 10 s
    assert r["watching_15s_pct"] is None and r["watching_60s_pct"] is None


def test_too_few_readable_episodes_states_no_pattern():
    text = fm.feedback([ep(), ep(), ep(views=5)])
    assert "Too few episodes to read a pattern: 2 with 30 views or more" in text
    assert "still watching at 0:30" not in text
    assert "| Ep | English | 5 |" in text                      # still listed in the table


def test_the_pattern_leaves_out_episodes_with_too_few_views():
    low = fm.row("Low", "v", 3, [(0.0, 1.0), (0.05, 0.1), (0.5, 0.0)], 600, [(0, "Intro"), (30, "S")])
    text = fm.feedback([ep(), ep(), ep(), low], "2026-12-16")
    assert "Across the 3 episodes with 30 views or more" in text
    assert "- 70% still watching at 0:30" in text
    assert "- The first story starts at 0:45; 45% of viewers have left by then" in text
    assert "(2026-12-16)" in text and "not instructions" in text


def test_no_curves_says_so():
    assert "No episode has a retention curve yet." in fm.feedback([])


def test_write_makes_both_files(tmp_path):
    out = fm.write(tmp_path, [ep(chapters=None)], "2026-12-16")
    got = list(csv.DictReader((tmp_path / "first_minute.csv").open(encoding="utf-8")))
    assert out.name == "first_minute.md" and got[0]["watching_30s_pct"] == "70.0" and got[0]["first_story_seconds"] == ""


def test_the_channel_read_writes_it_and_the_writer_reads_it():
    channel = (ROOT / "scripts" / "channel.py").read_text(encoding="utf-8")
    engine = (ROOT / "pipeline" / "scripting" / "script_engine.py").read_text(encoding="utf-8")
    assert "first_minute.write(" in channel
    assert "first_minute.md" in engine and 'self.cfg.get("first_minute_feedback", True)' in engine
