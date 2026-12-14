"""TikTok review 2026-12-14, test 1 (founder 2026-12-15): three openings. A = today's (title band, the line over the
picture, captions); C = one bold line over the moving picture, nothing else, for the opening seconds; B = C with the
presenter already speaking. The clip is the same on every platform."""
import json
from pathlib import Path

from pipeline.post import shorts

TEST = {"from": "2026-12-16", "until": "2026-12-23", "order": ["B", "C", "A"]}


def test_variant_c_hides_the_title_band_while_the_line_shows():
    a = shorts.filter_graph(30.0, 656, None, "Inter", 30, 0.0, overlay=2.0)
    c = shorts.filter_graph(30.0, 656, None, "Inter", 30, 0.0, overlay=2.0, clean=2.0)
    assert "[m1][1:v]overlay=0:0:shortest=1[m2]" in a
    assert "[m1][1:v]overlay=0:0:shortest=1:enable='gte(t,2.000)'[m2]" in c


def test_variant_b_puts_the_speaking_presenter_on_the_opening():
    g = shorts.filter_graph(30.0, 656, None, "Inter", 30, 0.0, overlay=2.0, clean=2.0, opener=(5, 3.0))
    assert "[5:v]" in g and "enable='lt(t,3.000)'" in g
    assert g.index("[5:v]") < g.index("[3:v]overlay")   # the line stays on top of his picture


def test_captions_wait_until_the_opening_line_has_gone(tmp_path):
    srt = tmp_path / "a.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:01,500\nHackers used AI\n\n2\n00:00:01,500 --> 00:00:04,000\n"
                   "to reach DoorDash data\n\n", encoding="utf-8")
    out = shorts.captions_after(srt, 2.0, tmp_path / "b.srt")
    text = out.read_text(encoding="utf-8")
    assert "Hackers used AI" not in text and "00:00:02,000 --> 00:00:04,000" in text


def _queue(tmp_path, entries):
    q = tmp_path / "q.json"
    q.write_text(json.dumps(entries), encoding="utf-8")
    return q


def test_the_test_rotates_variants_per_story_and_twins_share_one(tmp_path):
    q = _queue(tmp_path, [{"id": "2026-12-16-brk-a-en#1", "variant": "B"},
                          {"id": "2026-12-16-brk-a-ar#1", "variant": "B"},
                          {"id": "2026-12-15-brk-z-en#1", "variant": "A"}])   # before the test: not counted
    cfg = {"post": {"shorts": {"hook_test": TEST}}}
    assert shorts.pick_variant("2026-12-17-brk-b-en", cfg, q) == "C"
    assert shorts.pick_variant("2026-12-16-brk-a-ar", cfg, q) == "B"       # the twin keeps its story's opening
    assert shorts.pick_variant("2026-12-24-brk-c-en", cfg, q) == "A"       # after the test: the default
    assert shorts.pick_variant("2026-12-17-brk-b-en", {"post": {"shorts": {}}}, q) == "A"


def test_without_heygen_variant_b_falls_back_to_c(tmp_path, monkeypatch):
    monkeypatch.delenv("HEYGEN_API_KEY", raising=False)
    assert shorts.opener_face(Path("v.mp4"), 0.0, 3.0, tmp_path, {}) is None
