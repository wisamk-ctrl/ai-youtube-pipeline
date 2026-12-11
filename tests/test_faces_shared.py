"""The shared face store (2026-12-11, founder-approved saving). The face store was per week (voice-<week>), so a
recurring face line, the standing host introduction (text 8c244d0c, chunk 03-face), was bought again in every
episode. A clip is now also kept on the `voice-shared` release, keyed like the weekly one (text_sha, picture link,
engine) plus the picture's own bytes, the voice that spoke the line and the clip format, and it is reused with the
very audio it was made from, so the lips match. Only a truly identical clip is reused. No network: fakes only."""
import yaml

from pipeline.video import eleven_tts, faces, tts

RAW = "https://raw/x/main"
IMAGE = f"{RAW}/assets/p.png"
CHUNKS = [{"id": "01-voice", "role": "voice", "text": "News."}, {"id": "03-face", "role": "face", "text": "I am the host."}]


class Release:
    """voice-<week> and voice-shared, as the conftest's stubs would see them, but remembered across 'runners'."""

    def __init__(self):
        self.files: dict[tuple[str, str], str] = {}
        self.kept: list[tuple[str, str]] = []

    def upload(self, files, tag):
        for f in files:
            self.files[(tag, f.name)] = f.read_text(encoding="utf-8") if f.suffix == ".yaml" else "bytes"
        return {f.name: f"https://release/{tag}/{f.name}" for f in files}

    def load(self, path, tag):
        far = yaml.safe_load(self.files.get((tag, path.name), "")) or {}
        local = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
        return {**far, **(local or {})}

    def keep(self, url, dest, tag):
        self.kept.append((url, tag))
        return f"https://release/{tag}/{dest.name}"


def _cfg(tmp_path, monkeypatch, picture=b"look-d", **heygen):
    (tmp_path / "repo" / "assets").mkdir(parents=True, exist_ok=True)
    (tmp_path / "repo" / "assets" / "p.png").write_bytes(picture)
    monkeypatch.setattr(faces, "ROOT", tmp_path / "repo")
    return {"video": {"heygen": {"face_image": "assets/p.png", "face_usd_per_second": 0.10, "face_budget_margin": 1.25,
                                 **heygen}}}


def _week(tmp_path, week, audio, sha="8c244d0c", voice="elevenlabs:aaa", words=None):
    p = tmp_path / "output" / week / "voice.yaml"
    p.parent.mkdir(parents=True, exist_ok=True)
    face = {"audio": audio, "duration": 9.0, "text_sha": sha, **({"voice_sig": voice} if voice else {})}
    if words:
        face["words"] = words
    p.write_text("# Voiced automatically\n" + yaml.safe_dump({
        "01-voice": {"audio": f"https://release/voice-{week}/1.mp3", "duration": 30.0, "text_sha": "n"},
        "03-face": face}), encoding="utf-8")
    return p


def _run(p, cfg, rel, made, **kw):
    def make(img, audio, key, **k):
        made.append((p.parent.name, audio))
        return f"https://signed/{len(made)}.mp4?Expires=1"
    return faces.face_week(p, CHUNKS, cfg, RAW, key="k", balance_fn=lambda k: 50.0, make_fn=make, keep_fn=rel.keep,
                           store_fn=rel.load, shared_fn=rel.load, upload_fn=rel.upload, **kw)


def test_the_standing_intro_is_bought_once_and_reused_with_its_own_audio(tmp_path, monkeypatch):
    cfg, rel, made = _cfg(tmp_path, monkeypatch), Release(), []
    w1 = _week(tmp_path, "2026-W49", "https://release/voice-2026-W49/intro-a.mp3", words=[{"word": "I", "start": 0, "end": 1}])
    assert _run(w1, cfg, rel, made) == ["03-face"]
    shared = yaml.safe_load(rel.files[("voice-shared", "faces_shared.yaml")])
    (sk, entry), = shared.items()
    clip = yaml.safe_load(w1.read_text())["03-face"]["video"]
    assert entry["video"] == clip and entry["audio"].startswith("https://release/voice-shared/voice-")
    assert ("https://release/voice-2026-W49/intro-a.mp3", "voice-shared") in rel.kept   # the take, copied
    assert entry["words"] == [{"word": "I", "start": 0, "end": 1}] and entry["week"] == "2026-W49"
    # next week: the same words in the same voice, voiced again (a new take): nothing bought, the earlier pair used
    w2 = _week(tmp_path, "2026-W50", "https://release/voice-2026-W50/intro-b.mp3", words=[{"word": "x", "start": 0, "end": 2}])
    assert _run(w2, cfg, rel, made) == [] and len(made) == 1
    face = yaml.safe_load(w2.read_text())["03-face"]
    assert face["video"] == clip and face["audio"] == entry["audio"] and face["words"] == entry["words"]
    assert face["duration"] == 9.0 and w2.read_text().startswith("# Voiced automatically\n")
    week_store = yaml.safe_load(rel.files[("voice-2026-W50", "faces.yaml")])
    assert list(week_store.values())[0]["shared"] is True
    # a third run of that week: still nothing bought, nothing changed
    assert _run(w2, cfg, rel, made) == [] and len(made) == 1


