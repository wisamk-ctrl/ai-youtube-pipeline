"""The kept transcript follows what went into the talking head, not its bytes (2026-12-02). heard.json was keyed
by the sha256 of talking_head.mp4, and voice-first assembly encodes that file again on every run. One GitHub
machine in five wrote other bytes for the same picture and sound (W48-en, run 46721619366), so the transcript
was missed and Whisper ran for 208 s. The assembly now names its voice (the chunk recordings and the settings
that place them) in talking_head.source.txt, and the transcript is kept under that name."""
import json
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

from pipeline.config import load_settings
from pipeline.post import subtitles
from pipeline.post.subtitles import transcribe_words
from pipeline.video import voicefirst

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")


@pytest.fixture
def whisper(monkeypatch):
    calls = []

    class WhisperModel:
        def __init__(self, size, **_):
            pass

        def transcribe(self, path, **_):
            calls.append(path)
            seg = types.SimpleNamespace(words=[types.SimpleNamespace(start=0.0, end=0.4, word=" hello")])
            return iter([seg]), types.SimpleNamespace(language="ar", language_probability=0.99)

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=WhisperModel))
    return calls


def _video(path: Path, seconds: float = 2.0, crf: int = 30) -> Path:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=160x90:r=10:d={seconds}",
                    "-f", "lavfi", "-i", f"sine=d={seconds}", "-shortest", "-c:v", "libx264", "-crf", str(crf),
                    "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


def _note(folder: Path, voice: str, seconds: float = 2.0, head: str = "voice-first assemble") -> None:
    (folder / "talking_head.source.txt").write_text(
        f"{head}\n01: https://r/a\n{json.dumps({'duration': seconds, 'voice': voice})}\n", encoding="utf-8")


@needs_ffmpeg
def test_other_bytes_for_the_same_voice_find_the_kept_transcript(tmp_path, whisper):
    video = _video(tmp_path / "talking_head.mp4", crf=30)
    _note(tmp_path, "abc")
    first = transcribe_words(video, "small")
    before = video.read_bytes()
    _video(video, crf=40)                                   # the same assembly on another machine
    assert video.read_bytes() != before
    assert transcribe_words(video, "small") == first and len(whisper) == 1


@needs_ffmpeg
def test_another_voice_is_transcribed_again(tmp_path, whisper):
    video = _video(tmp_path / "talking_head.mp4")
    _note(tmp_path, "abc")
    transcribe_words(video, "small")
    _note(tmp_path, "abd")                                  # a line was voiced again
    transcribe_words(video, "small")
    assert len(whisper) == 2


@needs_ffmpeg
def test_a_note_that_is_not_about_this_video_is_not_trusted(tmp_path, whisper):
    """A talking head put there by another route, or one of another length, goes by its own bytes."""
    video = _video(tmp_path / "talking_head.mp4", seconds=2.0)
    _note(tmp_path, "abc", seconds=2.0)
    transcribe_words(video, "small")
    _video(video, seconds=3.0)                              # replaced; the note still says two seconds
    transcribe_words(video, "small")
    assert len(whisper) == 2
    _note(tmp_path, "abc", seconds=3.0, head="manual import")
    assert subtitles.voice_name(video) is None
    other = _video(tmp_path / "talking_head.repaired.mp4", seconds=3.0)
    assert subtitles.voice_name(other) is None              # the note is talking_head.mp4's alone


@needs_ffmpeg
def test_a_transcript_kept_under_the_bytes_is_still_found(tmp_path, whisper):
    """The artifacts made before this change hold the transcript under the file's bytes: no Whisper pass on the
    first run after it, and none on a machine that writes other bytes after that."""
    video = _video(tmp_path / "talking_head.mp4", crf=30)
    transcribe_words(video, "small")                        # no note yet: kept under the bytes
    _note(tmp_path, "abc")
    transcribe_words(video, "small")
    _video(video, crf=40)
    transcribe_words(video, "small")
    assert len(whisper) == 1


def _entries() -> list[dict]:
    return [{"id": "01", "role": "voice", "audio": "https://r/a", "video": "", "duration": None},
            {"id": "02", "role": "voice", "audio": "https://r/b", "video": "", "duration": None}]


def test_the_voice_is_named_by_the_recordings_and_the_settings_that_place_them(tmp_path):
    a, b = tmp_path / "a.mp3", tmp_path / "b.mp3"
    a.write_bytes(b"one")
    b.write_bytes(b"two")
    cfg = {"language": "en", "video": {"voicefirst": {"gap_seconds": 0.25, "tempo_en": 0.95}}}
    name = voicefirst.voice_name(_entries(), [a, b], cfg)
    assert name and name == voicefirst.voice_name(_entries(), [a, b], cfg)
    wide = dict(cfg, visuals={"width": 3840, "height": 2160})           # the picture's size is not the voice
    assert voicefirst.voice_name(_entries(), [a, b], wide) == name
    b.write_bytes(b"two again")                                         # a line voiced again, at the same address
    assert voicefirst.voice_name(_entries(), [a, b], cfg) != name
    b.write_bytes(b"two")
    for change in ({"gap_seconds": 0.3}, {"tempo_en": 0.9}, {"lead_in": 1.0}, {"pace_ends": 0.9}):
        other = {"language": "en", "video": {"voicefirst": {"gap_seconds": 0.25, "tempo_en": 0.95, **change}}}
        assert voicefirst.voice_name(_entries(), [a, b], other) != name
    assert voicefirst.voice_name(_entries()[::-1], [b, a], cfg) != name  # the order of the lines
    own = [dict(_entries()[0], clean=True), _entries()[1]]               # the founder's read is edited by ear:
    assert voicefirst.voice_name(own, [a, b], cfg) is None               # that file goes by its bytes


@needs_ffmpeg
def test_a_preview_and_the_4k_render_share_one_transcript(tmp_path, monkeypatch, whisper):
    media = tmp_path / "media"
    media.mkdir()
    for name, hz, secs in (("a.wav", 300, 1.5), ("b.wav", 500, 2.0)):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency={hz}:duration={secs}",
                        str(media / name)], check=True)

    def fake_download(url, dest):
        shutil.copy(media / (url.rsplit("/", 1)[1] + ".wav"), dest)
        return dest
    monkeypatch.setattr(voicefirst, "download", fake_download)
    cfg = load_settings()
    out = tmp_path / "week"
    out.mkdir()
    cfg["visuals"].update(width=320, height=180)
    small = voicefirst.assemble(_entries(), cfg, out)
    words = transcribe_words(small)
    before = small.read_bytes()
    cfg["visuals"].update(width=640, height=360)
    big = voicefirst.assemble(_entries(), cfg, out)
    assert big.read_bytes() != before
    assert transcribe_words(big) == words and len(whisper) == 1
    shutil.copy(media / "a.wav", media / "b.wav")           # the second line voiced again
    transcribe_words(voicefirst.assemble(_entries(), cfg, out))
    assert len(whisper) == 2
