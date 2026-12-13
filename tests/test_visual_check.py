"""The visual check (pipeline/post/visual_check.py): a model looks at one frame of every shot beside the line it
sits under, a second model tries to clear each doubt, and what is left is reported and can hold the preview."""
import shutil
import pytest
import json
from types import SimpleNamespace as NS

from pipeline.post import visual_check as vc
from pipeline.post.visuals import Shot

SHOTS = [Shot("face", "", "", 0.0, 6.0), Shot("visual", "stock", "data centre racks", 6.0, 14.0, ["pixabay 123"]),
         Shot("visual", "photo", "Satya Nadella, Microsoft CEO", 14.0, 16.0), Shot("visual", "number", "13% | drop", 16.0, 21.0)]
CAPTIONS = [(0.0, 5.5, "Welcome to AI This Week."), (6.2, 13.0, "Microsoft is building new data centres."),
            (14.1, 15.9, "Satya Nadella said so."), (16.0, 20.5, "Shares fell 13 percent.")]


def recs():
    return vc.records(SHOTS, {1: "/x/visuals/stock_001.mp4", 2: "/x/visuals/photo_002.jpg"}, CAPTIONS)


def test_each_shot_is_recorded_with_the_line_it_sits_under():
    r = recs()
    assert [x["n"] for x in r] == [1, 2, 3, 4]                      # numbered from 1, as the founder will read them
    assert r[1] == {"n": 2, "mode": "visual", "kind": "stock", "payload": "data centre racks", "start": 6.0, "end": 14.0,
                    "seconds": 8.0, "notes": ["pixabay 123"], "asset": "stock_001.mp4",
                    "line": "Microsoft is building new data centres."}
    assert r[2]["line"] == "Satya Nadella said so." and r[0]["asset"] == ""


def test_a_shot_under_the_minimum_is_found_in_code():
    assert vc.too_short(recs(), 3.0) == [{"n": 3, "problem": "too_short", "why": "2.0 s on screen; the minimum is 3.0 s",
                                          "severity": "minor", "confidence": 1.0, "seen": ""}]
    assert vc.too_short(recs(), 1.5) == []


def test_frames_are_taken_mid_shot_on_the_final_timeline_and_cards_at_their_end():
    """A number card counts up: looked at mid-shot, W48-en's "5 gigawatts" still read 4 and was flagged."""
    assert vc.frame_times(recs(), None) == [(1, 3.0), (2, 10.0), (3, 15.0), (4, 20.6)]
    assert vc.frame_times(recs(), (12.0, 4.0)) == [(1, 3.0), (2, 10.0), (3, 19.0), (4, 24.6)]   # after the sting: +4 s


class Client:
    """Answers the finder with `found` (per call) and the verifier with `verdicts` (by shot)."""
    def __init__(self, found, verdicts=None, stop="end_turn"):
        self.found, self.verdicts, self.stop, self.calls = list(found), verdicts or {}, stop, []
        self.messages = NS(parse=self.parse)

    def parse(self, **kw):
        self.calls.append(kw)
        if kw["output_format"] is vc.Findings:
            return NS(stop_reason=self.stop, parsed_output=vc.Findings(shots=self.found.pop(0)), usage=None)
        n = int(kw["messages"][0]["content"][0]["text"].split("Shot ")[1].split()[0])
        return NS(stop_reason="end_turn", parsed_output=vc.Verdict(stands=self.verdicts.get(n, True), reason="r"), usage=None)


def F(n, problem="none", conf=0.9, sev="major"):
    return vc.Finding(shot=n, seen="what is there", problem=problem, confidence=conf, severity=sev, why="because")


def frames(tmp_path, ns=(1, 2, 3, 4)):
    out = {}
    for n in ns:
        p = tmp_path / f"shot_{n:03d}.jpg"
        p.write_bytes(b"\xff\xd8jpeg")
        out[n] = p
    return out


def test_the_finder_sees_every_frame_beside_its_line_in_batches(tmp_path):
    c = Client([[F(1), F(2, "off_topic")], [F(3), F(4), F(99, "blank")]])
    found, unchecked = vc.find(recs(), frames(tmp_path), c, "sonnet", "en", batch=2)
    assert len(c.calls) == 2 and c.calls[0]["model"] == "sonnet"
    content = c.calls[0]["messages"][0]["content"]
    assert [b["type"] for b in content] == ["text", "image", "text", "image", "text"]
    assert content[1]["source"]["media_type"] == "image/jpeg" and content[1]["source"]["type"] == "base64"
    assert "data centre racks" in content[2]["text"] and "Microsoft is building new data centres." in content[2]["text"]
    assert "English" in c.calls[0]["system"][0]["text"]
    assert [f.shot for f in found] == [2] and unchecked == []       # shot 99 does not exist: dropped


