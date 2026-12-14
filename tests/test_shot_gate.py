"""The render gate on the shot list (founder 2026-12-12). The GITEX wrap-up was written by hand with its own
[Visual] lines, so the director never ran (a script with shot markers counts as directed), and it rendered with 40 of
43 shots as cards and long cards padded with generic filler. Three renders followed. Assemble now refuses such a
shot list before anything is voiced or rendered."""
from pipeline.post import shot_gate

CFG = {"scripting": {"words_per_minute": 150}, "visuals": {"max_card_seconds": 11, "min_shot_seconds": 3.0},
       "post": {}}


def _script(shots: list[tuple[str, int]]) -> str:
    """[Visual] lines, each followed by `n` spoken words."""
    return "\n\n".join(f"[Visual: {tag}]\n" + " ".join(["word"] * n) + "." for tag, n in shots)


def test_a_long_video_made_mostly_of_cards_is_refused():
    script = _script([("title Card", 20)] * 18 + [("stock server hall", 20)] * 4)
    faults = shot_gate.faults(script, CFG)
    assert any("18 of 22" in f and "cards" in f for f in faults)


def test_a_directed_week_passes():
    shots = [("title Card", 20), ("stock server hall", 20), ("photo Dario Amodei | Dario Amodei, Anthropic CEO", 20),
             ("number 46 | halls", 20), ("stock neural network animation", 20)] * 5
    assert shot_gate.faults(_script(shots), CFG) == []


def test_a_card_whose_narration_outlasts_its_hold_is_named():
    # 50 words at 150 wpm = 20 s: past the 11 s hold plus a 3 s shot, so the rest would be generic filler
    script = _script([("stock server hall", 20), ("title four requirements", 50), ("stock power lines", 20)])
    faults = shot_gate.faults(script, CFG)
    assert len(faults) == 1 and "four requirements" in faults[0] and "20 s" in faults[0]


def test_a_card_just_inside_its_hold_passes():
    script = _script([("stock server hall", 20), ("number 46 | halls", 34), ("stock power lines", 20)])   # 13.6 s
    assert shot_gate.faults(script, CFG) == []


def test_a_short_video_is_not_held_to_the_card_share():
    """Breaking Shorts are a handful of shots; some are rightly all cards."""
    script = _script([("title Card", 15)] * 6)
    assert shot_gate.faults(script, CFG) == []


def test_face_shots_do_not_count_as_cards_or_overflow():
    script = "[Face]\n" + " ".join(["word"] * 80) + ".\n\n" + _script([("stock server hall", 20)] * 3)
    assert shot_gate.faults(script, CFG) == []


def test_the_share_limit_comes_from_settings():
    script = _script([("title Card", 20)] * 12 + [("stock server hall", 20)] * 10)   # 55 % cards
    assert shot_gate.faults(script, CFG) == []
    tight = {**CFG, "post": {"shot_gate_max_card_share": 0.5}}
    assert shot_gate.faults(script, tight)


def test_assemble_stops_on_a_bad_shot_list_unless_the_founder_kept_it(tmp_path, monkeypatch):
    import pytest
    import run_pipeline
    monkeypatch.setattr(run_pipeline, "ROOT", tmp_path)
    out = tmp_path / "output" / "wk"
    out.mkdir(parents=True)
    (out / "script.md").write_text(_script([("title Card", 20)] * 22), encoding="utf-8")
    with pytest.raises(SystemExit) as stop:
        run_pipeline._shot_gate(CFG, out)
    assert "visuals_ok.txt" in str(stop.value)
    kept = tmp_path / "reviewed" / "wk"
    kept.mkdir(parents=True)
    (kept / "visuals_ok.txt").write_text("founder 2026-12-12: a cards-only recap, on purpose\n", encoding="utf-8")
    run_pipeline._shot_gate(CFG, out)   # warns, does not stop
    run_pipeline._shot_gate({**CFG, "post": {"shot_gate": "off"}}, out)


