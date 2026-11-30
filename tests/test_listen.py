"""Listen first (2026-11-30): a change of voice is heard as audio before any video is made. W48-en took a
90-minute 4K render to find out the founder's name was said wrong."""
import shutil
import subprocess
from pathlib import Path

import pytest

from pipeline.video import listen

CHUNKS = [{"id": "01-face", "text": "Hi everyone."}, {"id": "02", "text": "Mira is new."}, {"id": "03", "text": "Thanks."}]


def test_only_lines_with_new_audio_are_listed():
    before = {"01-face": {"audio": "u1", "video": "v1"}, "02": {"audio": "u2"}}
    after = {"01-face": {"audio": "u1", "video": "v1"}, "02": {"audio": "u2b"}, "03": {"audio": "u3"}}
    assert listen.changed(before, after) == ["02", "03"]
    assert listen.changed({}, after) == ["01-face", "02", "03"]          # a first voicing: every line
    assert listen.changed(after, after) == []


def test_the_note_lists_each_line_and_its_words():
    after = {"02": {"audio": "u2b", "duration": 2.5}, "03": {"audio": "u3", "duration": 1.0}}
    note = listen.note(["02", "03"], after, CHUNKS, "2026-W48-en", "https://example.test/listen.mp3")
    assert "2 of 3 lines" in note and "https://example.test/listen.mp3" in note
    assert "`02` (2.5 s): Mira is new." in note and "`03` (1.0 s): Thanks." in note
    assert "Hi everyone" not in note
    assert "No line was voiced again" in listen.note([], after, CHUNKS, "2026-W48-en", "")


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_the_changed_lines_become_one_file_in_order(tmp_path):
    def fetch(url: str, dest: Path) -> Path:
        secs = {"u2b": "1.0", "u3": "0.5"}[url]
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100", "-t", secs,
                        "-f", "wav", str(dest)], check=True)
        return dest
    after = {"01-face": {"audio": "u1"}, "02": {"audio": "u2b"}, "03": {"audio": "u3"}}
    mp3 = listen.build(["02", "03"], after, tmp_path, gap=0.5, fetch=fetch)
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp3)],
                         capture_output=True, text=True, check=True).stdout
    assert mp3.suffix == ".mp3" and abs(float(out) - 2.5) < 0.2      # 1.0 + gap + 0.5 + gap
    assert listen.build([], after, tmp_path, fetch=fetch) is None
