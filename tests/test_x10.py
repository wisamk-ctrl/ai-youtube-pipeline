"""The x10 review, automatic at every stage (founder 2026-12-16; pipeline/review/x10.py, docs/X10_REVIEW.md).
No network: the model client is a stand-in, and the sound and picture checks are fed made-up samples (one test
makes a tiny real video and skips itself without ffmpeg)."""
import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import yaml

from pipeline import budget, usage
from pipeline.config import load_settings
from pipeline.review import media, script_stage, x10

ROOT = Path(__file__).resolve().parents[1]
RATE = media.RATE


@pytest.fixture(autouse=True)
def _fresh():
    usage.reset()
    budget.reset()
    yield
    usage.reset()
    budget.reset()


def tone(seconds: float, db: float = -20.0, f: float = 220.0) -> np.ndarray:
    t = np.arange(int(seconds * RATE)) / RATE
    return (10 ** (db / 20) * np.sqrt(2) * np.sin(2 * np.pi * f * t)).astype(np.float32)


def hush(seconds: float) -> np.ndarray:
    return np.zeros(int(seconds * RATE), dtype=np.float32)


def use():
    return SimpleNamespace(input_tokens=20000, output_tokens=2000, cache_read_input_tokens=0, cache_creation_input_tokens=0)


# ── sound ────────────────────────────────────────────────────────────────────
EBUR = """[Parsed_ebur128_0 @ 0x1] t: 10 M: -20 S: -21 I: -15.0 LUFS
[Parsed_ebur128_0 @ 0x1] Summary:

  Integrated loudness:
    I:         -14.2 LUFS
    Threshold: -24.6 LUFS

  Loudness range:
    LRA:         5.3 LU
    Threshold: -34.6 LUFS
    LRA low:   -17.9 LUFS
    LRA high:  -12.6 LUFS

  True peak:
    Peak:       -2.1 dBFS
"""


def test_the_loudness_summary_is_read_not_the_running_values():
    assert media.parse_ebur128(EBUR) == {"lufs": -14.2, "lra": 5.3, "true_peak": -2.1}
    assert media.parse_ebur128("no summary") == {}


def test_loudness_far_off_and_a_hot_peak_hold_the_publish_a_small_miss_only_reports():
    cfg = load_settings()
    mix = tone(30)
    far, _ = media.sound({"lufs": -19.6, "lra": 5, "true_peak": -0.4}, mix, None, [], cfg, [], None)
    assert sum(f["gate"] for f in far) == 2               # W45 measured −19.6 LUFS; a peak over −1 dBTP
    near, _ = media.sound({"lufs": -15.4, "lra": 5, "true_peak": -1.3}, mix, None, [], cfg, [], None)
    assert near and not any(f["gate"] for f in near)
    ok, m = media.sound({"lufs": -14.1, "lra": 5, "true_peak": -2.0}, mix, None, [], cfg, [], None)
    assert ok == [] and "narration not in the folder" in m["voice"]


def test_dead_air_is_found_outside_the_sting_and_end_card_and_four_seconds_hold():
    cfg = load_settings()
    mix = np.concatenate([tone(10), hush(5), tone(10), hush(2), tone(10), hush(6)])
    found, m = media.sound({"lufs": -14, "true_peak": -2}, mix, None, [], cfg, skip=[(37.0, 43.0)], sting=None)
    dead = [f for f in found if "Dead air" in f["problem"]]
    assert [round(f["at"]) for f in dead] == [10, 25]      # the 6 s at the end is the end card
    assert [f["gate"] for f in dead] == [True, False]


def test_long_pauses_joins_and_a_level_jump_in_the_voice_are_reported():
    cfg = load_settings()
    voice = np.concatenate([tone(5, -20), hush(0.25), tone(5, -28), hush(2.2), tone(5, -28), tone(5, -28)])
    joins = [{"after": "01", "at": 5.0, "gap": 0.25}, {"after": "02", "at": 12.45, "gap": 0.25},
             {"after": "03", "at": 17.45, "gap": 0.25}]
    mix = voice * 1.0
    found, m = media.sound({"lufs": -14, "true_peak": -2}, mix, voice, joins, cfg, [], sting=(3.0, 4.0))
    text = " | ".join(f["problem"] for f in found)
    assert "jumps -8.0 dB" in text                        # chunk 02 voiced 8 dB quieter than 01
    assert "2.2 s pause" in text
    assert "join after chunk 02: 2.2 s of silence" in text
    assert "join after chunk 03: no breath" in text
    pause = next(f for f in found if "2.2 s pause" in f["problem"])
    assert pause["at"] == pytest.approx(10.25 + 4.0, abs=0.05)   # on the final timeline: after the sting
    assert m["pauses"]["count"] == 1                      # the 0.25 s join is a breath, not a pause


