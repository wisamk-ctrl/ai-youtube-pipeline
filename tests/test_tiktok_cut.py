"""TikTok's own full-screen cut of a news Short (reach review and founder's yes, 2026-12-31)."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from pipeline.post import shorts, tiktok_cut as t
from pipeline.post.visuals import Shot
from pipeline.publish import social

SRT = """1
00:00:00,300 --> 00:00:02,400
Grok was learning from Claude.

2
00:00:02,900 --> 00:00:06,000
The New York Times says 300 people worked on this.

3
00:00:06,200 --> 00:00:09,000
So what happens the day it's switched off?
"""


def test_captions_are_short_groups_that_wait_for_the_opening_line():
    end = t.hook_end(SRT)
    assert end == pytest.approx(2.4)
    caps = t.captions(SRT, end, 10.1)
    assert caps[0][0] >= end and "Grok" not in " ".join(c[2] for c in caps)
    assert all(len(c[2].split()) <= 4 for c in caps)
    assert all(a < b for a, b, _ in caps) and all(x[1] <= y[0] + 1e-6 for x, y in zip(caps, caps[1:]))
    assert " ".join(c[2] for c in caps) == ("The New York Times says 300 people worked on this. So what happens the day "
                                            "it's switched off?")
    assert caps[-1][1] == 10.1


def test_a_name_and_its_small_words_stay_together():
    got = t.groups("تقول أوبن إيه آي إن شريحتها تضاهي بلاكويل من إنفيديا في بعض الاختبارات")
    assert any("أوبن إيه آي" in g for g in got)
    assert not any(g.split()[-1] in t.LEAN for g in got[:-1])
    assert "".join(got).replace(" ", "") == "تقولأوبنإيهآيإنشريحتهاتضاهيبلاكويلمنإنفيديافيبعضالاختبارات"


def test_the_opening_line_stays_between_two_and_four_and_a_half_seconds():
    assert t.hook_end("1\n00:00:00,000 --> 00:00:01,000\nShort.\n") == t.HOOK_MIN
    assert t.hook_end("1\n00:00:00,000 --> 00:00:09,000\nLong one.\n") == t.HOOK_MAX


def test_the_comment_prompt_comes_with_the_closing_question_only():
    assert t.ask_from(SRT) == pytest.approx(6.2)
    assert t.ask_from(SRT.replace("off?", "off.")) is None


def test_english_captions_without_full_stops_take_the_sentences_from_the_script():
    """The first English render kept "Answer in the comments" on screen from its first second to its last."""
    srt = SRT.replace("Claude.", "Claude").replace("this.", "this")
    script = ("[Section: x]\n\n[Visual: stock a]\nGrok was learning from Claude.\n\n[Visual: stock b]\nThe New York Times says "
              "300 people worked on this.\n\n[Visual: stock c]\nSo what happens the day it's switched off?\n")
    assert t.ask_from(srt, script) == pytest.approx(6.2) and t.hook_end(srt, script) == pytest.approx(2.4)
    long = srt.replace("00:00:09,000", "00:00:30,000")
    assert t.ask_from(long) is None                     # sentence ends unknown: no prompt over the whole Short


def _shots(tmp_path):
    img = tmp_path / "p.jpg"
    img.write_bytes(b"x")
    kinds = [("photo", "Elon Musk | Elon Musk, CEO"), ("stock", "keys"), ("number", "50% | cut in costs"),
             ("photo", "Nobody headquarters"), ("title", "Cut off again"), ("list", "a | b")]
    shots = [Shot("visual", k, p, n * 2.0 + 0.1, n * 2.0 + 2.0) for n, (k, p) in enumerate(kinds)]
    shots[0].media = str(img)
    return shots, {n: Path(f"c{n}.mp4") for n in range(len(kinds))}


def test_each_kind_of_shot_is_shown_without_cutting_words(tmp_path):
    shots, clips = _shots(tmp_path)
    got = t.plan(shots, clips, 13.0, lambda p: "Nobody")
    assert [e["how"] for e in got] == ["photo", "fill", "card", "fill", "card", "whole"]
    assert got[2]["figure"] == "50%" and got[2]["under"] == clips[1]
    assert got[3]["src"] == clips[1] and not got[3]["name"]      # never a still name card, never a company's name on footage that is not theirs
    assert got[0]["a"] == 0.0 and got[-1]["b"] == 13.0
    assert all(x["b"] == y["a"] for x, y in zip(got, got[1:]))          # no gaps


def test_missing_photos_open_on_footage_and_long_shots_are_cut():
    """The first trial (Oracle, Arabic): three buildings without a photo opened it on 20 s of still name cards."""
    kinds = ["photo", "photo", "photo", "stock", "number", "stock", "stock"]
    shots = [Shot("visual", k, "Oracle headquarters" if k == "photo" else "5% | x", n * 7.0, n * 7.0 + 7) for n, k in enumerate(kinds)]
    clips = {n: Path(f"c{n}.mp4") for n in range(len(kinds))}
    got = t.plan(shots, clips, 50.0, lambda p: "Oracle")
    assert got[0]["how"] == "fill" and got[0]["src"] in (clips[3], clips[5], clips[6])
    assert max(e["b"] - e["a"] for e in got) <= t.LONG
    shown = [(e.get("under") or e["src"], e.get("zoom")) for e in got]
    assert all(a != b for a, b in zip(shown, shown[1:]))                 # the picture changes at every cut
    assert all(x["b"] == y["a"] for x, y in zip(got, got[1:])) and got[-1]["b"] == 50.0


def test_footage_of_a_place_is_never_lent_to_another_line():
    """A Gulf corniche opened the story of an Indian bank's leak (2026-12-31)."""
    shots = [Shot("visual", "photo", "State Bank of India headquarters", 0, 6), Shot("visual", "stock", "marble bank hall", 6, 10),
             Shot("visual", "stock", "Drone over a Gulf corniche at blue hour", 10, 14)]
    got = t.plan(shots, {n: Path(f"c{n}.mp4") for n in range(3)}, 14.0)
    assert {e["src"].name for e in got if e["b"] <= 6} == {"c1.mp4"}
    got = t.plan([shots[0], shots[2]], {0: Path("c0.mp4"), 1: Path("c2.mp4")}, 14.0, lambda p: "SBI")
    assert got[0]["how"] == "card" and "c2.mp4" not in str(got[0].get("under"))


