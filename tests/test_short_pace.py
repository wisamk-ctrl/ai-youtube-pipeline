"""A Short can carry the pace and the shortest shot the founder approved (2027-01-02, the what-if Short)."""
import run_pipeline
from pipeline.video import voicefirst


def _cfg():
    return {"language": "en", "visuals": {"min_shot_seconds": 3.0},
            "video": {"voicefirst": {"tempo_en": 0.94, "tempo_short_en": 1.04, "pace_short_ends": 0.9}}}


def test_a_short_plays_at_its_own_approved_pace():
    cfg, style = _cfg(), {"tempo": 1.13, "tempo_short": 1.13, "min_shot_seconds": 2.5, "tag": "warm"}
    run_pipeline._timing_from_style(cfg, style)
    vf = voicefirst.for_short(cfg)["video"]["voicefirst"]
    assert vf["tempo_en"] == 1.13 and vf["pace_ends"] == 1.0
    assert cfg["visuals"]["min_shot_seconds"] == 2.5
    assert style == {"tag": "warm"}          # the speech itself is unchanged, so nothing is voiced again


def test_other_shorts_keep_the_channel_pace():
    cfg = _cfg()
    run_pipeline._timing_from_style(cfg, {"tempo": 1.13})
    vf = voicefirst.for_short(cfg)["video"]["voicefirst"]
    assert vf["tempo_en"] == 1.04 and vf["pace_ends"] == 0.9 and cfg["visuals"]["min_shot_seconds"] == 3.0


def test_a_short_can_end_on_its_own_last_words():
    from pipeline.post.shorts import outro_for
    assert outro_for({"outro": "/repo/none"}, {"language": "en"}) is None      # run_pipeline puts the repo's path before it
    assert outro_for({"outro": "none"}, {"language": "en"}) is None
    assert outro_for({}, {"language": "en"}) is not None


def test_a_card_can_hold_its_whole_line_on_tiktok():
    from pathlib import Path

    from pipeline.post import tiktok_cut as t
    from pipeline.post.visuals import Shot
    shots = [Shot("visual", "stock", "switch", 0, 4), Shot("visual", "stock", "printer", 4, 8),
             Shot("visual", "title", "A generator", 8, 14), Shot("visual", "stock", "cables", 14, 18)]
    clips = {n: Path(f"c{n}.mp4") for n in range(4)}
    usual, held = t.plan(shots, clips, 18.0), t.plan(shots, clips, 18.0, card_long=8.0)
    assert [e["how"] for e in usual] == ["fill", "fill", "card", "fill", "fill"]
    assert [e["how"] for e in held] == ["fill", "fill", "card", "fill"]
    assert held[2]["b"] - held[2]["a"] == 6
    assert t.card_hold("no-such-week") == t.LONG