def test_a_music_bed_as_loud_as_the_voice_is_reported():
    cfg = load_settings()
    voice = np.concatenate([tone(4), hush(1.5), tone(4)])
    mix = voice + np.concatenate([hush(4), tone(1.5, -22, 90), hush(4)])
    found, m = media.sound({"lufs": -14, "true_peak": -2}, mix, voice, [], cfg, [], None)
    assert m["music_bed_db"] > -12
    assert any("music bed" in f["problem"] for f in found)


# ── picture ──────────────────────────────────────────────────────────────────
def moving(n: int) -> np.ndarray:
    rng = np.random.default_rng(1)
    return rng.integers(40, 220, size=(n, media.FRAME_H, media.FRAME_W), dtype=np.uint8)


def test_black_and_still_stretches_are_found_and_five_seconds_of_black_holds():
    fr = moving(30)
    fr[4:7] = 0                    # three black samples: 7.5 s
    fr[12:19] = fr[12]             # seven equal samples: 15 s standing still
    found, m = media.picture(fr, [], skip=[], sting=None)
    black = [f for f in found if "Black" in f["problem"]]
    still = [f for f in found if "stands still" in f["problem"]]
    assert len(black) == 1 and black[0]["gate"] and black[0]["at"] == 10.0
    assert len(still) == 1 and not still[0]["gate"] and still[0]["at"] == 30.0
    assert m["frames"] == 30


def plate(words: int, level: int = 60) -> np.ndarray:
    """One frame of a card: a flat plate with a block of 'words' whose place depends on `words`."""
    f = np.full((media.FRAME_H, media.FRAME_W), level, dtype=np.uint8)
    f[10:18, 6 + words * 4: 30 + words * 4] = 230
    return f


def test_cards_on_one_background_are_said_as_one_long_stretch():
    """2026-12-20: the 18 Dec Anthropic breaking episode opened with 24 s of violet cards (a number card and two
    photo shots that fell back to name cards). No frame stood still, so nothing said it; measured on 7 edits, 45% of
    the runtime sat in such stretches."""
    fr = moving(30)
    for k in range(8, 15):                               # seven samples, each a different card on one plate
        fr[k] = plate(k % 4)
    recs = [{"n": n, "mode": "visual", "kind": "title", "start": 20 + 5 * (n - 1), "end": 25 + 5 * (n - 1), "seconds": 5,
             "payload": "x"} for n in (1, 2, 3)]
    found, m = media.picture(fr, recs, skip=[], sting=None)
    same = [f for f in found if "One background" in f["problem"]]
    assert [f["problem"] for f in same] == ["One background for about 15 s: 3 shots change only what is written on it."]
    assert same[0]["at"] == 20.0 and not same[0]["gate"] and m["same_background_s"] == 15.0
    assert not [f for f in found if "stands still" in f["problem"]]
    # the presenter on camera keeps one background on purpose
    face = [{"n": 1, "mode": "face", "kind": "", "start": 18, "end": 40, "seconds": 22, "payload": ""}]
    assert not [f for f in media.picture(fr, face, skip=[], sting=None)[0] if "One background" in f["problem"]]
    # four samples (7.5 s) are under the line; different pictures are never one background
    short = moving(30)
    for k in range(8, 12):
        short[k] = plate(k % 4)
    assert not [f for f in media.picture(short, [], skip=[], sting=None)[0] if "One background" in f["problem"]]
    assert not media.same_background(moving(12)).any()
    # a picture that stands still is said once, by the check that already says it
    frozen = moving(30)
    frozen[12:19] = frozen[12]
    problems = [f["problem"] for f in media.picture(frozen, [], skip=[], sting=None)[0]]
    assert sum("stands still" in p for p in problems) == 1 and not any("One background" in p for p in problems)


