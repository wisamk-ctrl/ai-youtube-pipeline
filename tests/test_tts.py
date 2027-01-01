from pathlib import Path

import yaml

from pipeline.video import tts


class R:
    def __init__(self, code, data=None, headers=None, text=""):
        self.status_code, self._d, self.headers, self.text = code, data, headers or {}, text

    def json(self):
        return self._d


class Http:
    def __init__(self, answers):
        self.answers, self.calls = list(answers), []

    def post(self, url, **kw):
        self.calls.append((url, kw))
        return self.answers.pop(0)


def test_speak_retries_a_rate_limit_and_returns_the_audio():
    http = Http([R(429, headers={"Retry-After": "1"}), R(200, {"data": {"audio_url": "https://a/1.wav", "duration": 3.2}})])
    waits = []
    url, secs = tts.speak("Hello.", "v1", "en", "k", http=http, sleep=waits.append)
    assert (url, secs) == ("https://a/1.wav", 3.2) and waits == [1.0]
    u, kw = http.calls[0]
    assert u == tts.URL and kw["headers"]["X-Api-Key"] == "k"
    assert kw["json"] == {"voice_id": "v1", "text": "Hello.", "language": "en", "model": "heygen-voice-1"}


def test_speak_raises_on_a_client_error():
    try:
        tts.speak("x", "v", "en", "k", http=Http([R(400, text="bad voice")]), sleep=lambda s: None)
    except RuntimeError as e:
        assert "400" in str(e)
    else:
        raise AssertionError("no error")


def test_speak_falls_back_to_ellipses_when_the_voice_cannot_take_break_tags():
    """2026-11-20: W47-en's render failed with HTTP 400 'break tags are not supported for instant voice clones' —
    the first whole episode voiced through the API (W46-en was voiced by hand through the connector)."""
    err = R(400, text='{"error":{"code":"invalid_parameter","message":"break tags are not supported for instant voice clones"}}')
    http = Http([err, R(200, {"data": {"audio_url": "https://a/2.wav", "duration": 5.0}})])
    url, _ = tts.speak('One. <break time="0.8s"/> Two.', "v", "en", "k", http=http, sleep=lambda s: None)
    assert url == "https://a/2.wav"
    assert "<break" not in http.calls[1][1]["json"]["text"] and "..." in http.calls[1][1]["json"]["text"]


def test_voice_week_writes_a_voice_list_the_assembler_reads(tmp_path):
    cfg = {"language": "en", "video": {"heygen": {"voice_id_en": "EN"}}}
    chunks = [{"id": "01-face", "role": "face", "text": "A."}, {"id": "02-voice", "role": "voice", "text": "B."}]
    seen = []

    def fake(text, voice, lang, key, model):
        seen.append((text, voice, lang))
        return f"https://a/{text}", 1.5

    dest = tts.voice_week(chunks, cfg, tmp_path / "voice.yaml", key="k", speak_fn=fake)
    assert seen == [("A.", "EN", "en"), ("B.", "EN", "en")]
    data = yaml.safe_load(dest.read_text())
    assert {k: {f: v[f] for f in ("audio", "duration")} for k, v in data.items()} == \
        {"01-face": {"audio": "https://a/A.", "duration": 1.5}, "02-voice": {"audio": "https://a/B.", "duration": 1.5}}
    from pipeline.video.voicefirst import load_voice
    entries = load_voice(dest, chunks)
    assert [e["role"] for e in entries] == ["voice", "voice"]       # a face chunk without video is narration


def test_a_changed_script_is_voiced_again(tmp_path):
    from pipeline.video.tts import is_current, voice_week
    cfg = {"language": "en", "video": {"heygen": {"voice_id_en": "EN"}}}
    chunks = [{"id": "01-voice", "role": "voice", "text": "Old line."}]
    dest = voice_week(chunks, cfg, tmp_path / "voice.yaml", key="k",
                      speak_fn=lambda *a, **k: ("https://x/a.wav", 1.0))
    assert is_current(dest, chunks)
    assert is_current(dest, [{"id": "01-voice", "role": "voice", "text": "Old   line."}])   # spacing only
    assert not is_current(dest, [{"id": "01-voice", "role": "voice", "text": "New line with a view."}])
    assert not is_current(dest, chunks + [{"id": "02-voice", "role": "voice", "text": "More."}])
    old = tmp_path / "old.yaml"
    old.write_text("01-voice: {audio: 'https://x/a.wav', duration: 1.0}\n")   # before the text stamp
    assert not is_current(old, chunks)


