"""The Arabic twin of every breaking Short (founder 2026-12-06): translated from the checked English draft, spoken in
Ammani through the trained ElevenLabs voice and its credit guard, captions and cards in MSA, the English Short's shots
and sources, posted on the same platforms an hour after the English one and only after the founder has listened."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

from pipeline import breaking, breaking_ar
from tests.test_breaking import LIB, NOW, FakeClient, good_draft, state

ROOT = Path(__file__).resolve().parents[1]
ON = {"scripting": {}, "breaking": {"arabic_twin": {"enabled": True}}}

# The English good_draft line by line: 9 lines, a number card on line 1, a title card on line 6, clips elsewhere.
SPOKEN = [
    "بوليتيكو{Politico} عدّت ستة انقطاعات كبيرة بستة أيام.",
    "مايكروسوفت تلاتمية وخمسة وستين{Microsoft 365} وقفت يوم تناش نوفمبر.",
    "وأنظمة تانية لحقتها بالأيام اللي بعدها.",
    "بنوك وشركات طيران ووكالة أمنية كلهم حكوا عن مشاكل.",
    "وكل هاد صار بنفس الأسبوع المزدحم.",
    "طيب، كان هجوم، زي ما ناس كتير عم بيسألوا عالنت؟",
    "وزير الخارجية ماركو روبيو{Marco Rubio} قال إنّه ما في ولا دليل على جهة خبيثة.",
    "لهلّأ ما حدا سمّى سبب واحد لهالأعطال.",
    "وإنتو بالخليج، شركتكم مطمّنة لمزوّد كلاود واحد؟",
]
CAPTIONS = [
    "أحصت بوليتيكو 6 انقطاعات كبرى خلال 6 أيام.",
    "تعطّلت خدمة مايكروسوفت 365 في 12 نوفمبر.",
    "وتبعتها أنظمة أخرى في الأيام التالية.",
    "أبلغت مصارف وشركات طيران ووكالة أمنية عن مشكلات.",
    "وحدث كل ذلك خلال الأسبوع المزدحم نفسه.",
    "فهل كان هجوماً، كما يتساءل كثيرون على الإنترنت؟",
    "قال وزير الخارجية ماركو روبيو إنه لا دليل على جهة خبيثة.",
    "لم يُحدَّد حتى الآن سبب واحد لهذه الأعطال.",
    "هل تثق شركتك بمزوّد سحابي واحد بعد الآن؟",
]


def ar_draft(**over):
    lines = [breaking_ar.ArLine(spoken=s, caption=c) for s, c in zip(SPOKEN, CAPTIONS)]
    lines[0] = lines[0].model_copy(update={"figure": "6", "card": "انقطاعات كبرى في أمريكا خلال 6 أيام"})
    lines[5] = lines[5].model_copy(update={"card": "هل كان هجوماً؟"})
    d = breaking_ar.ArDraft(title="ستة انقطاعات في ستة أيام", hook="ستة انقطاعات أمريكية في ستة أيام",
                            question="هل تثق شركتك بمزوّد سحابي واحد الآن؟", lines=lines,
                            linkedin="ستة انقطاعات في ستة أيام.")
    return d.model_copy(update=over)


def _ids():
    return [i.id for i in breaking._articles(breaking.candidates(state(), NOW, set())[0])]


def _lib(tmp_path, monkeypatch):
    monkeypatch.setattr(breaking, "LIBRARY", tmp_path / "lib.yaml")
    (tmp_path / "lib.yaml").write_text(yaml.safe_dump({"clips": {k: f"https://v/{n}.mp4" for n, k in enumerate(LIB)}}))


def test_names_of_the_twins():
    assert breaking_ar.twin_week("2026-12-06-brk-x-en") == "2026-12-06-brk-x-ar"
    assert breaking_ar.english_week("2026-12-06-brk-x-ar") == "2026-12-06-brk-x-en"
    assert breaking_ar.is_twin("2026-12-06-brk-x-ar") and not breaking_ar.is_twin("2026-W49")
    from pipeline.language import story_week, week_language
    assert week_language("2026-12-06-brk-x-ar") == "ar"
    assert story_week("2026-12-06-brk-x-ar") == story_week("2026-12-06-brk-x-en") == "2026-12-06-brk-x"


def test_a_good_translation_passes_the_mechanical_checks():
    assert breaking_ar.mechanical(ar_draft(), good_draft(_ids())) == []


@pytest.mark.parametrize("line,text,why", [
    (2, "وهسّا أنظمة تانية لحقتها.", "هلّأ"),                       # founder 2026-12-05: «هلّأ», never «هسّا»
    (2, "سوف تلحقها أنظمة تانية.", "رح"),                            # formal Arabic in the voice
    (3, "سبع بنوك وشركات طيران حكوا عن 7 مشاكل.", "figures"),        # a figure the English line does not have
    (3, "بنوك وشركات طيران حكوا عن مشاكل Downdetector كمان.", "latin"),   # a bare Latin name the voice misreads
    (4, "لازم تشتروا أسهم كلاود هلّأ.", "advice"),
])
def test_the_mechanical_checks_catch_what_a_translation_must_not_do(line, text, why):
    lines = list(ar_draft().lines)
    lines[line - 1] = lines[line - 1].model_copy(update={"spoken": text})
    problems = breaking_ar.mechanical(ar_draft(lines=lines), good_draft(_ids()))
    assert any(why in p for p in problems), problems


def test_a_number_card_keeps_the_english_digits_and_the_line_count_is_one_for_one():
    lines = list(ar_draft().lines)
    lines[0] = lines[0].model_copy(update={"figure": "7"})
    assert any("same digits" in p for p in breaking_ar.mechanical(ar_draft(lines=lines), good_draft(_ids())))
    assert "line by line" in breaking_ar.mechanical(ar_draft(lines=lines[:-1]), good_draft(_ids()))[0]


def test_a_caption_figure_may_carry_its_scale_in_words():
    assert breaking_ar._traced(80, [80000.0]) and breaking_ar._traced(1.5, [1.5]) and not breaking_ar._traced(7, [6.0])


def test_run_writes_the_arabic_twin_beside_the_english_short(tmp_path, monkeypatch):
    _lib(tmp_path, monkeypatch)
    ids = _ids()
    client = FakeClient([good_draft(ids), breaking.Verdict(unsupported=[]),
                         ar_draft(), breaking_ar.Fidelity(unfaithful=[])])
    week = breaking.run(ON, state(), client, NOW, tmp_path / "done.json", tmp_path)
    assert week == "2026-11-18-brk-six-outages-en" and not client.outputs
    ar = tmp_path / "reviewed" / "2026-11-18-brk-six-outages-ar"
    en = tmp_path / "reviewed" / week
    script = (ar / "script.md").read_text(encoding="utf-8")
    assert script.startswith("[Section: ستة انقطاعات في ستة أيام]")
    # the English Short's shots: same clips, same figure, its words in Arabic
    assert "[Visual: number 6 | انقطاعات كبرى في أمريكا خلال 6 أيام]" in script
    assert "[Visual: stock office tower at night, floors going dark]" in script
    assert "[Visual: title هل كان هجوماً؟]" in script
    en_kinds = [m.split()[1] for m in (en / "script.md").read_text().splitlines() if m.startswith("[Visual")]
    assert [m.split()[1] for m in script.splitlines() if m.startswith("[Visual")] == en_kinds
    assert (ar / "visuals.yaml").read_text() == (en / "visuals.yaml").read_text()
    assert (ar / "items.json").read_text() == (en / "items.json").read_text()
    # the voice: the trained ElevenLabs voice, through the credit guard
    speech = yaml.safe_load((ar / "speech.yaml").read_text())
    assert speech == {"provider": "elevenlabs", "eleven_voice_id": "NW5vltLJuZAumbrfVOUh", "eleven_model": "eleven_v4"}
    meta = yaml.safe_load((ar / "breaking.yaml").read_text(encoding="utf-8"))
    assert meta["lang"] == "ar" and meta["twin_of"] == week and meta["question"].endswith("؟")
    # the Arabic spoken outro (founder 2026-12-06) is used only once its recording is kept in assets/brand
    assert ("outro" in meta) == (ROOT / "assets/brand/shorts_outro_breaking_ar.wav").exists()
    assert json.loads((ar / "plan.json").read_text())["language"] == "ar"
    # MSA captions, one per spoken line
    assert breaking_ar.caption_lines(ar) == CAPTIONS and breaking_ar.caption_fault(script, ar) is None
    assert "6" in (ar / "numbers_ok.txt").read_text()
    assert "EN: Politico counts 6 major outages" in (ar / "sources_ok.txt").read_text(encoding="utf-8")
    done = json.loads((tmp_path / "done.json").read_text())["stories"]
    assert [v["twin"] for v in done.values() if v.get("week")] == ["2026-11-18-brk-six-outages-ar"]


def test_a_translation_that_changes_a_fact_twice_gives_no_twin_and_keeps_the_english(tmp_path, monkeypatch):
    _lib(tmp_path, monkeypatch)
    client = FakeClient([good_draft(_ids()), breaking.Verdict(unsupported=[]),
                         ar_draft(), breaking_ar.Fidelity(unfaithful=[7], notes="line 7: says Rubio denied it"),
                         ar_draft(), breaking_ar.Fidelity(unfaithful=[7])])
    week = breaking.run(ON, state(), client, NOW, tmp_path / "done.json", tmp_path)
    assert week and (tmp_path / "reviewed" / week / "script.md").exists()
    assert not (tmp_path / "reviewed" / breaking_ar.twin_week(week)).exists()
    assert any(v.get("twin_skipped") for v in json.loads((tmp_path / "done.json").read_text())["stories"].values())


def test_a_crash_in_the_translation_never_costs_the_english_short(tmp_path, monkeypatch):
    _lib(tmp_path, monkeypatch)
    client = FakeClient([good_draft(_ids()), breaking.Verdict(unsupported=[])])   # nothing left for the twin
    assert breaking.run(ON, state(), client, NOW, tmp_path / "done.json", tmp_path) == "2026-11-18-brk-six-outages-en"


def test_the_twin_is_on_in_the_settings_with_the_trained_voice_inside_the_credit_guard():
    s = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    t = s["breaking"]["arabic_twin"]
    assert t["enabled"] and t["voice_id"] == "NW5vltLJuZAumbrfVOUh" and t["model"] == "eleven_v4"
    assert t["stagger_minutes"] == 0     # founder 2026-12-06: same time, or as soon as approved
    e = s["video"]["elevenlabs"]
    assert e["max_chars_per_run"] == 5000 and e["daily_cap"] == 20000
    tags = s["social"]["hashtags_ar"]
    assert tags and all(any("\u0600" <= c <= "\u06FF" for c in t) for t in tags)   # Arabic only (founder 2026-12-07)


def test_the_style_guide_reaches_the_translator():
    assert "هلّأ" in breaking_ar.SYSTEM.replace("{style_guide}", breaking_ar._style_guide())
    assert "عمّانية" in breaking_ar._style_guide()


# ── Render side ───────────────────────────────────────────────────────────────
SRT = """1
00:00:00,000 --> 00:00:02,000
بوليتيكو (Politico) عدّت ستة انقطاعات كبيرة