def test_the_same_clip_twice_is_a_repeat_but_a_split_shot_is_not():
    fr = moving(40)
    recs = [{"n": 1, "mode": "visual", "kind": "stock", "start": 0, "end": 5, "seconds": 5, "asset": "a.mp4", "payload": "x"},
            {"n": 2, "mode": "visual", "kind": "stock", "start": 5, "end": 10, "seconds": 5, "asset": "a.mp4", "payload": "x"},
            {"n": 3, "mode": "face", "kind": "", "start": 10, "end": 20, "seconds": 10, "asset": "", "payload": ""},
            {"n": 4, "mode": "visual", "kind": "stock", "start": 20, "end": 25, "seconds": 5, "asset": "b.mp4", "payload": "y"},
            {"n": 5, "mode": "visual", "kind": "stock", "start": 30, "end": 35, "seconds": 5, "asset": "a.mp4", "payload": "z"}]
    found, _ = media.picture(fr, recs, skip=[], sting=None)
    reps = [f["problem"] for f in found if "same picture" in f["problem"]]
    assert reps == ["Shot 5 shows the same picture as shot 1 (0:00): a.mp4."]


def test_a_card_too_short_to_read_is_reported():
    recs = [{"n": 1, "mode": "visual", "kind": "title", "payload": "ما صار أي حادث بحسب الشركة نفسها اليوم", "start": 3,
             "end": 4.5, "seconds": 1.5},
            {"n": 2, "mode": "visual", "kind": "number", "payload": "6 | أسابيع", "start": 6, "end": 10, "seconds": 4.0},
            {"n": 3, "mode": "visual", "kind": "source", "payload": "9e9fe65e8a", "start": 10, "end": 11.5, "seconds": 1.5}]
    found = media.card_time(recs, sting=(5.0, 3.0))
    assert [f["at"] for f in found] == [3.0, 13.0]       # the source card lands after the sting


# ── words ────────────────────────────────────────────────────────────────────
def test_captions_against_the_script_and_the_pace_per_section():
    ratio, diffs = media.caption_diff("we start with the news today".split(), "we start the news today".split())
    assert 0.8 < ratio < 1 and diffs == ["captions leave out «with»"]
    caps = [(t, t + 2, "one two three four five six seven eight nine ten") for t in range(0, 60, 2)]
    caps += [(t, t + 2, "one two three") for t in range(60, 120, 2)]
    caps += [(t, t + 2, "one two three four five six seven eight nine ten") for t in range(120, 180, 2)]
    caps += [(t, t + 2, "one two three four five six seven eight nine ten") for t in range(180, 240, 2)]
    rows = media.pace([{"title": "A", "start": 0}, {"title": "B", "start": 60}, {"title": "C", "start": 120},
                       {"title": "D", "start": 180}], caps, 240)
    assert [r["wpm"] for r in rows] == [300, 90, 300, 300]
    found = media.pace_findings(rows)
    assert len(found) == 1 and "«B» drags" in found[0]["problem"] and found[0]["at"] == 60


# ── the script stage ─────────────────────────────────────────────────────────
SCRIPT_EN = """[Section: Cold open]
[Face]
OpenAI cut its prices by half this week, and that changes what Gulf teams pay.
Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software.

[Section: The price cut]
""" + "Reuters reports the cut. " * 120 + """
[Section: Sign-off]
That is the week. See you next Sunday.
"""


def test_the_script_stage_measures_the_shape_in_code():
    rows, found, m = script_stage.measure(SCRIPT_EN, 150, "en", explainer=False)
    assert [r["kind"] for r in rows] == ["cold open", "story", "sign-off"]
    probs = " | ".join(f["problem"] for f in found)
    assert "No «Wissam's view» segment" in probs
    assert "does not ask viewers to like" in probs
    assert "the playbook asks 11 to 12" in probs
    assert m["first_30s"].startswith("OpenAI cut its prices")
    _, found_x, _ = script_stage.measure(SCRIPT_EN, 150, "en", explainer=True)   # an explainer has no view or length bar
    assert not any("Wissam's view" in f["problem"] or "playbook asks" in f["problem"] for f in found_x)