def test_only_a_truly_identical_clip_is_reused(tmp_path, monkeypatch):
    rel, made = Release(), []
    cfg = _cfg(tmp_path, monkeypatch)
    _run(_week(tmp_path, "2026-W49", "https://a/1.mp3"), cfg, rel, made)
    other = [
        ("2026-W50", dict(voice="elevenlabs:bbb"), cfg),                                          # another voice
        ("2026-W51", dict(sha="0f0f0f0f"), cfg),                                                  # other words
        ("2026-W52", {}, {"video": {"heygen": {**cfg["video"]["heygen"], "face_engine": "heygen-avatar-7"}}}),
        ("2026-W53", dict(voice=None), cfg),                                                      # voice not known
    ]
    for week, kw, c in other:
        _run(_week(tmp_path, week, f"https://a/{week}.mp3", **kw), c, rel, made)
    assert [w for w, _ in made] == ["2026-W49", "2026-W50", "2026-W51", "2026-W52", "2026-W53"]
    # a new picture under the same file name is a new clip too
    _cfg(tmp_path, monkeypatch, picture=b"look-e")
    _run(_week(tmp_path, "2027-W01", "https://a/w1.mp3"), cfg, rel, made)
    assert made[-1][0] == "2027-W01"


def test_a_week_that_bought_its_own_clip_keeps_it(tmp_path, monkeypatch):
    rel, made = Release(), []
    cfg = _cfg(tmp_path, monkeypatch)
    w = _week(tmp_path, "2026-W50", "https://a/own.mp3")
    _run(w, cfg, rel, made)                         # bought here, shared from here
    rel.files[("voice-shared", "faces_shared.yaml")] = yaml.safe_dump(
        {k: {**v, "video": "https://other.mp4", "audio": "https://other.mp3"}
         for k, v in yaml.safe_load(rel.files[("voice-shared", "faces_shared.yaml")]).items()})
    (w.parent / "faces_shared.yaml").unlink()
    _run(w, cfg, rel, made)
    face = yaml.safe_load(w.read_text())["03-face"]
    assert face["audio"] == "https://a/own.mp3" and face["video"].startswith("https://release/voice-2026-W50/")


def test_a_line_revoiced_after_taking_a_shared_clip_takes_its_audio_again(tmp_path, monkeypatch):
    rel, made = Release(), []
    cfg = _cfg(tmp_path, monkeypatch)
    _run(_week(tmp_path, "2026-W49", "https://a/1.mp3"), cfg, rel, made)
    w = _week(tmp_path, "2026-W50", "https://a/2.mp3")
    _run(w, cfg, rel, made)
    shared_audio = yaml.safe_load(w.read_text())["03-face"]["audio"]
    w = _week(tmp_path, "2026-W50", "https://a/3.mp3")      # voice.yaml voiced again: a third take
    _run(w, cfg, rel, made)
    assert yaml.safe_load(w.read_text())["03-face"]["audio"] == shared_audio and len(made) == 1


