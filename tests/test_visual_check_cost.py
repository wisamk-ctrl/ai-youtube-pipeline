"""The visual check, made cheaper (founder 2026-12-02: $32 in four days, most of the month's API spend).

1. a shot that has not changed since its last check is not looked at again (its verdict is reused);
2. shots that cannot go wrong are not sent to the model: the presenter and the show's own cards (a code check
   still catches the wrong script on a card);
3. fewer, smaller frames per request: one or two requests per Short;
4. the second look runs on Sonnet; Opus only confirms a major flag before it can hold a Short;
5. the long instructions are marked for the prompt cache."""
import json
from types import SimpleNamespace as NS

import yaml

from pipeline.post import visual_check as vc
from pipeline.post.visuals import Shot
from tests.test_visual_check import CAPTIONS, SHOTS, Client, F

CFG = {"scripting": {"model": "opus", "aux_model": "sonnet"}, "visuals": {"min_shot_seconds": 1.0},
       "visual_check": {"batch": 16, "frame_width": 640}}


def _fake_frames(monkeypatch, pixels=b"\x10" * 256):
    monkeypatch.setattr(vc, "grab", lambda video, t, dest, width=640: dest.write_bytes(b"\xff\xd8x") or True)
    monkeypatch.setattr(vc, "sheet", lambda frames, dest, cols=6: None)
    monkeypatch.setattr(vc, "fingerprint", lambda path: pixels.hex()[:32])


def _asked(c):
    return [int(b["text"].split("Shot ")[1].split()[0]) for k in c.calls if k["output_format"] is vc.Findings
            for b in k["messages"][0]["content"] if b["type"] == "text" and b["text"].startswith("Shot ")]


def test_the_presenter_and_our_own_cards_are_not_sent_to_the_model(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDIA_CACHE", str(tmp_path / "cache"))
    _fake_frames(monkeypatch)
    c = Client([[F(2), F(3)]])
    res = vc.check(tmp_path, tmp_path / "final.mp4", SHOTS, {}, CAPTIONS, CFG, c, "en", sting=None)
    assert sorted(_asked(c)) == [2, 3]                 # shot 1 is the presenter, shot 4 a number card
    assert res["unchecked"] == [] and res["ran"]


def test_a_card_in_the_wrong_script_is_still_caught_in_code(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDIA_CACHE", str(tmp_path / "cache"))
    _fake_frames(monkeypatch)
    shots = SHOTS[:3] + [Shot("visual", "number", "13% | انخفاض", 16.0, 21.0)]
    res = vc.check(tmp_path, tmp_path / "final.mp4", shots, {}, CAPTIONS, CFG, Client([[F(2), F(3)]]), "en", sting=None)
    assert (4, "wrong_language") in [(f["n"], f["problem"]) for f in res["flags"]]


def test_an_unchanged_shot_is_not_looked_at_twice(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDIA_CACHE", str(tmp_path / "cache"))
    _fake_frames(monkeypatch)
    first = Client([[F(2), F(3, "not_the_subject")]], verdicts={3: True})
    a = vc.check(tmp_path, tmp_path / "final.mp4", SHOTS, {}, CAPTIONS, CFG, first, "en", sting=None)
    again = Client([])
    b = vc.check(tmp_path, tmp_path / "final.mp4", SHOTS, {}, CAPTIONS, CFG, again, "en", sting=None)
    assert again.calls == [] and b["flags"] == a["flags"] and b["reused"] == 2
    _fake_frames(monkeypatch, pixels=b"\x99" * 256)    # the picture changed: looked at afresh
    fresh = Client([[F(2), F(3)]])
    vc.check(tmp_path, tmp_path / "final.mp4", SHOTS, {}, CAPTIONS, CFG, fresh, "en", sting=None)
    assert sorted(_asked(fresh)) == [2, 3]


def test_one_request_per_short_and_smaller_frames(tmp_path, monkeypatch):
    s = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))["visual_check"]
    assert s["batch"] >= 16 and s["frame_width"] <= 640


def test_sonnet_takes_the_second_look_and_opus_only_confirms_a_major_flag(tmp_path):
    from tests.test_visual_check import frames, recs
    c = Client([], verdicts={2: True, 3: True})
    kept = vc.verify([F(2, "off_topic", sev="minor"), F(3, "not_the_subject", sev="major")], recs(), frames(tmp_path),
                     c, "sonnet", "en", confirm_model="opus")
    assert [k["n"] for k in kept] == [2, 3]
    assert [k["model"] for k in c.calls] == ["sonnet", "sonnet", "opus"] or \
           sorted(k["model"] for k in c.calls) == ["opus", "sonnet", "sonnet"]
    opus = [k for k in c.calls if k["model"] == "opus"]
    assert len(opus) == 1 and "Shot 3 " in opus[0]["messages"][0]["content"][0]["text"]


def test_the_instructions_are_marked_for_the_prompt_cache(tmp_path):
    from tests.test_visual_check import frames, recs
    c = Client([[F(1), F(2), F(3), F(4)]])
    vc.find(recs(), frames(tmp_path), c, "sonnet", "en", batch=16)
    system = c.calls[0]["system"]
    assert isinstance(system, list) and system[0]["cache_control"] == {"type": "ephemeral"}
    assert "English" in system[0]["text"]


# ── A chart drawn in our own clip (2026-12-23) ───────────────────────────────
def _office(note):
    return [Shot("visual", "stock", "blue-hour Gulf office, blue task tiles leave screen, gold arrives", 6.0, 14.0, [note])]


OURS = "our own library clip «blue-hour Gulf office, blue task tiles leave screen, gold arrives»"


def _look(tmp_path, note, *problems):
    c = Client([[F(1, p)] for p in problems])
    res = vc.check(tmp_path, tmp_path / "final.mp4", _office(note), {}, CAPTIONS, CFG, c, "en", sting=None)
    return [f["problem"] for f in res["flags"]], c


def test_a_chart_in_our_own_library_clip_is_not_a_fault_and_the_model_is_told_it_is_ours(tmp_path, monkeypatch):
    """The office clip's dashboard was flagged as someone else's chart and held an English breaking Short."""
    monkeypatch.setenv("MEDIA_CACHE", str(tmp_path / "cache"))
    _fake_frames(monkeypatch)
    flags, c = _look(tmp_path, OURS, "invented_chart")
    assert flags == [] and len(c.calls) == 1                                  # no second look paid for
    assert "our own library clip" in c.calls[0]["messages"][0]["content"][0]["text"]
    assert vc.gate(tmp_path, tmp_path, mode="block")[0] is True


def test_every_other_problem_in_our_own_clip_and_every_chart_in_a_stranger_s_still_count(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDIA_CACHE", str(tmp_path / "cache"))
    _fake_frames(monkeypatch)
    assert _look(tmp_path, OURS, "off_topic")[0] == ["off_topic"]
    for k, note in enumerate(("pixabay 123", "our own generated clip", "no stock result; house network animation")):
        _fake_frames(monkeypatch, pixels=bytes([k + 1]) * 256)
        assert _look(tmp_path, note, "invented_chart")[0] == ["invented_chart"], note


def test_a_chart_flag_remembered_from_before_is_looked_at_again(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDIA_CACHE", str(tmp_path / "cache"))
    _fake_frames(monkeypatch)
    assert _look(tmp_path, "pixabay 123", "invented_chart")[0] == ["invented_chart"]
    flags, c = _look(tmp_path, OURS, "none")
    assert flags == [] and len(c.calls) == 1