def test_a_story_with_no_footage_still_names_who_it_is_about():
    got = t.plan([Shot("visual", "photo", "Oracle headquarters", 0, 6)], {0: Path("c.mp4")}, 6.0, lambda p: "Oracle")
    assert [(e["how"], e["label"]) for e in got] == [("card", "Oracle")]


def test_a_wide_picture_of_a_person_is_never_cropped():
    e = {"how": "photo", "name": "X", "wide": True}
    assert "overlay" in t.shot_filter(0, e, 30) and "zoompan" not in t.shot_filter(0, e, 30)


def test_a_failure_leaves_the_usual_short(tmp_path, monkeypatch):
    (tmp_path / "shorts").mkdir()
    srt = tmp_path / "s.srt"
    srt.write_text(SRT, encoding="utf-8")
    monkeypatch.setattr(t, "make", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no")))
    made = [{"title": "x", "file": "short_01.mp4"}]
    t.add(made, tmp_path / "e.mp4", srt, [Shot("visual", "stock", "k", 0, 5)], {},
          {"post": {"shorts": {"tiktok_cut": {"enabled": True}}}}, tmp_path)
    assert "tiktok" not in made[0]


def test_no_presenter_clip_is_bought_before_the_narration_is_approved(tmp_path, monkeypatch):
    monkeypatch.setattr(shorts, "REVIEWED", tmp_path)
    assert t.presenter_ok("2027-01-01-brk-x-en") is False
    d = tmp_path / "2027-01-01-brk-x-en"
    d.mkdir()
    (d / "shorts.yaml").write_text("hooks: {}\n", encoding="utf-8")
    assert t.presenter_ok(d.name) is False
    (d / "shorts.yaml").write_text("presenter_ok: yes\n", encoding="utf-8")
    assert t.presenter_ok(d.name) is True


def test_a_clip_already_bought_is_used_and_not_bought_again(tmp_path, monkeypatch):
    monkeypatch.setattr(shorts, "REVIEWED", tmp_path / "reviewed")
    monkeypatch.setattr(shorts, "opener_face", lambda *a, **k: pytest.fail("bought again"))
    d, out = tmp_path / "reviewed" / "w-ar", tmp_path / "w-ar"
    d.mkdir(parents=True)
    (out / "shorts").mkdir(parents=True)
    (d / "presenter.mp4").write_bytes(b"v")
    (d / "shorts.yaml").write_text("presenter_ok: yes\npresenter_clip: presenter.mp4\npresenter_seconds: 2.2\n", encoding="utf-8")
    srt = tmp_path / "s.srt"
    srt.write_text(SRT, encoding="utf-8")
    got = []
    monkeypatch.setattr(t, "make", lambda *a: got.append(a[-2:]))
    made = [{"title": "x", "file": "short_01.mp4"}]
    t.add(made, tmp_path / "e.mp4", srt, [Shot("visual", "stock", "k", 0, 5)], {},
          {"post": {"shorts": {"tiktok_cut": {"enabled": True}}}}, out)
    assert got == [(d / "presenter.mp4", 2.2)] and made[0]["tiktok_variant"] == "E"


def test_the_presenter_opening_sends_each_story_its_own_sound(tmp_path, monkeypatch):
    """The opener called ffmpeg wrongly, so it always failed; and every story's sound had one name (2026-12-31)."""
    from pipeline.video import common, faces, store
    sent = []

    def fake_ffmpeg(args, **kw):
        assert args[0] == "ffmpeg"
        Path(args[-1]).write_bytes(Path(args[args.index("-i") + 1]).read_bytes())
    monkeypatch.setenv("HEYGEN_API_KEY", "k")
    monkeypatch.setattr(shorts.subprocess, "run", fake_ffmpeg)
    monkeypatch.setattr(store, "upload", lambda files, tag: {f.name: f"https://x/{f.name}" for f in files})
    monkeypatch.setattr(faces, "make_face", lambda img, url, key, **k: sent.append(url) or "https://clip")
    monkeypatch.setattr(common, "download", lambda link, dest: dest.write_bytes(b"v"))
    cfg = {"video": {"heygen": {"face_image": "a.png"}}}
    for n in (1, 2):
        d = tmp_path / str(n)
        d.mkdir()
        (d / "edited.mp4").write_bytes(b"story %d" % n)
        assert shorts.opener_face(d / "edited.mp4", 0.0, 3.0, d, cfg)
    assert len(set(sent)) == 2


def test_only_tiktok_gets_the_new_file(tmp_path):
    out = tmp_path / "2027-01-02-brk-x-en"
    (out / "shorts").mkdir(parents=True)
    (out / "shorts" / "tiktok_01.mp4").write_bytes(b"v")
    (out / "shorts" / "shorts.json").write_text(json.dumps([{"title": "T", "file": "short_01.mp4", "tiktok": "tiktok_01.mp4",
                                                             "tiktok_variant": "D", "hook_variant": "A"}]), encoding="utf-8")
    q = []
    e = social.plan_week(out, {"social": {}, "publish": {}}, q, lambda n: f"https://r/{n}")[0]
    assert e["tiktok_url"].endswith("-tiktok.mp4") and not e["url"].endswith("-tiktok.mp4") and e["tiktok_variant"] == "D"
    seen = {}

    class Buf:
        def post(self, service, text, **kw):
            seen.update(kw)
            return {}
    social.buffer_tiktok_poster({}, Buf())(e, Path("x"))
    assert seen["video_url"] == e["tiktok_url"]
    e.pop("tiktok_url")
    social.buffer_tiktok_poster({}, Buf())(e, Path("x"))
    assert seen["video_url"] == e["url"]


def test_arabic_goes_first_on_tiktok_and_english_waits_a_day():
    import yaml
    s = yaml.safe_load(Path("config/settings.yaml").read_text(encoding="utf-8"))["social"]
    now = datetime(2027, 1, 4, 14, 0, tzinfo=timezone.utc)

    def clip(lang, **r):
        return {"id": f"2027-01-03-brk-x-{lang}#1", "lang": lang, "due": "2027-01-03T20:00:00Z", "approved": True,
                "title": "t", "posts": {"tiktok": {"status": "queued", **r}}}
    ar, en = clip("ar"), clip("en")
    assert social.platform_rule(ar, "tiktok", [ar, en], now, s) == ("", "")
    assert social.platform_rule(en, "tiktok", [ar, en], now, s)[0] == "wait"
    ar["posts"]["tiktok"] = {"status": "posted", "at": "2027-01-04T14:00:00Z"}
    assert social.platform_rule(en, "tiktok", [ar, en], now + timedelta(hours=4), s)[0] == "wait"
    assert social.platform_rule(en, "tiktok", [ar, en], now + timedelta(hours=24, minutes=5), s) == ("", "")