class Parse:
    """A stand-in for client.messages.parse that keeps what it was asked."""

    def __init__(self, parsed, stop="end_turn"):
        self.calls, self.parsed, self.stop = [], parsed, stop

    def parse(self, **kw):
        self.calls.append(kw)
        return SimpleNamespace(parsed_output=self.parsed, stop_reason=self.stop, usage=use())


def test_the_script_stage_asks_the_aux_model_once_and_tells_it_what_was_already_said(tmp_path):
    out = tmp_path / "2026-W99-en"
    out.mkdir()
    (out / "script.md").write_text(SCRIPT_EN, encoding="utf-8")
    (out / "critique.json").write_text(json.dumps([{"worst_three": [{"where": "hook", "problem": "too slow", "fix": "x"}],
                                                    "defects": []}]), encoding="utf-8")
    (out / "council.md").write_text("# Council\n\n## Council verdict\nThe order is right.\n", encoding="utf-8")
    rev = script_stage.Review(hook_lands=False, hook_note="two stories in the first 20 s", pacing=[
        script_stage.SectionPace(section="The price cut", verdict="drags", why="says the cut three times")],
        items=[script_stage.Item(where="Sign-off", area="cta", problem="ends flat", fix="ask a question",
                                 kind="fix now", severity="minor"),
               script_stage.Item(where="whole episode", area="beats", problem="no regional lens in quick stories",
                                 fix="writer prompt", kind="pipeline change", severity="major")])
    msgs = Parse(rev)
    cfg = load_settings()
    cfg["language"] = "en"
    res = script_stage.run(out, cfg, SimpleNamespace(messages=msgs))
    assert len(msgs.calls) == 1
    kw = msgs.calls[0]
    assert kw["model"] == cfg["scripting"]["aux_model"]
    user = kw["messages"][0]["content"]
    assert "too slow" in user and "The order is right." in user and "<playbook>" in user
    probs = [f["problem"] for f in res["findings"]]
    assert "The hook does not land: two stories in the first 20 s" in probs
    assert "«The price cut» drags: says the cut three times" in probs
    assert {f["kind"] for f in res["findings"]} == {"fix now", "pipeline change"}
    assert [c["step"] for c in usage._calls] == ["x10_script"]


def test_the_script_stage_without_a_key_keeps_the_code_checks_and_says_so(tmp_path):
    out = tmp_path / "2026-W99-en"
    out.mkdir()
    (out / "script.md").write_text(SCRIPT_EN, encoding="utf-8")
    res = script_stage.run(out, load_settings(), None)
    assert res["findings"] and "did not run" in res["notes"][0]


def test_an_empty_balance_fails_the_script_stage_loudly(tmp_path):
    out = tmp_path / "w"
    out.mkdir()
    (out / "script.md").write_text(SCRIPT_EN, encoding="utf-8")

    def broke(**kw):
        raise budget.BudgetStop("Claude budget: over the cap")
    with pytest.raises(budget.BudgetStop):
        script_stage.run(out, load_settings(), SimpleNamespace(messages=SimpleNamespace(parse=broke)))


# ── ranking, the report and the gate ─────────────────────────────────────────
def F(sev, kind="fix now", gate=False, at=None, p="x"):
    return media.F("sound", sev, p, "fix", at=at, kind=kind, gate=gate)


def test_the_fix_list_ranks_gates_then_major_then_fix_now_then_time():
    got = x10.rank([F("minor", at=5, p="a"), F("major", "pipeline change", p="b"), F("major", at=30, p="c"),
                    F("minor", gate=True, p="d"), F("major", at=10, p="e")])
    assert [f["problem"] for f in got] == ["d", "e", "c", "b", "a"]


def test_the_report_marks_every_item_fix_now_or_pipeline_change(tmp_path):
    res = {"stage": "draft", "week": "2026-W99", "findings": [F("major", at=75, p="Dead air 5 s."),
                                                             F("minor", "pipeline change", p="Gap")], "measures": {}}
    md = x10.markdown(res)
    assert "1. **fix now** · sound · major · 1:15: Dead air 5 s. → fix" in md
    assert "2. **pipeline change**" in md
    assert "Still for a human" in md and "founder's listen" in md