def test_a_speech_style_reaches_heygen_and_tags_the_text():
    """Founder 2026-11-25: the trailer's voice should sound much more excited. HeyGen instant clones take
    speed and pitch_variance in the body and perform an [excited] tag that spans about 233 characters."""
    http = Http([R(200, {"data": {"audio_url": "https://a/3.wav", "duration": 2.0}})])
    tts.speak("Hi.", "v", "en", "k", http=http, sleep=lambda s: None, opts={"speed": 1.06, "pitch_variance": 1.3})
    body = http.calls[0][1]["json"]
    assert body["speed"] == 1.06 and body["pitch_variance"] == 1.3 and body["text"] == "Hi."
    long = " ".join(["This sentence is about forty characters."] * 8)
    tagged = tts.styled(long, {"tag": "excited"})
    assert tagged.startswith("[excited] ") and tagged.count("[excited]") == 2
    assert tts.styled("Plain.", {}) == "Plain."


def test_voice_week_applies_the_style_and_a_new_style_voices_again(tmp_path):
    from pipeline.video.tts import is_current, voice_week
    cfg = {"language": "en", "video": {"heygen": {"voice_id_en": "EN"}}}
    chunks = [{"id": "01-voice", "role": "voice", "text": "Big news."}]
    seen = []

    def fake(text, voice, lang, key, model, opts=None):
        seen.append((text, opts))
        return "https://x/a.wav", 1.0

    style = {"tag": "excited", "speed": 1.06}
    dest = voice_week(chunks, cfg, tmp_path / "voice.yaml", key="k", speak_fn=fake, style=style)
    assert seen == [("[excited] Big news.", {"speed": 1.06})]
    assert is_current(dest, chunks, style) and not is_current(dest, chunks)


def test_the_closing_sentence_can_take_its_own_tone():
    """Founder 2026-11-25: an excited 'Subscribe!' as the last word did not sound right: the sign-off is warm."""
    style = {"tag": "excited", "last_tag": "warm"}
    assert tts.styled("A new episode every Sunday. Subscribe.", style, last=True) == \
        "[excited] A new episode every Sunday. [warm] Subscribe."
    assert tts.styled("Subscribe.", style, last=True) == "[warm] Subscribe."
    assert tts.styled("Sunday. Subscribe.", style) == "[excited] Sunday. Subscribe."


def test_arabic_names_get_their_arabic_pronunciation_in_the_speech_only():
    """Founder 2026-11-29: Arabic names, his own included, are said the Arabic way."""
    from pipeline.video import tts
    table = {"Mohammed bin Rashid Al Maktoum": "/a/", "Mohammed bin Rashid": "/b/", "Wissam": "/c/"}
    out = tts.pronounced("Sheikh Mohammed bin Rashid Al Maktoum met Wissam. Mohammed bin Rashid spoke.", table)
    assert out == ('Sheikh <pron ipa="/a/">Mohammed bin Rashid Al Maktoum</pron> met <pron ipa="/c/">Wissam</pron>. '
                   '<pron ipa="/b/">Mohammed bin Rashid</pron> spoke.')
    assert tts.pronounced(out, table) == out            # never wrapped twice
    assert tts.pronounced("Wissamy", table) == "Wissamy"
    assert "Abu Dhabi" in tts.pronunciations()
    # founder 2026-11-29: the phonetic spelling of his own name came out wrong; the voice says it unaided
    assert not any("Wissam" in k for k in tts.pronunciations())


def test_an_edit_revoices_only_the_changed_lines(tmp_path):
    """Founder 2026-11-29: re-render only the parts we discussed. Unchanged lines keep their audio and face clip."""
    import yaml
    from pipeline.video import tts
    cfg = {"video": {"heygen": {"voice_id": "v"}}, "language": "ar"}
    chunks = [{"id": "01-face", "role": "face", "text": "واحد"}, {"id": "02-voice", "role": "voice", "text": "اتنين"}]
    calls = []

    def speak(text, voice, lang, key, model, **kw):
        calls.append(text)
        return f"https://a/{len(calls)}.mp3", 2.0

    dest = tmp_path / "voice.yaml"
    tts.voice_week(chunks, cfg, dest, key="k", speak_fn=speak)
    data = yaml.safe_load(dest.read_text(encoding="utf-8"))
    data["01-face"]["video"] = "https://face/1.mp4"               # the face clip made after the first voicing
    dest.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    chunks[1]["text"] = "تلاتة"                                   # only the second line changes
    calls.clear()
    tts.voice_week(chunks, cfg, dest, key="k", speak_fn=speak)
    again = yaml.safe_load(dest.read_text(encoding="utf-8"))
    assert calls == ["تلاتة"]
    assert again["01-face"]["video"] == "https://face/1.mp4" and again["02-voice"]["audio"] == "https://a/1.mp3"