def test_publish_refuses_a_render_with_filler_shots(tmp_path):
    """Founder 2026-12-12: 'there are still multiple places with a plain purple slide'. A shot whose stock search or
    photo came back empty fell back to the house animation, then the still purple backdrop, and nobody saw a list."""
    import json
    out = tmp_path / "output" / "wk"
    out.mkdir(parents=True)
    assert shot_gate.publish_faults(out, tmp_path) == []          # no record: nothing fell back
    (out / "fallbacks.json").write_text(json.dumps([
        {"start": 312.4, "end": 318.0, "kind": "stock", "payload": "regulation law gavel close-up",
         "why": "no stock result", "result": "house backdrop"}]), encoding="utf-8")
    faults = shot_gate.publish_faults(out, tmp_path)
    assert len(faults) == 1 and "5:12" in faults[0] and "gavel" in faults[0] and "backdrop" in faults[0]
    kept = tmp_path / "reviewed" / "wk"
    kept.mkdir(parents=True)
    (kept / "visuals_ok.txt").write_text("founder: keep it\n", encoding="utf-8")
    assert shot_gate.publish_faults(out, tmp_path) == []


def test_publish_stops_before_uploading_a_render_with_purple_filler(tmp_path, monkeypatch):
    import json
    import pytest
    from pipeline.publish import youtube_upload
    monkeypatch.setattr(youtube_upload, "ROOT", tmp_path)
    monkeypatch.delenv("PUBLISH_AGAIN", raising=False)
    out = tmp_path / "output" / "wk"
    out.mkdir(parents=True)
    (out / "fallbacks.json").write_text(json.dumps([{"start": 75, "end": 80, "kind": "photo", "payload": "Gary Marcus",
                                                     "why": "no checked photo", "result": "house backdrop (still purple)"},
                                                    {"start": 90, "end": 95, "kind": "stock", "payload": "server hall",
                                                     "why": "no stock result", "result": "library clip «servers»"}]))
    with pytest.raises(RuntimeError) as stop:
        youtube_upload.run_publish(out, {}, yt=object())
    assert "1:15" in str(stop.value) and "Gary Marcus" in str(stop.value) and "servers" not in str(stop.value)


def test_a_deliberate_house_shot_with_the_moving_animation_passes(tmp_path):
    import json
    out = tmp_path / "output" / "wk"
    out.mkdir(parents=True)
    rows = [{"start": 455, "end": 470, "kind": "motion", "payload": "house animation", "why": "house shot",
             "result": "house network animation"}]
    (out / "fallbacks.json").write_text(json.dumps(rows))
    assert shot_gate.publish_faults(out, tmp_path) == []
    rows[0]["result"] = "house backdrop (still purple)"
    (out / "fallbacks.json").write_text(json.dumps(rows))
    assert shot_gate.publish_faults(out, tmp_path)


def test_the_draft_report_lists_filler_shots_before_publish(tmp_path):
    """W51 draft (2026-12-14): about 50 s of empty backdrop across ten shots, and the draft's report on the review issue
    named none of them; the list only came at publish. fallbacks_md gives the draft report the same list."""
    import json
    out = tmp_path / "output" / "wk"
    out.mkdir(parents=True)
    assert shot_gate.fallbacks_md(out, tmp_path) == ""
    (out / "fallbacks.json").write_text(json.dumps([
        {"start": 379.0, "end": 385.0, "kind": "stock", "payload": "procurement team reviewing contracts",
         "why": "no stock result", "result": "house backdrop (still purple)"},
        {"start": 0.0, "end": 5.0, "kind": "motion", "payload": "house animation",
         "why": "house shot", "result": "house network animation"}]), encoding="utf-8")
    md = shot_gate.fallbacks_md(out, tmp_path)
    assert "6:19" in md and "procurement" in md and "1 shot" in md and "house animation" not in md
