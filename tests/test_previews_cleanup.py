import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "previews_cleanup", Path(__file__).resolve().parents[1] / "scripts" / "previews_cleanup.py")
pc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pc)


def test_only_media_outside_lab_leave_the_branch(tmp_path):
    for p in ["2026-W49.mp4", "2026-W49-files/short_01.mp4", "2026-W49-files/listen.MP3", "voice/x.wav",
              "lab/test.mp4", "2026-W49-files/card.jpg", "2026-W49.md", ".git/objects/a.mp4"]:
        (tmp_path / p).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / p).write_bytes(b"x")
    assert pc.to_move(tmp_path) == ["2026-W49-files/listen.MP3", "2026-W49-files/short_01.mp4", "2026-W49.mp4",
                                    "voice/x.wav"]


def test_a_name_already_on_the_release_is_not_uploaded_again():
    up, there = pc.plan(["2026-W50-en.mp4", "2026-W50-en-files/short_01.mp4", "2026-W49.mp4"],
                        {"2026-W50-en.mp4", "2026-W50-en-files.short_01.mp4"})
    assert up == ["2026-W49.mp4"]
    assert there == ["2026-W50-en.mp4", "2026-W50-en-files/short_01.mp4"]
