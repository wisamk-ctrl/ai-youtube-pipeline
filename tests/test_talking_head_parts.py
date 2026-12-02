"""The talking head is put together from parts (2026-12-02). One encode drew the backdrop for the whole episode and
laid every face over it: 290 s of a 4K render on GitHub's machine (W48-en, 764 s, the face on screen for 8% of it).
The faces are now encoded on their own, the backdrop once as one second, and the parts are joined without encoding.
The file is the same file to everything that reads it: as long, the faces where they were, the backdrop between."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from pipeline.config import load_settings
from pipeline.video import voicefirst

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")


def _media(path: Path, hz: int, seconds: float, video: bool = False) -> None:
    args = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency={hz}:duration={seconds}"]
    if video:   # a bright moving picture, nothing like the dark backdrop
        args += ["-f", "lavfi", "-i", f"testsrc2=s=640x360:r=25:d={seconds}", "-shortest", "-c:v", "libx264", "-c:a", "aac"]
    subprocess.run(args + [str(path)], check=True)


def _luma(video: Path, at: float) -> tuple[float, int]:
    """Mean brightness of the frame at `at`, and how far its brightest pixel is from its darkest."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{at:.3f}", "-i", str(video), "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    return sum(raw) / len(raw), max(raw) - min(raw)


def _frames(video: Path) -> int:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                          "stream=nb_read_frames", "-of", "csv=p=0", str(video)], capture_output=True, text=True, check=True)
    return int(out.stdout.strip().strip(","))


@pytest.fixture
def week(tmp_path, monkeypatch):
    media = tmp_path / "media"
    media.mkdir()
    _media(media / "a.wav", 300, 2.0)
    _media(media / "b.wav", 500, 3.3)
    _media(media / "c.wav", 700, 1.5)
    _media(media / "fa.mp4", 300, 2.0, video=True)
    _media(media / "fc.mp4", 700, 1.5, video=True)
    files = {"https://r/a": "a.wav", "https://r/b": "b.wav", "https://r/c": "c.wav", "https://f/a": "fa.mp4", "https://f/c": "fc.mp4"}

    def fake_download(url, dest):
        shutil.copy(media / files[url], dest)
        return dest
    monkeypatch.setattr(voicefirst, "download", fake_download)
    cfg = load_settings()
    cfg["visuals"].update(width=320, height=180, fps=30)
    cfg["video"]["voicefirst"].update(lead_in=0, lead_out=0, tempo_en=1.0, tempo=1.0, tempo_ar=1.0)
    out = tmp_path / "week"
    out.mkdir()
    entries = [{"id": "01-face", "role": "face", "audio": "https://r/a", "video": "https://f/a", "duration": None},
               {"id": "02-voice", "role": "voice", "audio": "https://r/b", "video": "", "duration": None},
               {"id": "03-face", "role": "face", "audio": "https://r/c", "video": "https://f/c", "duration": None}]
    return entries, cfg, out


@needs_ffmpeg
def test_the_file_is_as_long_as_the_narration_with_the_faces_where_they_were(week):
    entries, cfg, out = week
    dest = voicefirst.assemble(entries, cfg, out)
    gap = cfg["video"]["voicefirst"]["gap_seconds"]
    total = 2.0 + 3.3 + 1.5 + 2 * gap
    assert _frames(dest) == round(total * 30)
    assert abs(voicefirst._duration(dest) - total) < 0.05
    spans = json.loads((out / "face_spans.json").read_text())
    a, b = spans[1]["start"], spans[1]["end"]
    assert _luma(dest, 1.0)[0] > 60 and _luma(dest, a + 0.5)[0] > 60          # the two faces
    for at in (2.2, 3.5, 5.2, a - 0.1):                                         # between them: the flat backdrop
        mean, spread = _luma(dest, at)
        assert mean < 30 and spread <= 2
    assert _luma(dest, a + 0.1)[0] > 60 and _luma(dest, b - 0.1)[0] > 60        # the face from its first frame to its last
    streams = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "json", str(dest)],
                             capture_output=True, text=True, check=True).stdout
    kinds = {s["codec_type"]: float(s["duration"]) for s in json.loads(streams)["streams"]}
    assert abs(kinds["audio"] - total) < 0.05 and abs(kinds["video"] - total) < 0.05


@needs_ffmpeg
def test_the_backdrop_is_encoded_once_not_for_every_second(week, monkeypatch):
    entries, cfg, out = week
    encoded = []
    real = voicefirst._run

    def spy(*args):
        if "libx264" in args:
            encoded.append(int(args[args.index("-frames:v") + 1]) if "-frames:v" in args else 10 ** 9)
        return real(*args)
    monkeypatch.setattr(voicefirst, "_run", spy)
    voicefirst.assemble(entries, cfg, out)
    faces = round(2.0 * 30) + round(1.5 * 30)
    assert sum(encoded) <= faces + 3 * 30          # the faces, one second of backdrop and the odd frames of each gap


@needs_ffmpeg
def test_a_lead_in_still_holds_the_first_face(week):
    entries, cfg, out = week
    cfg["video"]["voicefirst"].update(lead_in=1.0, lead_out=0.5)
    dest = voicefirst.assemble(entries, cfg, out)
    gap = cfg["video"]["voicefirst"]["gap_seconds"]
    assert _frames(dest) == round((1.0 + 2.0 + 3.3 + 1.5 + 2 * gap + 0.5) * 30)
    first, later = _luma(dest, 0.1), _luma(dest, 0.8)
    assert first[0] > 60 and abs(first[0] - later[0]) < 0.5        # held still before the first word
    assert _luma(dest, 3.3)[0] < 30                                  # then the backdrop, a second later than before


@needs_ffmpeg
def test_a_voice_only_episode_is_all_backdrop(week):
    entries, cfg, out = week
    dest = voicefirst.assemble([entries[1]], cfg, out)
    assert _frames(dest) == round(3.3 * 30)
    assert _luma(dest, 0.0)[1] <= 2 and _luma(dest, 3.2)[1] <= 2


@needs_ffmpeg
def test_parts_that_fail_fall_back_to_the_single_encode(week, monkeypatch, caplog):
    entries, cfg, out = week

    def broken(*a, **k):
        raise RuntimeError("no parts today")
    monkeypatch.setattr(voicefirst, "_picture_from_parts", broken)
    dest = voicefirst.assemble(entries, cfg, out)
    assert _luma(dest, 1.0)[0] > 60 and _luma(dest, 3.5)[0] < 30
    assert "no parts today" in caplog.text
