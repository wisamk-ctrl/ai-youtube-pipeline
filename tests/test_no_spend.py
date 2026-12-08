"""A test run spends nothing (2026-12-08: two W49-en timing tests re-voiced three chunks and emptied the HeyGen
wallet). With NO_SPEND set, every paid call stops before its request is sent, with a message that says why."""
from pathlib import Path

import pytest
import yaml

from pipeline import spend
from pipeline.post import sfx
from pipeline.video import eleven_tts, faces, tts


class _Http:
    def __init__(self):
        self.calls = []

    def post(self, *a, **kw):
        self.calls.append(a)
        raise AssertionError("a paid request was sent")


@pytest.fixture
def no_spend(monkeypatch):
    monkeypatch.setenv("NO_SPEND", "1")
    return _Http()


def test_heygen_speech_is_refused(no_spend):
    with pytest.raises(spend.NoSpend, match="HeyGen speech"):
        tts.speak("hello", "v", "en", "k", http=no_spend)
    assert not no_spend.calls


def test_elevenlabs_speech_is_refused(no_spend):
    with pytest.raises(spend.NoSpend, match="ElevenLabs speech"):
        eleven_tts.speak("hello", "v", "k", {}, http=no_spend)
    assert not no_spend.calls


def test_face_clip_is_refused(no_spend):
    with pytest.raises(spend.NoSpend, match="face clip"):
        faces.make_face("https://x/i.png", "https://x/a.mp3", "k", http=no_spend)
    assert not no_spend.calls


def test_sound_effect_is_refused_but_a_kept_one_is_fine(no_spend, tmp_path):
    (tmp_path / "kept.wav").write_bytes(b"x")
    assert sfx.generate([{"name": "kept", "prompt": "p"}], tmp_path, "k", http=no_spend) == [tmp_path / "kept.wav"]
    with pytest.raises(spend.NoSpend, match="sound effect"):
        sfx.generate([{"name": "new", "prompt": "p"}], tmp_path, "k", http=no_spend)
    assert not no_spend.calls


def test_without_the_flag_calls_go_out(monkeypatch):
    monkeypatch.delenv("NO_SPEND", raising=False)
    spend.guard("anything")                      # no error
    monkeypatch.setenv("NO_SPEND", "")
    spend.guard("anything")                      # empty means off (the workflow sets '' outside test runs)


def test_weekly_test_runs_set_no_spend():
    wf = yaml.safe_load((Path(__file__).parent.parent / ".github/workflows/weekly.yml").read_text(encoding="utf-8"))
    assert wf["jobs"]["render"]["env"]["NO_SPEND"] == "${{ inputs.test_run && '1' || '' }}"