2
00:00:02,000 --> 00:00:03,000
بستة أيام.

3
00:00:03,000 --> 00:00:05,000
وأنظمة تانية لحقتها.
"""


def test_the_captions_are_the_msa_lines_over_the_voiced_times(tmp_path):
    script = "[Section: x]\n\n[Visual: number 6 | y]\nبوليتيكو{Politico} عدّت ستة انقطاعات كبيرة بستة أيام.\n\n" \
             "[Visual: stock z]\nوأنظمة تانية [Pause] لحقتها.\n"
    (tmp_path / "captions_msa.txt").write_text("أحصت بوليتيكو 6 انقطاعات كبرى خلال 6 أيام.\nوتبعتها أنظمة أخرى.\n",
                                               encoding="utf-8")
    (tmp_path / "s.srt").write_text(SRT, encoding="utf-8")
    assert breaking_ar.caption_fault(script, tmp_path) is None
    out = breaking_ar.msa_srt(tmp_path / "s.srt", script, tmp_path, tmp_path / "msa.srt").read_text(encoding="utf-8")
    assert "أحصت بوليتيكو" in out and "عدّت" not in out and "00:00:00,000" in out and "00:00:05,000" in out
    (tmp_path / "captions_msa.txt").write_text("سطر واحد فقط\n", encoding="utf-8")
    assert "one MSA line per spoken line" in breaking_ar.caption_fault(script, tmp_path)


def _assemble_folder(tmp_path, monkeypatch, captions: str):
    import run_pipeline as rp
    week = "2026-11-18-brk-six-outages-ar"
    out, rev = tmp_path / "output" / week, tmp_path / "reviewed" / week
    out.mkdir(parents=True)
    rev.mkdir(parents=True)
    script = "[Section: x]\n\n[Visual: stock z]\nأنظمة تانية لحقتها.\n"
    (out / "script.md").write_text(script, encoding="utf-8")
    import hashlib
    (out / "voice_pack.json").write_text(json.dumps({"chunks": [{"id": "01-voice", "text": "أنظمة تانية لحقتها."}]}))
    (out / "voice_pack.src").write_text(hashlib.sha256(script.encode()).hexdigest() + "\n")
    (rev / "breaking.yaml").write_text("title: x\nlang: ar\n", encoding="utf-8")
    (rev / "speech.yaml").write_text("provider: elevenlabs\neleven_voice_id: NW5vltLJuZAumbrfVOUh\n")
    (rev / "captions_msa.txt").write_text(captions, encoding="utf-8")
    monkeypatch.setattr(rp, "ROOT", tmp_path)
    monkeypatch.setattr(rp, "_sources_gate", lambda *a, **k: None)
    monkeypatch.setattr(rp, "_numbers_gate", lambda *a, **k: None)
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    monkeypatch.setenv("HEYGEN_API_KEY", "set")      # the HeyGen route is there, and must not be taken
    return rp, out


def test_the_arabic_twin_is_never_voiced_by_heygen(tmp_path, monkeypatch):
    rp, out = _assemble_folder(tmp_path, monkeypatch, "تبعتها أنظمة أخرى.\n")
    from pipeline.video import tts
    monkeypatch.setattr(tts, "voice_week", lambda *a, **k: pytest.fail("voiced through HeyGen"))
    with pytest.raises(SystemExit, match="only through ElevenLabs"):
        rp.phase_assemble({"video": {"heygen": {}}, "language": "ar"}, out)


def test_captions_that_do_not_fit_stop_the_render_before_any_credit(tmp_path, monkeypatch):
    rp, out = _assemble_folder(tmp_path, monkeypatch, "سطر\nسطر تاني\n")
    with pytest.raises(SystemExit, match="Nothing was voiced"):
        rp.phase_assemble({"video": {"heygen": {}}, "language": "ar"}, out)


# ── Posting: only after the founder has listened, an hour after the English ──────
def test_the_arabic_twin_never_posts_on_its_own():
    from scripts.breaking_auto import decide
    ok = "✅ **Automatic check passed** (40 s)"
    assert decide("2026-12-06-brk-x-en", ok, {"breaking": {"auto_post_until": "never"}})[0]
    post, why = decide("2026-12-06-brk-x-ar", ok, {"breaking": {"auto_post_until": "never"}})
    assert not post and "listen" in why


def _queue(tmp_path, en_approved: bool, en_due: str):
    en, ar = "2026-12-06-brk-x-en", "2026-12-06-brk-x-ar"
    for w, text in ((en, "linkedin: Six outages.\n"), (ar, "linkedin: ستة انقطاعات.\nlang: ar\n")):
        (tmp_path / "reviewed" / w).mkdir(parents=True)
        (tmp_path / "reviewed" / w / "breaking.yaml").write_text(text, encoding="utf-8")
    (tmp_path / "config").mkdir()
    s = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    (tmp_path / "config" / "settings.yaml").write_text(
        yaml.safe_dump({"social": {**s["social"], "channel_url": ""}, "breaking": s["breaking"]}, allow_unicode=True),
        encoding="utf-8")
    q = tmp_path / "q.json"
    posts = {"youtube": {"status": "queued"}}
    q.write_text(json.dumps([
        {"id": f"{en}#1", "week": en, "lang": "en", "approved": en_approved, "due": en_due, "posts": dict(posts),
         "captions": {"linkedin": "old", "tiktok": "Full episode on YouTube: link in bio"}},
        {"id": f"{ar}#1", "week": ar, "lang": "ar", "approved": False, "due": "2026-12-09T15:00:00Z",
         "posts": dict(posts), "captions": {"linkedin": "old", "tiktok": "الحلقة الكاملة على يوتيوب"}},
    ], ensure_ascii=False), encoding="utf-8")
    return q, ar


def test_post_on_the_arabic_twin_queues_it_as_soon_as_approved_after_the_english(tmp_path, monkeypatch):
    from pipeline.publish import playlists
    from scripts import breaking_post
    monkeypatch.setattr(playlists, "latest_episode_url", lambda *a, **k: "")
    now = datetime(2026, 12, 6, 13, 10, tzinfo=timezone.utc)
    q, ar = _queue(tmp_path, True, "2026-12-06T13:00:00Z")
    assert breaking_post.approve(ar, queue=q, root=tmp_path, now=now) == 1
    e = json.loads(q.read_text(encoding="utf-8"))[1]
    # founder 2026-12-06: no stagger, it goes out as soon as it is approved, still never before the English one
    assert e["approved"] and e["due"] == "2026-12-06T13:10:00Z" and e["after"] == "2026-12-06-brk-x-en#1"
    assert e["captions"]["tiktok"].startswith("المزيد عن هذا الخبر")
    li = e["captions"]["linkedin"]
    assert li.startswith("ستة انقطاعات") and "بموافقتي" in li and "#الذكاء_الاصطناعي" in li and "#AI" not in li
    # approved late: it goes out now, still after the English one
    late = datetime(2026, 12, 6, 18, 0, tzinfo=timezone.utc)
    q, ar = _queue(tmp_path / "late", True, "2026-12-06T13:00:00Z")
    breaking_post.approve(ar, queue=q, root=tmp_path / "late", now=late)
    assert json.loads(q.read_text(encoding="utf-8"))[1]["due"] == "2026-12-06T18:00:00Z"


def test_the_arabic_twin_waits_for_the_english_short(tmp_path):
    from pipeline.publish import social
    q = [{"id": "x-en#1", "approved": False, "due": "2026-12-06T13:00:00Z", "posts": {"youtube": {"status": "queued"}}},
         {"id": "x-ar#1", "approved": True, "due": "2026-12-06T14:00:00Z", "after": "x-en#1", "after_minutes": 60,
          "posts": {"youtube": {"status": "queued"}}}]
    sent = []
    posters = {"youtube": lambda e, _p: sent.append(e["id"]) or {"url": "u"}}
    at = datetime(2026, 12, 6, 15, 0, tzinfo=timezone.utc)
    social.post_due(q, {}, lambda e: Path("f.mp4"), posters, now=at, only="x-ar#1")
    assert sent == []                                    # the English one is not approved: the Arabic waits
    q[0].update(approved=True, due="2026-12-06T14:30:00Z")
    social.post_due(q, {}, lambda e: Path("f.mp4"), posters, now=at, only="x-ar#1")
    assert sent == []                                    # an hour after the English one, not before
    social.post_due(q, {}, lambda e: Path("f.mp4"), posters, now=at + timedelta(minutes=31), only="x-ar#1")
    assert sent == ["x-ar#1"]


def test_arabic_captions_carry_arabic_hashtags_only():
    """Founder 2026-12-07 (was Arabic and English, 2026-12-06): the Arabic edition is all Arabic."""
    from pipeline.publish import social
    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    text = social.caption({"title": "ستة انقطاعات", "question": "هل تثق شركتك بمزوّد واحد؟"}, cfg, "ar", "instagram")
    assert "#الذكاء_الاصطناعي" in text and "#AI" not in text and "شاركونا" in text
    assert text.count("#") <= 5                                   # Instagram takes 5


def test_the_twin_shares_the_english_shorts_photos():
    import tempfile
    from pipeline.post.photos import used_elsewhere
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "used.json"
        f.write_text(json.dumps({"2026-12-06-brk-x-en": ["File:A.jpg"], "2026-W48": ["File:B.jpg"]}))
        assert used_elsewhere(f, "2026-12-06-brk-x-ar") == {"File:B.jpg"}
        assert used_elsewhere(f, "2026-W49") == {"File:A.jpg", "File:B.jpg"}


# ── Workflows ─────────────────────────────────────────────────────────────────
def test_the_news_watch_renders_the_twin_without_ever_approving_extra_credits():
    wf = (ROOT / ".github" / "workflows" / "news-watch.yml").read_text(encoding="utf-8")
    assert "BREAKING_AR" in wf and '-f week="$AR"' in wf and 'breaking_issue.py drafted "$AR"' in wf
    assert "eleven_ok" not in wf.replace("No eleven_ok here", "")


def test_an_approved_twin_is_reported_as_waiting_not_as_posted(tmp_path):
    wf = (ROOT / ".github" / "workflows" / "breaking-post.yml").read_text(encoding="utf-8")
    assert "kind=queued" in wf
    from scripts import breaking_issue
    q = tmp_path / "q.json"
    q.write_text(json.dumps([{"week": "x-ar", "due": "2026-12-06T14:00:00Z", "after": "x-en#1", "after_minutes": 60}]))
    line = breaking_issue.queued_line("x-ar", q)
    assert "2026-12-06 14:00 UTC" in line and "x-en#1" in line


def test_the_question_carries_no_yes_or_no_tag():
    # Founder 2026-12-15 (Meta outage Short): never «نعم أم لا» on screen, nor «آه ولا لأ» in the voice.
    for where in ("spoken", "caption"):
        lines = ar_draft().lines
        setattr(lines[-1], where, getattr(lines[-1], where).rstrip("؟?") + (" آه ولا لأ؟" if where == "spoken" else ": نعم أم لا؟"))
        assert any("yes or no" in p for p in breaking_ar.mechanical(ar_draft(lines=lines), good_draft(_ids()))), where
    assert any("yes or no" in p for p in
               breaking_ar.mechanical(ar_draft(question="هل تثق شركتك بمزوّد واحد: نعم أو لا؟"), good_draft(_ids())))


# ── Length (founder 2027-01-01) ────────────────────────────────────────────────
SHORT = {"scripting": {}, "breaking": {"arabic_twin": {"enabled": True, "max_words": 40}}}
KEPT = [1, 2, 4, 7, 9]


def _kept_draft():
    full = ar_draft()
    return full.model_copy(update={"lines": [full.lines[n - 1] for n in KEPT]})


def test_the_twin_leaves_out_lines_and_everything_beside_it_follows(tmp_path, monkeypatch):
    _lib(tmp_path, monkeypatch)
    client = FakeClient([good_draft(_ids()), breaking.Verdict(unsupported=[]), breaking_ar.Keep(keep=KEPT),
                         _kept_draft(), breaking_ar.Fidelity(unfaithful=[])])
    week = breaking.run(SHORT, state(), client, NOW, tmp_path / "done.json", tmp_path)
    assert not client.outputs
    en, ar = (tmp_path / "reviewed" / w for w in (week, breaking_ar.twin_week(week)))
    shots = lambda f: [m for m in (f / "script.md").read_text(encoding="utf-8").splitlines() if m.startswith("[Visual")]
    assert len(shots(en)) == 9 and len(shots(ar)) == 5
    assert breaking_ar.caption_lines(ar) == [CAPTIONS[n - 1] for n in KEPT]
    assert breaking_ar.caption_fault((ar / "script.md").read_text(encoding="utf-8"), ar) is None
    cited = (ar / "sources_ok.txt").read_text(encoding="utf-8")
    texts = [ln.text for ln in good_draft(_ids()).lines]
    assert all((f"EN: {t}" in cited) == (n in KEPT) for n, t in enumerate(texts, 1))


@pytest.mark.parametrize("keep", [[1, 2, 9], [2, 3, 4, 9], [1, 2, 3, 4], [0, 1, 2, 9], [1, 2, 3, 12]])
def test_a_choice_that_loses_the_opening_the_question_or_too_much_keeps_every_line(keep):
    d = good_draft(_ids())
    assert breaking_ar.shorten(d, 40, "m", FakeClient([breaking_ar.Keep(keep=keep)])) is d


def test_a_short_draft_or_no_limit_asks_no_model_and_a_crash_keeps_every_line():
    d = good_draft(_ids())
    assert breaking_ar.shorten(d, 500, "m", FakeClient([])) is d and breaking_ar.shorten(d, 0, "m", FakeClient([])) is d
    assert breaking_ar.shorten(d, 40, "m", FakeClient([])) is d


def test_a_long_twin_gets_one_more_try_and_is_never_lost():
    d, cfg = good_draft(_ids()), {"breaking": {"arabic_twin": {"enabled": True, "max_words": 20}}}
    ok = breaking_ar.Fidelity(unfaithful=[])
    client = FakeClient([ar_draft(), ok, ar_draft(), ok])
    assert breaking_ar.make(d, cfg, client) is not None and not client.outputs


def test_the_latin_in_braces_is_not_counted_and_the_limit_is_on():
    one = ar_draft(lines=[breaking_ar.ArLine(spoken="شركة أوراكل{Oracle Corp} عم تتديّن", caption="س")])
    assert breaking_ar.spoken_words(one) == 4
    s = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    assert s["breaking"]["arabic_twin"]["max_words"] == 65
