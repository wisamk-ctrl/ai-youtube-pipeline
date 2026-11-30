"""Labels on the native-4K publish render (2026-11-29: they were drawn 1920 wide on a 3840 picture)."""
import shutil
import subprocess

import pytest

from pipeline.post import overlays


def _clip(path, size):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=black:s={size}:d=0.2:r=5",
                    "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_label_scale_follows_the_picture(tmp_path):
    assert overlays.label_scale(_clip(tmp_path / "hd.mp4", "1920x1080")) == 1.0
    assert overlays.label_scale(_clip(tmp_path / "uhd.mp4", "3840x2160")) == 2.0
    assert abs(overlays.label_scale(_clip(tmp_path / "draft.mp4", "1280x720")) - 2 / 3) < 1e-9   # the 720p draft
    assert overlays.label_scale(tmp_path / "missing.mp4") == 1.0


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_labels_are_rendered_at_the_picture_size(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(overlays, "plan_cards", lambda *a, **k: [])
    monkeypatch.setattr(overlays, "guide_cards", lambda *a, **k: [])
    monkeypatch.setattr(overlays, "disclosure_card", lambda cards, d, out, spans=None: overlays.Card(
        overlays.Cue("onscreen", "x", 0, 0.0), 1.0, 2.0, out / "d.png"))
    monkeypatch.setattr(overlays, "render_card", lambda text, png, kind, scale=1.0, **k: seen.append(scale))
    monkeypatch.setattr(overlays, "overlay", lambda video, cards, dest, enc=None: dest)
    overlays.run_overlays(_clip(tmp_path / "uhd.mp4", "3840x2160"), "", {"scripting": {"words_per_minute": 150}}, tmp_path)
    assert seen == [2.0]
