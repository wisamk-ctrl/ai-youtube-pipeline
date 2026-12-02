"""Stock clips are encoded side by side (2026-12-02). The loop that chooses each shot's clip also encoded it, one
at a time: 434 to 472 s of a 4K render's visuals stage on GitHub (W48-en, 48 clips), with the cards still being
made for two minutes after the last shot. The clip is still chosen in shot order (no clip twice in an episode);
only its encode is handed to a pool, and the loop goes on choosing."""
import json
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from pipeline.post import visual_assets, visuals


def _chromium_ok() -> bool:
    try:
        with visual_assets.Renderer(64, 36):
            return True
    except Exception:
        return False


needs_tools = pytest.mark.skipif(not shutil.which("ffmpeg") or not _chromium_ok(), reason="needs ffmpeg and Chromium")
CFG = {"visuals": {"width": 320, "height": 180, "fps": 25}}


@pytest.fixture
def stock(tmp_path, monkeypatch):
    """A stock provider that hands every query its own local clip, in the order asked."""
    src = tmp_path / "src"
    src.mkdir()
    asked: list[str] = []

    def fetch(query, cache, used, search, min_width, min_seconds):
        k = len(asked)
        asked.append(query)
        clip = src / f"{k}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=320x180:r=25:d=4,hue=h={40 * k}",
                        "-pix_fmt", "yuv420p", str(clip)], check=True)
        used.add(str(100 + k))
        return clip, {"id": 100 + k, "url": f"https://stock/{100 + k}", "title": f"clip {k}"}
    monkeypatch.setattr(visual_assets, "stock_search", lambda cfg: ("pixabay", lambda q: []))
    monkeypatch.setattr(visual_assets, "prefetch_stock", lambda *a, **k: 0)
    monkeypatch.setattr(visual_assets, "fetch_stock", fetch)
    monkeypatch.setattr(visual_assets, "media_cache", lambda kind: tmp_path / "cache" / kind)
    monkeypatch.setattr(visual_assets, "library_clips", lambda path=None: [])
    monkeypatch.setenv("PIXABAY_API_KEY", "")
    return asked


def _shots(n: int) -> list:
    return [visuals.Shot("face", "", "", 0, 2)] + [visuals.Shot("visual", "stock", f"subject {k}", 2 + 2 * k, 4 + 2 * k)
                                                   for k in range(n)]


@needs_tools
def test_two_stock_clips_are_encoded_at_the_same_time(tmp_path, monkeypatch, stock):
    real, both = visual_assets.stock_clip, threading.Barrier(2, timeout=20)
    together = []

    def slow(*a, **k):
        try:
            both.wait()
            together.append(1)
        except threading.BrokenBarrierError:
            pass
        return real(*a, **k)
    monkeypatch.setattr(visual_assets, "stock_clip", slow)
    clips, _ = visual_assets.build(_shots(2), [], CFG, tmp_path / "week")
    assert len(together) == 2
    assert all(Path(clips[n]).exists() for n in (1, 2))


@needs_tools
def test_every_shot_keeps_its_own_clip_row_and_credit_and_is_kept_for_the_next_render(tmp_path, monkeypatch, stock):
    out = tmp_path / "week"
    shots = _shots(4)
    clips, credits = visual_assets.build(shots, [], CFG, out)
    assert stock == [f"subject {k}" for k in range(4)]                      # chosen in shot order
    rows = json.loads((out / "stock_used.json").read_text())
    assert [(r["shot"], r["id"], r["search"]) for r in rows] == [(k + 1, 100 + k, f"subject {k}") for k in range(4)]
    assert [c["id"] for c in credits] == [100, 101, 102, 103]
    assert len({Path(clips[n]).read_bytes() for n in range(1, 5)}) == 4      # four pictures, not one four times
    for n in range(1, 5):
        assert round(visual_assets_duration(clips[n]) * 25) >= 50
    kept = sorted(p.name for p in (out / "card_cache").glob("*.json"))
    assert len(kept) == 4
    assert {json.loads((out / "card_cache" / k).read_text())["id"] for k in kept} == {100, 101, 102, 103}
    made = []
    real = visual_assets.stock_clip
    monkeypatch.setattr(visual_assets, "stock_clip", lambda *a, **k: (made.append(1), real(*a, **k))[1])
    again = _shots(4)
    clips2, credits2 = visual_assets.build(again, [], CFG, out)
    assert not made and all("reused from the last render" in s.notes for s in again[1:])
    assert [c["id"] for c in credits2] == [100, 101, 102, 103]


def visual_assets_duration(path) -> float:
    from pipeline.post import edit
    return edit.duration(Path(path))


@needs_tools
def test_a_stock_encode_that_fails_becomes_a_house_shot_and_leaves_no_row(tmp_path, monkeypatch, stock):
    real = visual_assets.stock_clip

    def second_fails(src, *a, **k):
        if Path(src).name == "1.mp4":
            raise RuntimeError("ffmpeg said no")
        return real(src, *a, **k)
    monkeypatch.setattr(visual_assets, "stock_clip", second_fails)
    out = tmp_path / "week"
    shots = _shots(3)
    clips, credits = visual_assets.build(shots, [], CFG, out)
    assert all(Path(clips[n]).exists() and Path(clips[n]).stat().st_size > 0 for n in (1, 2, 3))
    assert "asset failed: ffmpeg said no" in shots[2].notes and shots[2].notes[-1].endswith("house network animation")
    rows = json.loads((out / "stock_used.json").read_text())
    assert [r["id"] for r in rows] == [100, 102]                             # the clip that was never shown is not listed
    assert [c["id"] for c in credits] == [100, 102]
    assert len(list((out / "card_cache").glob("*.json"))) >= 2
    kept_ids = {json.loads(p.read_text()).get("id") for p in (out / "card_cache").glob("*.json")}
    assert 101 not in kept_ids


@needs_tools
def test_one_worker_still_makes_every_clip(tmp_path, stock):
    cfg = {"visuals": dict(CFG["visuals"], stock={"encode_workers": 1})}
    clips, _ = visual_assets.build(_shots(3), [], cfg, tmp_path / "week")
    assert all(Path(clips[n]).exists() for n in (1, 2, 3))