def test_sharing_keeps_what_another_week_added_meanwhile(tmp_path, monkeypatch):
    rel, made = Release(), []
    cfg = _cfg(tmp_path, monkeypatch)
    w = _week(tmp_path, "2026-W50", "https://a/1.mp3")
    real_load = rel.load
    calls = []

    def load(path, tag):   # the English edition's run adds its own intro between this run's read and its save
        calls.append(tag)
        if tag == "voice-shared" and calls.count("voice-shared") == 2:
            rel.files[("voice-shared", "faces_shared.yaml")] = yaml.safe_dump({"en-intro": {"video": "v", "audio": "a"}})
        return real_load(path, tag)
    faces.face_week(w, CHUNKS, cfg, RAW, key="k", balance_fn=lambda k: 50.0, make_fn=lambda *a, **k: "https://s/1",
                    keep_fn=rel.keep, store_fn=rel.load, shared_fn=load, upload_fn=rel.upload)
    assert len(yaml.safe_load(rel.files[("voice-shared", "faces_shared.yaml")])) == 2


def test_the_preflight_counts_a_shared_clip_as_free(tmp_path, monkeypatch):
    rel, made = Release(), []
    cfg = _cfg(tmp_path, monkeypatch)
    _run(_week(tmp_path, "2026-W49", "https://a/1.mp3"), cfg, rel, made)
    w = _week(tmp_path, "2026-W50", "https://a/2.mp3")
    entries = yaml.safe_load(w.read_text())
    assert faces.pending_seconds(entries, CHUNKS, cfg, RAW, w, store_fn=rel.load, shared_fn=rel.load) == 0.0
    entries["03-face"]["voice_sig"] = "elevenlabs:other"
    assert faces.pending_seconds(entries, CHUNKS, cfg, RAW, w, store_fn=rel.load, shared_fn=rel.load) == 9.0


def test_sharing_can_be_turned_off(tmp_path, monkeypatch):
    rel, made = Release(), []
    cfg = _cfg(tmp_path, monkeypatch, face_shared=False)
    _run(_week(tmp_path, "2026-W49", "https://a/1.mp3"), cfg, rel, made)
    _run(_week(tmp_path, "2026-W50", "https://a/2.mp3"), cfg, rel, made)
    assert len(made) == 2 and ("voice-shared", "faces_shared.yaml") not in rel.files


def test_the_voice_step_names_the_voice_of_every_line(tmp_path):
    publish = lambda files, tag: {f.name: f"https://release/{tag}/{f.name}" for f in files}   # noqa: E731
    speak = lambda t, v, k, s, **kw: (b"x", 1.0, [{"word": t, "start": 0, "end": 1}])          # noqa: E731
    sigs = []
    for n, settings in enumerate(({"voice_id": "v"}, {"voice_id": "v"}, {"voice_id": "v", "stability": 0.3},
                                  {"voice_id": "w"})):
        dest = tmp_path / f"e{n}" / "voice.yaml"
        dest.parent.mkdir()
        eleven_tts.voice_week(CHUNKS, {"video": {"elevenlabs": settings}}, dest, "W", key="k", speak_fn=speak,
                              publish_fn=publish)
        sigs.append({e["voice_sig"] for e in yaml.safe_load(dest.read_text()).values()})
    assert all(len(s) == 1 and next(iter(s)).startswith("elevenlabs:") for s in sigs)
    assert sigs[0] == sigs[1] and len({next(iter(s)) for s in sigs}) == 3      # settings or voice: another sig
    hey = []
    for n, voice in enumerate(("EN", "EN", "EN2")):
        dest = tmp_path / f"h{n}" / "voice.yaml"
        dest.parent.mkdir()
        tts.voice_week(CHUNKS, {"language": "en", "video": {"heygen": {"voice_id_en": voice}}}, dest, key="k",
                       speak_fn=lambda text, voice, lang, key, model, **kw: ("https://heygen/a.wav", 1.0),
                       publish_fn=publish, store_fn=lambda f, tag: {})
        hey.append({e["voice_sig"] for e in yaml.safe_load(dest.read_text()).values()})
    assert hey[0] == hey[1] != hey[2] and next(iter(hey[0])).startswith("heygen:")