def test_the_gate_holds_only_clear_cut_faults_and_a_reason_lets_it_pass(tmp_path):
    res = {"stage": "final", "week": "2026-W99", "findings": [F("major", gate=True, p="Loudness -19.6 LUFS."),
                                                             F("major", p="Hook weak.")]}
    ok, msg = x10.verdict(res, tmp_path)
    assert not ok and "Loudness -19.6 LUFS" in msg and "Hook" not in msg
    (tmp_path / "reviewed" / "2026-W99").mkdir(parents=True)
    (tmp_path / "reviewed" / "2026-W99" / "x10_ok.txt").write_text("the founder listened: fine\n")
    ok, msg = x10.verdict(res, tmp_path)
    assert ok and "overruled" in msg
    assert x10.verdict({"week": "w", "findings": [F("major", p="report only")]}, tmp_path)[0]


def test_publish_reads_the_final_verdict_and_skips_a_folder_without_a_video(tmp_path):
    out = tmp_path / "output" / "2026-W99"
    out.mkdir(parents=True)
    cfg = load_settings()
    assert x10.publish_gate(out, cfg, tmp_path)[0]           # nothing to check: youtube_upload says what is missing
    (out / "x10_final.json").write_text(json.dumps({"stage": "final", "week": "2026-W99",
                                                    "findings": [F("major", gate=True, p="Black picture")]}))
    ok, msg = x10.publish_gate(out, cfg, tmp_path)
    assert not ok and "Black picture" in msg


def test_the_visual_checks_code_flags_gate_and_its_model_flags_only_report(tmp_path):
    out = tmp_path / "output" / "2026-W99"
    out.mkdir(parents=True)
    (out / "shots.json").write_text(json.dumps([{"n": 1, "start": 10.0}, {"n": 2, "start": 20.0}, {"n": 3, "start": 30.0}]))
    (out / "timeline.json").write_text(json.dumps({"sting": {"at": 15.0, "seconds": 4.0}}))
    (out / "visual_check.json").write_text(json.dumps({"ran": True, "flags": [
        {"n": 1, "problem": "blank", "why": "empty", "severity": "major", "checked_twice": True},
        {"n": 2, "problem": "off_topic", "why": "a hen", "severity": "major"},
        {"n": 3, "problem": "off_topic", "why": "answered", "severity": "major"}]}))
    (tmp_path / "reviewed" / "2026-W99").mkdir(parents=True)
    (tmp_path / "reviewed" / "2026-W99" / "visual_ok.txt").write_text("(3) the founder kept it\n")
    found, notes = x10.visual_findings(out, tmp_path)
    assert [(f["gate"], f["at"]) for f in found] == [(True, 10.0), (False, 24.0)]
    (out / "visual_check.json").unlink()
    assert x10.visual_findings(out, tmp_path)[1][0].startswith("The visual check did not run")


def test_packaging_is_skipped_with_a_note_until_its_module_lands(tmp_path, monkeypatch):
    import importlib.util
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: None)
    found, notes = x10.packaging(tmp_path / "2026-W99", tmp_path)
    assert found == [] and "not checked" in notes[0]
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: object())
    seen = {}

    def fake_run(args, **kw):
        seen["args"] = args
        return SimpleNamespace(returncode=1, stdout="title too long (74 chars)", stderr="")
    monkeypatch.setattr(subprocess, "run", fake_run)
    found, notes = x10.packaging(tmp_path / "output" / "2026-W99", tmp_path)
    assert seen["args"][1:3] == ["-m", "pipeline.publish.packaging_check"] and seen["args"][3].endswith("reviewed/2026-W99")
    assert "title too long" in found[0]["problem"] and not found[0]["gate"]


def test_names_heard_differently_go_to_one_small_call_and_only_wrong_ones_are_kept():
    from pydantic import BaseModel

    class V(BaseModel):
        line: int
        wrong: bool
        why: str = ""

    class Vs(BaseModel):
        names: list[V]
    msgs = Parse(Vs(names=[V(line=1, wrong=True, why="said Hu-main"), V(line=2, wrong=False)]))
    found = x10.name_check(["62.0s | script «HUMAIN» | heard «Hu main»", "80.5s | script «G42» | heard «G 42»"],
                           SimpleNamespace(messages=msgs), "claude-sonnet-5-5")
    assert len(msgs.calls) == 1 and msgs.calls[0]["model"] == "claude-sonnet-5-5"
    assert len(found) == 1 and found[0]["at"] == 62.0 and "HUMAIN" in found[0]["problem"]
    assert x10._is_name("أوبن{OpenAI}", set()) and x10._is_name("HUMAIN", set()) and not x10._is_name("the", set())


