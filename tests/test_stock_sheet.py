"""stock_used.json times are on the edit's timeline; the sting after the cold open shifts the final cut
(2026-12-01: a review named the wrong clips, 5.5 s off)."""
import json
import shutil
import subprocess

import pytest

from pipeline.post.stock_sheet import final_times, write_stock_sheet


def test_times_after_the_sting_move_by_its_length():
    rows = [{"id": "a", "start": 2.0, "end": 5.0}, {"id": "b", "start": 30.0, "end": 34.0}]
    got = final_times(rows, (25.0, 5.5))
    assert (got[0]["final_start"], got[1]["final_start"], got[1]["final_end"]) == (2.0, 35.5, 39.5)
    assert final_times(rows, None)[1]["final_start"] == 30.0


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_the_sheet_has_a_frame_per_clip(tmp_path):
    video = tmp_path / "final.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=10:duration=12",
                    str(video)], check=True)
    (tmp_path / "stock_used.json").write_text(json.dumps(
        [{"id": "pixabay_1", "start": 1, "end": 3}, {"id": "pixabay_2", "start": 6, "end": 8}]))
    sheet = write_stock_sheet(tmp_path, video, (4.0, 2.0))
    assert sheet and sheet.exists() and len(list((tmp_path / "stock_sheet").glob("*.jpg"))) == 2
    assert json.loads((tmp_path / "stock_used.final.json").read_text())[1]["final_start"] == 8.0


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_frames_from_an_earlier_render_are_not_kept(tmp_path):
    video = tmp_path / "final.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=10:duration=6",
                    str(video)], check=True)
    (tmp_path / "stock_sheet").mkdir()
    for n in range(5):
        (tmp_path / "stock_sheet" / f"{n:03d}.jpg").write_bytes(b"old")
    (tmp_path / "stock_used.json").write_text(json.dumps([{"id": "pixabay_1", "start": 1, "end": 3}]))
    write_stock_sheet(tmp_path, video, None)
    assert len(list((tmp_path / "stock_sheet").glob("*.jpg"))) == 1
