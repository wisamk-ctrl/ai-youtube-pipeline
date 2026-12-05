import subprocess
from pathlib import Path

from pipeline.video import arabic_names, tts

NAMES = {"Abu Dhabi": "أبوظبي", "Mohammad Al Gergawi": "محمد القرقاوي", "Dubai": "دبي"}


def test_split_puts_each_listed_name_in_its_own_arabic_piece():
    got = arabic_names.split("Let's start in Abu Dhabi, then Dubai. Mohammad Al Gergawi says so.", NAMES)
    assert got == [("en", "Let's start in"), ("ar", "أبوظبي"), ("en", ", then"), ("ar", "دبي"),
                   ("en", "."), ("ar", "محمد القرقاوي"), ("en", "says so.")]


def test_split_whole_words_only_and_no_names_is_one_piece():
    assert arabic_names.split("Dubaian news", NAMES) == [("en", "Dubaian news")]
    assert arabic_names.split("Nothing here.", NAMES) == [("en", "Nothing here.")]


def test_the_signature_changes_the_cache_key_only_for_chunks_with_names():
    plain = arabic_names.split("Nothing here.", NAMES)
    named = arabic_names.split("In Dubai.", NAMES)
    assert arabic_names.signature(plain, "v", "m") == ""
    assert "دبي" in arabic_names.signature(named, "v", "m")


def test_the_main_text_keeps_its_cache_key_when_the_feature_is_off():
    assert tts._arabic_sig([("en", "x")], None) == ""
    assert tts._arabic_split("In Dubai.", None) == [("en", "In Dubai.")]


def _tone(path: Path, secs: float) -> None:
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency=440:duration={secs}",
                    str(path)], check=True)


def test_splice_joins_heygen_and_elevenlabs_pieces(tmp_path: Path):
    src = tmp_path / "src"
    src.mkdir()
    _tone(src / "en.mp3", 1.0)
    _tone(src / "ar.mp3", 0.5)

    class R:
        content = (src / "en.mp3").read_bytes()

        def raise_for_status(self):
            pass

    heard = []
    out, secs = arabic_names.splice([("en", "Hello"), ("ar", "دبي"), ("en", "bye")], tmp_path / "w",
                                    lambda t: heard.append(t) or "https://x/en.mp3",
                                    lambda t: heard.append(t) or (src / "ar.mp3").read_bytes(),
                                    fetch=lambda url, timeout: R())
    assert heard == ["Hello", "دبي", "bye"]
    assert out.exists() and 2.4 < secs < 2.8


def test_voice_week_splices_only_chunks_with_names(tmp_path: Path, monkeypatch):
    import yaml

    from pipeline.video import eleven_tts
    monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
    monkeypatch.setattr(arabic_names, "table", lambda path=None: NAMES)
    spliced = []

    def fake_splice(pieces, work, heygen_fn, eleven_fn, **kw):
        spliced.append(pieces)
        work.mkdir(parents=True, exist_ok=True)
        (work / "joined.mp3").write_bytes(b"mp3")
        return work / "joined.mp3", 3.0

    monkeypatch.setattr(arabic_names, "splice", fake_splice)
    monkeypatch.setattr(eleven_tts, "publish", lambda files, tag: {f.name: f"https://r/{tag}/{f.name}" for f in files})
    cfg = {"language": "en", "video": {"heygen": {"voice_id_en": "hv"},
                                       "elevenlabs": {"arabic_names": True, "names_voice_id": "ev"}}}
    chunks = [{"id": "01-voice", "text": "Plain English."}, {"id": "02-voice", "text": "Now to Dubai."}]
    dest = tmp_path / "2026-W50-en" / "voice.yaml"
    tts.voice_week(chunks, cfg, dest, key="hk", speak_fn=lambda *a, **k: ("https://heygen/a.wav", 1.5))
    data = yaml.safe_load(dest.read_text(encoding="utf-8"))
    assert data["01-voice"]["audio"] == "https://heygen/a.wav"
    assert data["02-voice"]["audio"].startswith("https://r/voice-2026-W50-en/")
    assert spliced == [[("en", "Now to"), ("ar", "دبي"), ("en", ".")]]


def test_a_voice_made_before_the_switch_is_not_current_for_chunks_with_names(tmp_path: Path, monkeypatch):
    import yaml
    monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
    monkeypatch.setattr(arabic_names, "table", lambda path=None: NAMES)
    chunks = [{"id": "01-voice", "text": "Now to Dubai."}]
    f = tmp_path / "voice.yaml"
    f.write_text(yaml.safe_dump({"01-voice": {"audio": "a", "text_sha": tts.text_sha(tts.pronounced("Now to Dubai."))}}))
    cfg = {"language": "en", "video": {"elevenlabs": {"arabic_names": True, "names_voice_id": "ev"}}}
    assert tts.is_current(f, chunks, None) is True          # the old check, without the settings
    assert tts.is_current(f, chunks, None, cfg) is False