def test_a_shot_the_model_did_not_answer_for_is_unchecked_not_clean(tmp_path):
    c = Client([[F(1), F(2)], [F(3)]])
    found, unchecked = vc.find(recs(), frames(tmp_path), c, "sonnet", "en", batch=2)
    assert found == [] and unchecked == [4]
    c = Client([[F(1), F(2)], []], stop="refusal")
    assert vc.find(recs(), frames(tmp_path), c, "sonnet", "en", batch=4)[1] == [1, 2, 3, 4]
    assert vc.find(recs(), frames(tmp_path, ns=(1, 2)), Client([[F(1), F(2)]]), "sonnet", "en")[1] == [3, 4]   # no frame


def test_the_verifier_clears_a_doubt_or_lets_it_stand(tmp_path):
    c = Client([], verdicts={2: False, 3: True})
    kept = vc.verify([F(2, "off_topic"), F(3, "not_the_subject")], recs(), frames(tmp_path), c, "opus", "en")
    assert [k["n"] for k in kept] == [3] and kept[0]["problem"] == "not_the_subject" and kept[0]["checked_twice"] is True
    assert c.calls[0]["model"] == "opus" and c.calls[0]["output_config"] == {"effort": "high"}
    assert "unless the frame clearly shows" in c.calls[0]["system"][0]["text"]


def result(flags, unchecked=(), ran=True):
    return {"ran": ran, "why": "" if ran else "no API key", "shots": 4, "flags": flags, "unchecked": list(unchecked)}


FLAG = {"n": 3, "problem": "not_the_subject", "why": "a street, not a person", "severity": "major", "confidence": 0.9,
        "seen": "a street", "checked_twice": True}


def test_the_gate_holds_only_in_block_mode_and_only_unanswered_flags(tmp_path):
    out = tmp_path / "output" / "2026-W49-en"
    out.mkdir(parents=True)
    assert vc.gate(out, tmp_path, "block") == (True, "visual check not run for this week (no visual_check.json)")
    (out / "visual_check.json").write_text(json.dumps(result([FLAG])), encoding="utf-8")
    ok, msg = vc.gate(out, tmp_path, "block")
    assert not ok and "shot 3" in msg and "visual_ok.txt" in msg
    assert vc.gate(out, tmp_path, "warn")[0] is True and "shot 3" in vc.gate(out, tmp_path, "warn")[1]
    assert vc.gate(out, tmp_path, "off") == (True, "visual gate is off")
    ok_file = tmp_path / "reviewed" / "2026-W49-en" / "visual_ok.txt"
    ok_file.parent.mkdir(parents=True)
    ok_file.write_text("(3) it is the right photo, checked on Commons\n", encoding="utf-8")
    assert vc.gate(out, tmp_path, "block")[0] is True
    (out / "visual_check.json").write_text(json.dumps(result([], ran=False)), encoding="utf-8")
    ok, msg = vc.gate(out, tmp_path, "block")
    assert ok and "did not run" in msg and "no API key" in msg       # an outage never holds the episode, and says so


def test_the_report_and_the_one_line_say_what_was_and_was_not_checked():
    md = vc.report_md(result([FLAG], unchecked=[4]), recs())
    assert "⚠️" in md and "| 3 |" in md and "Satya Nadella said so." in md and "a street, not a person" in md
    assert "not checked: 4" in md.lower()
    assert vc.one_line(result([FLAG])).startswith("⚠️") and "- shot 3" in vc.one_line(result([FLAG]))
    assert vc.one_line(result([])).startswith("✅") and "4 shots" in vc.one_line(result([]))
    assert vc.one_line(result([], ran=False)).startswith("⚠️") and "did not run" in vc.one_line(result([], ran=False))
    assert vc.one_line(result([], unchecked=[2])).startswith("⚠️")     # a shot nobody looked at is not a pass


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")   # the bare tests run has none (tests.yml)
def test_check_runs_the_code_check_the_finder_and_the_verifier_and_writes_the_files(tmp_path, monkeypatch):
    monkeypatch.setattr(vc, "grab", lambda video, t, dest, width=960: dest.write_bytes(b"\xff\xd8x") or True)
    monkeypatch.setattr(vc, "sheet", lambda frames, dest, cols=6: None)
    c = Client([[F(1), F(2, "off_topic"), F(3, "not_the_subject"), F(4)]], verdicts={2: False, 3: True})
    cfg = {"scripting": {"model": "opus", "aux_model": "sonnet"}, "visuals": {"min_shot_seconds": 3.0}}
    res = vc.check(tmp_path, tmp_path / "final.mp4", SHOTS, {}, CAPTIONS, cfg, c, "en", sting=None)
    assert res["ran"] and res["shots"] == 4 and res["unchecked"] == []
    assert [(f["n"], f["problem"]) for f in res["flags"]] == [(3, "too_short"), (3, "not_the_subject")]
    assert json.loads((tmp_path / "shots.json").read_text(encoding="utf-8"))[1]["kind"] == "stock"
    assert json.loads((tmp_path / "visual_check.json").read_text(encoding="utf-8"))["flags"] == res["flags"]
    assert "| 3 |" in (tmp_path / "visual_check.md").read_text(encoding="utf-8")