def test_pronunciation_table_uses_only_phones_heygen_accepts():
    """HeyGen refuses ħ, ʔ, q, x (2026-11-29) and ɒ (2026-11-30: two explainer drafts failed on NEOM and Nakov)."""
    import yaml
    from pathlib import Path
    table = yaml.safe_load((Path(__file__).resolve().parents[1] / "config/pronunciations_en.yaml").read_text(encoding="utf-8"))
    bad = {k: v for k, v in table.items() if v.startswith("/") and any(c in v for c in "ħʔqxɒ")}   # a respelling is plain text
    assert not bad, bad


def test_a_respelling_is_spoken_in_place_of_the_word_and_ipa_still_wraps_it():
    """2026-12-04: GITEX is said from the respelling "Jytex"; names with IPA keep the inline tag."""
    from pipeline.video.tts import pronounced
    table = {"GITEX": "Jytex", "Wamda": "/ˈwæmdæ/"}
    assert pronounced("GITEX Global opens. Wamda reports.", table) == 'Jytex Global opens. <pron ipa="/ˈwæmdæ/">Wamda</pron> reports.'
    assert pronounced("the GITEX-AFRICA show", table) == "the GITEX-AFRICA show"      # a longer name is left alone


def test_a_week_can_name_its_own_voice():
    """reviewed/<week>/speech.yaml `voice_id` picks the voice for that week only."""
    from pipeline.video import tts
    seen = []
    def speak(text, voice, lang, key, model, **kw):
        seen.append(voice); return "https://a/1.wav", 1.0
    import tempfile, pathlib
    cfg = {"language": "en", "video": {"heygen": {"voice_id_en": "OLD"}}}
    d = pathlib.Path(tempfile.mkdtemp())
    tts.voice_week([{"id": "01-voice", "text": "Hello."}], cfg, d / "voice.yaml", key="k", speak_fn=speak, style={"voice_id": "NEW"})
    tts.voice_week([{"id": "01-voice", "text": "Hello."}], cfg, d / "v2.yaml", key="k", speak_fn=speak)
    assert seen == ["NEW", "OLD"]


def test_a_week_can_repeat_the_tone_tag_more_often():
    """2026-12-04: the excited tone faded before the next tag; `tag_span` in speech.yaml brings the tags closer."""
    from pipeline.video.tts import styled
    text = " ".join(f"This is sentence number {n} of the passage." for n in range(12))
    assert styled(text, {"tag": "excited", "tag_span": 100}).count("[excited]") > styled(text, {"tag": "excited"}).count("[excited]") >= 2


def test_tones_stretch_takes_its_own_tag_then_the_main_tag_resumes():
    from pipeline.video.tts import styled
    style = {"tag": "excited", "tag_span": 1000,
             "tones": [{"tag": "serious", "from": "My view now.", "to": "End of view."}]}
    out = styled("News one. My view now. Middle of view. End of view. News two.", style)
    assert out == "[excited] News one. [serious] My view now. Middle of view. End of view. [excited] News two."


def test_tones_change_the_sha_only_of_the_text_they_touch():
    from pipeline.video.tts import text_sha
    plain = {"tag": "excited"}
    toned = {**plain, "tones": [{"tag": "serious", "from": "My view now."}]}
    assert text_sha("News one.", plain) == text_sha("News one.", toned)
    assert text_sha("News. My view now.", plain) != text_sha("News. My view now.", toned)