def test_a_crashed_review_says_it_did_not_run_and_never_holds(tmp_path, monkeypatch):
    monkeypatch.setattr(x10, "ROOT", tmp_path)
    (tmp_path / "output" / "2026-W99").mkdir(parents=True)

    def boom(*a, **kw):
        raise KeyError("start")
    monkeypatch.setattr(x10, "run", boom)
    assert x10.main(["final", "2026-W99"]) == 0
    res = json.loads((tmp_path / "output" / "2026-W99" / "x10_final.json").read_text())
    assert res["ran"] is False and x10.verdict(res, tmp_path)[0]

    def broke(*a, **kw):
        raise budget.BudgetStop("over the cap")
    monkeypatch.setattr(x10, "run", broke)
    with pytest.raises(budget.BudgetStop):
        x10.main(["script", "2026-W99"])


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_the_final_stage_on_a_real_file_finds_the_black_and_the_dead_air(tmp_path):
    out = tmp_path / "output" / "2026-W99"
    out.mkdir(parents=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:d=24,format=yuv420p",
                    "-f", "lavfi", "-i", "sine=f=300:d=24", "-filter_complex",
                    "[0:v]drawbox=enable='between(t,6,13)':c=black:t=fill[v];"
                    "[1:a]volume=enable='between(t,15,20)':volume=0,volume=8[a]",
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-c:a", "aac", str(out / "final_subtitled.mp4")],
                   check=True)
    res = x10.run("final", "2026-W99", load_settings(), client=None, root=tmp_path)
    gates = [f["problem"] for f in res["findings"] if f["gate"]]
    assert any(p.startswith("Black picture") for p in gates) and any(p.startswith("Dead air") for p in gates)
    assert res["gate"]["ok"] is False
    assert (out / "x10_final.md").read_text().startswith("## x10 review · final · `2026-W99`")


# ── wiring ───────────────────────────────────────────────────────────────────
def _weekly():
    return yaml.safe_load((ROOT / ".github" / "workflows" / "weekly.yml").read_text(encoding="utf-8"))


def test_weekly_runs_the_x10_at_every_stage_and_gates_the_chain_to_publish():
    wf = _weekly()
    script = [s.get("name", "") for s in wf["jobs"]["script"]["steps"]]
    i = script.index("x10 review, script stage (structure and retention)")
    assert i < script.index("Commit the radar's memory")            # its spend line goes into the ledger commit
    assert script.index("x10 review on the review issue (script)") > script.index("Open review issue")
    steps = wf["jobs"]["render"]["steps"]
    names = [s.get("name", "") for s in steps]
    run_ = names.index("Run phase")
    stage = names.index("x10 review (script, draft or final stage)")
    upload = next(k for k, s in enumerate(steps) if "upload-artifact" in str(s.get("uses", "")) and k > run_)
    gate = names.index("x10 review, the final gate")
    chain = names.index("Chain — final 4K render → publish")
    assert run_ < stage < upload < gate < chain
    st = steps[stage]
    assert "ANTHROPIC_APPROVED_USD" in st["env"] and "!inputs.test_run" in st["if"]
    assert "python -m pipeline.review.x10" in st["run"] and "GITHUB_STEP_SUMMARY" in st["run"]
    assert "inputs.final4k" in steps[gate]["if"] and "pipeline.review.x10 gate" in steps[gate]["run"]


def test_publish_checks_the_x10_verdict_before_uploading():
    src = (ROOT / "run_pipeline.py").read_text(encoding="utf-8")
    body = src.split("def phase_publish", 1)[1].split("\ndef ", 1)[0]
    assert body.index("x10.publish_gate") < body.index("run_publish(out, cfg)")


def test_the_x10_job_has_a_budget_and_uses_the_aux_model_by_default():
    cfg = load_settings()
    assert cfg["budget"]["anthropic"]["max_usd_per_run"]["x10"] <= 1.0
    assert cfg["x10"]["script_model"] == "" and cfg["scripting"]["aux_model"]
