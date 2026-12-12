

def test_a_question_shown_in_its_bar_is_not_also_captioned(tmp_path):
    """Founder 2026-12-12: the question bar and the caption showed the same line twice."""
    from pathlib import Path
    from pipeline.post.overlays import Card, Cue
    from pipeline.post.subtitles import drop_question_echo
    srt = tmp_path / "s.srt"
    srt.write_text("1\n00:00:10,000 --> 00:00:11,500\nAnd here in the region?\n\n"
                   "2\n00:00:11,500 --> 00:00:14,000\nOur banks use the same encryption.\n\n"
                   "3\n00:00:30,000 --> 00:00:31,000\nAnd here in the region?\n", encoding="utf-8")
    q = Card(Cue("question", "And here in the region?", 0, 10.0), 10.0, 3.0, Path("q.png"))
    assert drop_question_echo(srt, [q]) == 1
    got = srt.read_text(encoding="utf-8")
    assert "Our banks" in got and got.count("And here in the region?") == 1      # outside the bar's time it stays
    assert got.startswith("1\n00:00:11,500")                                     # numbered again from 1
    assert drop_question_echo(srt, []) == 0
