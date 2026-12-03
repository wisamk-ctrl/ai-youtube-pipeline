"""The cover's JPEG copy is made in the render, where ffmpeg is (2026-12-03), and never stops a Short."""
import shutil
import subprocess

import pytest

from pipeline.post import short_cover


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_the_cover_gets_a_jpeg_beside_it(tmp_path):
    png = tmp_path / "short_01_cover.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=108x192", "-frames:v", "1", str(png)], check=True)
    jpg = short_cover.jpeg_copy(png)
    assert jpg == tmp_path / "short_01_cover.jpg" and jpg.stat().st_size > 0


def test_no_ffmpeg_or_a_bad_picture_leaves_the_cover_alone(tmp_path, monkeypatch):
    png = tmp_path / "c.png"
    png.write_text("not a picture")
    assert short_cover.jpeg_copy(png) is None
    monkeypatch.setenv("PATH", str(tmp_path))
    assert short_cover.jpeg_copy(png) is None
