"""ElevenLabs narration for the voice-first route (pipeline/video/eleven_tts.py, founder 2026-11-26)."""
import base64
import shutil
import subprocess

import pytest
import yaml

from pipeline.video import eleven_tts as el
from pipeline.video.tts import is_current

AL = {"characters": list("Hi there <break time=\"1.0s\" /> now"),
      "character_start_times_seconds": [i * 0.1 for i in range(40)],
      "character_end_times_seconds": [i * 0.1 + 0.08 for i in range(40)]}


def test_words_from_character_timings_drop_break_tags():
    words = el.words_from_alignment(AL)
    assert [w["word"] for w in words] == ["Hi", "there", "now"]
    assert words[0]["start"] == 0.0 and words[1]["start"] == 0.3


def test_breaks_capped_at_three_seconds():
    assert el.ssml_breaks('a <break time="4.5s"/> b') == 'a <break time="3.0s" /> b'


class Resp:
    def __init__(self, code, data=None):
        self.status_code, self._d, self.text, self.headers = code, data, str(data), {}

    def json(self):
        return self._d


def test_speak_retries_a_rate_limit_then_returns_audio_and_words():
    calls = []

    class HTTP:
        def post(self, url, **kw):
            calls.append(kw["json"])
            return Resp(429) if len(calls) == 1 else Resp(200, {"audio_base64": base64.b64encode(b"mp3").decode(),
                                                               "alignment": AL})
    mp3, secs, words = el.speak("Hi there", "v", "k", {"model_id": "m", "stability": 0.5}, HTTP(), lambda s: None)
    assert mp3 == b"mp3" and round(secs, 2) == 3.98 and words[0]["word"] == "Hi"
    assert calls[0]["model_id"] == "m" and calls[0]["voice_settings"] == {"stability": 0.5}


def test_voice_week_writes_a_voice_file_the_assembler_accepts(tmp_path):
    chunks = [{"id": "01-face", "role": "face", "text": "Hello."}, {"id": "02-voice", "role": "voice", "text": "More."}]
    cfg = {"video": {"elevenlabs": {"voice_id": "v"}}}
    dest = el.voice_week(chunks, cfg, tmp_path / "voice.yaml", "2026-X1", key="k",
                         speak_fn=lambda t, v, k, s, **kw: (b"x", 1.5, [{"word": t, "start": 0, "end": 1}]),
                         publish_fn=lambda files, tag: {f.name: f"https://gh/{tag}/{f.name}" for f in files})
    data = yaml.safe_load(dest.read_text(encoding="utf-8"))
    assert data["01-face"]["audio"].startswith("https://gh/voice-2026-X1/2026-X1-01-face-")
    assert data["02-voice"]["duration"] == 1.5 and data["02-voice"]["words"][0]["word"] == "More."
    assert is_current(dest, chunks)
    from pipeline.video.voicefirst import load_voice
    entries = load_voice(dest, chunks)
    assert entries[0]["role"] == "voice" and entries[1]["words"][0][2] == "More."   # no face video yet: narration


SCRIPT = """[Section: ا]
[Visual: stock lab]
بس كيو سي آر آي{QCRI}، معهد الأبحاث القطري، بيقول إنه العربي قليل. [Pause]
[Visual: title لوحة]
وعلى لوحة ترتيب الموديلات العربية المفتوحة{Open Arabic LLM Leaderboard} في منافسة.
[Visual: stock office]
وبعدين وكيو سي آر آي نزّلت فنار{Fanar}، وفنار صار مفتوح.
"""


def test_arabic_spelled_names_become_latin_for_the_trained_voice():
    """Founder 2026-12-06 ("Keep Latin names"): in an ElevenLabs week the voice gets the Latin name from the
    script's braces at every mention; the script, and so the subtitles, keep the Arabic spelling."""
    from pipeline.script_format import latin_name_map
    names = latin_name_map(SCRIPT)
    assert names == {"كيو سي آر آي": "QCRI", "فنار": "Fanar"}     # a translated term is not a name: it stays Arabic
    assert el.respell("وبعدين وكيو سي آر آي نزّلت فنار، وفنار صار مفتوح.", names) == \
        "وبعدين و QCRI نزّلت Fanar، و Fanar صار مفتوح."