def test_the_heygen_arabic_voice_says_names_in_latin_like_the_elevenlabs_one(tmp_path):
    """Founder 2026-12-06 ("apply all the edits I made to ElevenLabs" to the HeyGen voice): names glossed in the
    script are said in Latin; config/pronunciation.yaml still wins for the Latin names HeyGen says wrong (ADNOC as
    Adnok), and config/pronunciation_heygen_ar.yaml holds this voice's own fixes (25 said «خمس», Jais 2)."""
    from pipeline.video.tts import arabic_said, is_current, voice_week
    pron = {"ADNOC": "Adnok", "كيشك": "Kishshek"}
    own = {"خمسة وعشرين": "خمس وعشرين", "جيس تو": "Jais two"}
    names = {"أدنوك": "ADNOC", "كيو سي آر آي": "QCRI", "جيس": "Jais"}
    said = arabic_said("صرلي خمسة وعشرين سنة. وأدنوك وكيو سي آر آي، وجيس تو بعد جيس.", names, pron, own)
    assert said == "صرلي خمس وعشرين سنة. و Adnok و QCRI، و Jais two بعد Jais."
    assert arabic_said("وسام Kishshek", names, pron, own) == "وسام Kishshek"   # applied once, never twice
    cfg = {"language": "ar", "video": {"heygen": {"voice_id": "AR"}}}
    chunks = [{"id": "01-voice", "role": "voice", "text": "كيو سي آر آي بالدوحة."}]
    seen = []
    dest = voice_week(chunks, cfg, tmp_path / "voice.yaml", key="k", names=names,
                      speak_fn=lambda text, *a, **k: (seen.append(text), ("https://x/a.mp3", 1.0))[1])
    assert seen == ["QCRI بالدوحة."]
    assert is_current(dest, chunks, cfg=cfg, names=names)
    assert not is_current(dest, chunks, cfg=cfg)          # voiced before the Latin names: voiced again


def test_the_heygen_arabic_voice_hears_numbers_as_words():
    # founder 2026-12-07, Gulf 1: "a lot of mistakes in numbers". Years are said the Ammani way, and a number in an
    # English name is said in English ("Jais 3" came out half Arabic).
    from pipeline.video.tts import arabic_said, said_numbers
    assert said_numbers("بتموز 2024.") == "بتموز ألفين وأربعة وعشرين."
    assert said_numbers("سنة 2023، و2026") == "سنة ألفين وتلاتة وعشرين، وألفين وستة وعشرين"
    assert said_numbers("Jais 3 و Fanar 2 و Fanar 3.0") == "Jais three و Fanar two و Fanar three point zero"
    assert said_numbers("K2 Think V2 و Command R7B و Falcon-H1") == "K two Think V two و Command R seven B و Falcon-H one"
    assert said_numbers("LEAP25 و Jais 30B و H100") == "LEAP twenty-five و Jais thirty B و H one hundred"
    assert said_numbers("فنار Fanar-1-9B") == "فنار Fanar one nine B"
    assert said_numbers("سنة 1999 و 2000 و 2010") == "سنة ألف وتسعمية وتسعة وتسعين و ألفين و ألفين وعشرة"
    assert arabic_said("جيس ثري وصل بتشرين الأول 2026.", {"جيس ثري": "Jais 3"}, {}, {}) == \
        "Jais three وصل بتشرين الأول ألفين وستة وعشرين."


def test_a_plain_tone_stretch_has_no_tag_and_the_main_tag_resumes_after_it():
    """Founder 2026-12-11: only the opening was too happy; it is read plain, the news after it stays excited."""
    from pipeline.video.tts import styled
    style = {"tag": "excited", "tag_span": 1000,
             "tones": [{"tag": "plain", "from": "Hook line.", "to": "Name line."}]}
    out = styled("Hook line. Mid line. Name line. News one. News two.", style)
    assert out == "Hook line. Mid line. Name line. [excited] News one. News two."


def test_the_heygen_arabic_voice_fixes_the_qaf_and_the_doubled_s_in_gulf_1():
    """Founder 2026-12-11 ("fix the two"): «رح يلقط» came out «يلغط» (1:08), and «بيكسّرها» lost its doubled «سّ»
    (3:19). HeyGen strips vowel marks, so the doubled letter is written out; the founder chose a true (MSA) qaf, pinned
    in IPA, which HeyGen instant voices accept inline."""
    from pipeline.video.tts import arabic_said
    said = arabic_said("رح يلقط العربي. فالتوكنايزر بيكسّرها لقطع كتير.", {}, {})
    assert said == "رح <pron ipa=\"/jilqut/\">يلقط</pron> العربي. ف tokenizer بيكسسرها لقطع كتير."


def test_a_pause_after_a_full_stop_rides_with_the_sentence_before_it():
    """2026-12-11 Gulf 1 listen run: since sentences are voiced one by one (2026-12-09), a pause after a full stop
    became a sentence of its own, and HeyGen refuses it ("text must contain speech outside its break tags")."""
    from pipeline.video.tts import tagged_sentences
    b = '<break time="0.8s"/>'
    assert tagged_sentences(f"رح يلقط العربي. {b} بس لا.") == [f"رح يلقط العربي. {b}", "بس لا."]
    assert tagged_sentences(f"[excited] أول. {b} {b}") == [f"[excited] أول. {b} {b}"]
    assert tagged_sentences(f"{b} أول.") == [f"{b} أول."]