# ── a pronunciation fix and the shared clip (review 2026-12-11) ───────────────
# The review asked whether a fix in a pronunciation table reaches a shared face clip. It does: text_sha is not the
# script's text but the text sent to the voice after every table is applied (tts.plan: pronounced / arabic_said;
# eleven_tts.voice_week: respell), and text_sha is in the weekly key and so in the shared one. These tests hold that.
def _voiced(tmp_path, name, voice, cfg=None, names=None):
    publish = lambda files, tag: {f.name: f"https://release/{tag}/{f.name}" for f in files}   # noqa: E731
    dest = tmp_path / name / "voice.yaml"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if voice == "elevenlabs":
        eleven_tts.voice_week(CHUNKS, {"video": {"elevenlabs": {"voice_id": "v"}}}, dest, "W", key="k",
                              speak_fn=lambda t, v, k, s, **kw: (b"x", 1.0, [{"word": t, "start": 0, "end": 1}]),
                              publish_fn=publish)
    else:
        said = []
        tts.voice_week(CHUNKS, cfg, dest, key="k", names=names, publish_fn=publish, store_fn=lambda f, tag: {},
                       speak_fn=lambda text, v, lang, key, model, **kw: said.append(text) or (f"https://heygen/{len(said)}.wav", 1.0))
    return dest


def _shared_key_of(dest):
    return faces.shared_key(yaml.safe_load(dest.read_text())["03-face"], IMAGE, None, "pic")


def test_a_pronunciation_fix_is_a_new_shared_clip_in_every_voice(tmp_path, monkeypatch):
    en = {"language": "en", "video": {"heygen": {"voice_id_en": "EN"}}}
    ar = {"language": "ar", "video": {"heygen": {"voice_id": "AR"}}}
    for name, how, table, fix in (
            ("hey-en", lambda n: _voiced(tmp_path, n, "heygen", en), (tts, "pronunciations"), {"host": "/həʊst/"}),
            ("hey-ar", lambda n: _voiced(tmp_path, n, "heygen", ar, names={}), (tts, "heygen_ar_fixes"), {"host": "hoast"}),
            ("eleven", lambda n: _voiced(tmp_path, n, "elevenlabs"), (eleven_tts, "eleven_fixes"), {"host": "hoast"})):
        monkeypatch.setattr(*table, lambda path=None: {})
        before, again = _shared_key_of(how(name + "-1")), _shared_key_of(how(name + "-2"))
        monkeypatch.setattr(*table, lambda path=None, fix=fix: fix)
        after = _shared_key_of(how(name + "-3"))
        assert before and before == again, name        # the same said text in another episode: the same clip
        assert after and after != before, name         # the fix changes what is said: never the old clip


def test_a_line_revoiced_for_a_pronunciation_fix_is_not_taken_back_to_the_shared_take(tmp_path, monkeypatch):
    rel, made = Release(), []
    cfg = {**_cfg(tmp_path, monkeypatch), "language": "en"}
    cfg["video"]["heygen"]["voice_id_en"] = "EN"
    monkeypatch.setattr(tts, "pronunciations", lambda path=None: {})
    publish = lambda files, tag: {f.name: f"https://release/{tag}/{f.name}" for f in files}   # noqa: E731

    def voice(week, take):
        dest = tmp_path / "output" / week / "voice.yaml"
        dest.parent.mkdir(parents=True, exist_ok=True)
        return tts.voice_week(CHUNKS, cfg, dest, key="k", publish_fn=publish, store_fn=lambda f, tag: {},
                              speak_fn=lambda text, v, lang, key, model, **kw: (f"https://heygen/{take}-{len(text)}.wav", 1.0))
    _run(voice("2026-W49", "a"), cfg, rel, made)                     # bought, and shared
    w = voice("2026-W50", "b")
    assert _run(w, cfg, rel, made) == [] and len(made) == 1          # the next episode takes it, audio included
    shared_audio = yaml.safe_load(w.read_text())["03-face"]["audio"]
    assert shared_audio.startswith("https://release/voice-shared/")
    # the founder fixes how "host" is said: the line is voiced again within the week
    monkeypatch.setattr(tts, "pronunciations", lambda path=None: {"host": "/həʊst/"})
    w = voice("2026-W50", "c")
    fixed = yaml.safe_load(w.read_text())["03-face"]
    assert fixed["audio"].startswith("https://heygen/c-") and "video" not in fixed
    assert faces.adopt_shared_file(w, CHUNKS, cfg, RAW, store_fn=rel.load, shared_fn=rel.load) == []   # voicelisten
    assert _run(w, cfg, rel, made) == ["03-face"] and made[-1] == ("2026-W50", fixed["audio"])       # a new clip
    face = yaml.safe_load(w.read_text())["03-face"]
    assert face["audio"] == fixed["audio"] != shared_audio