def test_check_without_a_client_says_it_did_not_run(tmp_path, monkeypatch):
    monkeypatch.setattr(vc, "grab", lambda *a, **k: False)
    res = vc.check(tmp_path, tmp_path / "final.mp4", SHOTS, {}, CAPTIONS, {"scripting": {"model": "m"}}, None, "en")
    assert res["ran"] is False and "ANTHROPIC_API_KEY" in res["why"]
    assert [f["problem"] for f in res["flags"]] == ["too_short"] or res["flags"] == []


def test_a_breaking_short_posts_on_its_own_only_when_the_picture_passed_too(tmp_path):
    """The workflow puts anything but a clean visual check FIRST in the report; auto-post reads the first line."""
    import sys
    from datetime import datetime, timezone
    sys.path.insert(0, str(vc.ROOT / "scripts"))
    import breaking_auto
    import visual_check as cli
    s = {"breaking": {"auto_post_until": "2099-01-01T00:00:00+00:00"}}
    now = datetime(2026, 11, 30, tzinfo=timezone.utc)
    week = "2026-11-30-brk-x-en"
    clean = breaking_auto.PASSED + ": 28 s"
    assert cli.line(tmp_path).startswith("⚠️") and "no visual_check.json" in cli.line(tmp_path)   # an old render
    (tmp_path / "visual_check.json").write_text(json.dumps(result([FLAG])), encoding="utf-8")
    held = cli.line(tmp_path) + "\n\n" + clean
    ok, why = breaking_auto.decide(week, held, s, now)
    assert not ok and "shot 3" in why
    (tmp_path / "visual_check.json").write_text(json.dumps(result([])), encoding="utf-8")
    assert breaking_auto.decide(week, clean + "\n\n" + cli.line(tmp_path), s, now)[0] is True


def test_the_settings_start_the_gate_on_warn():
    import yaml
    cfg = yaml.safe_load((vc.ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    assert cfg["post"]["visual_gate"] == "warn" and cfg["visual_check"]["enabled"] is True
    wf = (vc.ROOT / ".github" / "workflows" / "weekly.yml").read_text(encoding="utf-8")
    assert wf.count("scripts/visual_check.py line") == 2
    assert "visual_check.md contact_sheet.jpg" in (vc.ROOT / "scripts" / "preview.sh").read_text(encoding="utf-8")


def test_an_older_render_is_read_from_its_shot_list_table():
    md = ("| time | shot | content |\n|---|---|---|\n| 0:00–0:08 | face |  |\n| 0:08–0:08 | stock | neural network |\n"
          "| 1:05–1:12 | photo | File:X.jpg / Jensen Huang, Nvidia CEO |\n")
    r = vc.records_from_shotlist(md, [(65.5, 70.0, "Jensen Huang is back.")])
    assert [(x["mode"], x["kind"], x["start"], x["end"]) for x in r] == [
        ("face", "", 0.0, 8.0), ("visual", "stock", 8.0, 9.0), ("visual", "photo", 65.0, 72.0)]
    assert r[2]["line"] == "Jensen Huang is back." and "Jensen Huang" in r[2]["payload"]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")   # the bare tests run has none (tests.yml)
def test_no_photo_found_is_not_a_fault_the_short_carries_on(tmp_path, monkeypatch):
    """Founder 2026-12-02: when no checked photo of a named person exists, that must not hold the Short (the Anthropic
    model-delay Short was held for Jeff Richards). Since 2026-12-11 such a shot is a name card, one of our own cards:
    not sent to the model, never flagged. (An EMPTY house shot under a photo cue is flagged: test_photo_fallback.)"""
    monkeypatch.setattr(vc, "grab", lambda video, t, dest, width=960: dest.write_bytes(b"\xff\xd8x") or True)
    monkeypatch.setattr(vc, "sheet", lambda frames, dest, cols=6: None)
    shots = [Shot("visual", "stock", "data centre racks", 0.0, 6.0, ["pixabay 1"]),
             Shot("visual", "photo", "Jeff Richards | Managing Partner, Notable Capital", 6.0, 12.0,
                  ["no reusable photo found on Wikimedia Commons; name card instead"]),
             Shot("visual", "photo", "Satya Nadella", 12.0, 18.0)]
    caps = [(0.2, 5.8, "Data centres."), (6.2, 11.8, "Jeff Richards spoke to Yahoo Finance."), (12.2, 17.8, "Nadella too.")]
    c = Client([[F(1), F(3, "not_the_subject")]], verdicts={3: True})
    cfg = {"scripting": {"model": "opus", "aux_model": "sonnet"}, "visuals": {"min_shot_seconds": 3.0}}
    res = vc.check(tmp_path, tmp_path / "final.mp4", shots, {}, caps, cfg, c, "en", sting=None)
    assert [(f["n"], f["problem"]) for f in res["flags"]] == [(3, "not_the_subject")]   # a real photo shot still counts
    asked = [x["text"] for k in c.calls for x in k["messages"][0]["content"] if x.get("type") == "text"]
    assert not any(t.startswith("Shot 2 ") for t in asked)                             # no model call spent on it
