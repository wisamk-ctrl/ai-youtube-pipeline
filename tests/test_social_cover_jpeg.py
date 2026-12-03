"""A cover's JPEG copy is optional: a posting job with no ffmpeg still posts (2026-12-03). The copy was made
with a bare call to ffmpeg, the breaking-post job has none, and two breaking Shorts were not posted."""
import importlib.util
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("social_script", ROOT / "scripts" / "social.py")
social_script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(social_script)


def test_no_ffmpeg_is_a_reason_not_a_crash(tmp_path, monkeypatch):
    def missing(*a, **k):
        raise FileNotFoundError(2, "No such file or directory", "ffmpeg")
    monkeypatch.setattr(social_script.subprocess, "run", missing)
    why = social_script.cover_jpeg(tmp_path / "c.png", tmp_path / "c.jpg")
    assert why and "ffmpeg could not be run" in why


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_a_cover_becomes_a_jpeg_and_a_bad_one_says_why(tmp_path):
    png = tmp_path / "c.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=108x192", "-frames:v", "1", str(png)], check=True)
    assert social_script.cover_jpeg(png, tmp_path / "c.jpg") is None and (tmp_path / "c.jpg").stat().st_size > 0
    (tmp_path / "bad.png").write_text("not a picture")
    assert social_script.cover_jpeg(tmp_path / "bad.png", tmp_path / "bad.jpg")