def test_voice_week_speaks_the_latin_names(tmp_path):
    said = []
    chunks = [{"id": "01-voice", "role": "voice", "text": "بس كيو سي آر آي بيقول."}]
    el.voice_week(chunks, {"video": {"elevenlabs": {"voice_id": "v"}}}, tmp_path / "voice.yaml", "2026-X1", key="k",
                  speak_fn=lambda t, v, k, s, **kw: (said.append(t), (b"x", 1.0, [{"word": t, "start": 0, "end": 1}]))[1],
                  publish_fn=lambda files, tag: {f.name: f"https://gh/{tag}/{f.name}" for f in files},
                  names={"كيو سي آر آي": "QCRI"})
    assert said == ["بس QCRI بيقول."]


def test_a_joined_prefix_is_not_part_of_the_name():
    from pipeline.script_format import latin_name_map
    assert latin_name_map("الخارجية، وأدنوك{ADNOC}، وفنار{Fanar}.") == {"أدنوك": "ADNOC", "فنار": "Fanar"}


def test_the_voice_step_hands_the_names_to_the_trained_voice():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "run_pipeline.py").read_text(encoding="utf-8")
    assert "names=names" in src and "latin_name_map(" in src


def test_a_busy_voice_service_is_waited_for_not_given_up_on():
    """2026-12-06: 19 weeks voiced at once; ElevenLabs allows 5 requests at a time and refused 14 (HTTP 429)."""
    import base64
    waits, answers = [], [Resp(429, {"detail": "concurrent_limit_exceeded"})] * 8 + [
        Resp(200, {"audio_base64": base64.b64encode(b"mp3").decode(), "alignment": AL})]

    class HTTP:
        def post(self, *a, **k):
            return answers.pop(0)
    mp3, _, _ = el.speak("Hi there", "v", "k", {"model_id": "m"}, HTTP(), waits.append)
    assert mp3 == b"mp3" and len(waits) == 8 and max(waits) <= 63 and sum(waits) > 300


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="needs ffmpeg")
def test_a_sentence_starts_where_its_recording_starts_not_where_the_service_said(tmp_path):
    """TAMM Short, 2026-12-26: the service reported some sentences 0.08 s longer than their recording. Over 33
    sentences the captions ran 1.1 s late, and the Short, cut by them, lost its first words and its last."""
    tone = tmp_path / "tone.mp3"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=r=44100:d=1", "-ac", "1",
                    "-b:a", "128k", str(tone)], check=True)
    dest = tmp_path / "voice.yaml"
    el.voice_week([{"id": "01-voice", "role": "voice", "text": "One. Two. Three. Four."}],
                  {"video": {"elevenlabs": {"voice_id": "v"}}}, dest, "2026-W50", key="k", style={},
                  speak_fn=lambda t, v, k, s, **kw: (tone.read_bytes(), 1.5, [{"word": t, "start": 0.0, "end": 1.0}]),
                  publish_fn=lambda files, tag: {f.name: f"https://gh/{tag}/{f.name}" for f in files})
    chunk = yaml.safe_load(dest.read_text(encoding="utf-8"))["01-voice"]
    assert [w["start"] for w in chunk["words"]] == pytest.approx([0, 1.12, 2.24, 3.36], abs=0.09)
    assert chunk["words"][-1]["end"] <= chunk["duration"] + 0.05


def test_a_common_word_never_takes_a_numbered_products_name():
    """S2 ep 2 Arabic, 2026-12-27: «جي فورتي تو كلاود{G42 Cloud}» turned every «كلاود» into "G42 Cloud"."""
    from pipeline.script_format import latin_name_map
    names = latin_name_map("التلاتة هم جي فورتي تو كلاود{G42 Cloud}، ومعهم فالكون فورتي بي{Falcon 40B}.")
    assert "كلاود" not in names and "G42 Cloud" not in names.values()
    assert names["فالكون فورتي بي"] == "Falcon 40B"