def test_a_new_english_respelling_makes_an_already_voiced_week_stale(tmp_path, monkeypatch):
    """2026-12-12: after "Koç" got a respelling, W50-en's voice.yaml must not read as current (the raw-text key
    was accepted, so the line would never have been voiced again)."""
    import yaml
    from pipeline.video import tts
    cfg = {"language": "en"}
    chunks = [{"id": "01-voice", "text": "Koç is buying a cooling company."}]
    monkeypatch.setattr(tts, "pronounced", lambda t: t)                     # voiced before the respelling existed
    f = tmp_path / "voice.yaml"
    f.write_text(yaml.safe_dump({"01-voice": {"text_sha": tts.text_sha(tts.pronounced(chunks[0]["text"]), None)}}), encoding="utf-8")
    assert tts.is_current(f, chunks, None, cfg)
    monkeypatch.setattr(tts, "pronounced", lambda t: t.replace("Koç", "Kotch"))   # the respelling is added
    assert not tts.is_current(f, chunks, None, cfg)


def test_a_line_on_heygens_own_link_is_copied_to_the_release(tmp_path):
    """HeyGen's link lasts a week (S2 ep 2 4K, 2026-12-25). A copy that fails keeps the link and the run goes on."""
    out = {"01-face": {"audio": "https://resource2.heygen.ai/x/id=1.wav", "text_sha": "a" * 16},
           "02-voice": {"audio": "https://github.com/o/r/releases/download/t/b.wav", "text_sha": "b" * 16},
           "03-voice": {"audio": "https://heygen-resources-prod.s3.amazonaws.com/3.wav?X-Amz-Expires=604800", "text_sha": "c" * 16}}

    def fetch(url, dest):
        if "/3.wav" in url:
            raise OSError("403")
        dest.write_bytes(b"x")
        return dest
    sent = []
    tts.keep_lines(out, tmp_path / "w", "W", "voice-W", lambda fs, tag: sent.append((fs[0].name, tag)) or {fs[0].name: "https://rel/1"}, fetch)
    assert sent == [("W-01-face-aaaaaaaa.wav", "voice-W")] and out["01-face"]["audio"] == "https://rel/1"
    assert out["02-voice"]["audio"].endswith("b.wav") and "amazonaws" in out["03-voice"]["audio"]


def test_a_sentence_whose_heygen_link_has_expired_is_voiced_again_alone(tmp_path):
    """S2 ep 2, 2027-01-01: a line changed beside sentences voiced over a week before. Only the sentence with the dead
    link is bought again, and every sentence of the line then has its copy on the release."""
    import requests
    import yaml
    cfg = {"video": {"heygen": {"voice_id": "V"}}}
    dest, said, sent = tmp_path / "W" / "voice.yaml", [], []
    own = "https://heygen-resources-prod.s3.amazonaws.com/"

    def speak(text, *a, **k):
        said.append(text)
        return f"{own}{len(said)}.wav", 1.0

    def fetch(url, d):
        if url in dead:
            r = requests.Response()
            r.status_code = 403
            raise requests.HTTPError("403", response=r)
        d.parent.mkdir(parents=True, exist_ok=True)
        d.write_bytes(b"x")
        return d

    def publish(files, tag):
        sent.extend(f.name for f in files)
        return {f.name: f"https://rel/{f.name}" for f in files}
    kw = dict(key="k", speak_fn=speak, fetch_fn=fetch, publish_fn=publish, join_fn=lambda fs, f: f.write_bytes(b"j") or 2.0)
    dead, kept = set(), {}
    chunks = [{"id": "01-voice", "text": "The campus is large. It opened in May. It serves many."}]
    tts.voice_week(chunks, cfg, dest, store_fn=lambda f, t: {}, **kw)
    kept = yaml.safe_load((dest.parent / "heygen_sentences.yaml").read_text(encoding="utf-8"))
    n = len(said)
    assert n > 1 and all(e["url"].startswith("https://rel/s-") for e in kept.values())
    # a store from before the copies: every entry on HeyGen's own link, one of them dead
    for i, e in enumerate(kept.values()):
        e["url"] = f"{own}old{i}.wav"
    dead = {f"{own}old0.wav"}
    dest.unlink()
    said.clear()
    tts.voice_week(chunks, cfg, dest, store_fn=lambda f, t: kept, **kw)
    assert len(said) == 1
    assert all(e["url"].startswith("https://rel/s-") for e in kept.values())
