"""Cards are made side by side (2026-12-01). The cards stage was the largest part of a 4K render on GitHub's
machine (850 s of W48-en) and made its clips strictly one after another, on one of four processors."""
import shutil
import threading
from pathlib import Path

import pytest

from pipeline.post import visual_assets, visuals


class FakeRenderer:
    made: list = []

    def __init__(self):
        self.entered = self.left = None
        FakeRenderer.made.append(self)

    def __enter__(self):
        self.entered = threading.get_ident()
        return self

    def __exit__(self, *exc):
        self.left = threading.get_ident()


def test_two_cards_are_made_at_the_same_time():
    both = threading.Barrier(2, timeout=10)      # passes only when two jobs are inside it together
    pool = visual_assets.CardPool(2, None)
    try:
        jobs = [pool.submit(lambda r: both.wait()) for _ in range(2)]
        pool.drain()
    finally:
        pool.close()
    assert [j.error for j in jobs] == [None, None]


def test_each_worker_has_its_own_browser_opened_and_closed_on_its_own_thread():
    FakeRenderer.made = []
    seen = []
    both = threading.Barrier(2, timeout=10)

    def job(r):
        both.wait()
        seen.append((r, threading.get_ident()))

    pool = visual_assets.CardPool(2, FakeRenderer)
    try:
        for _ in range(2):
            pool.submit(job)
        pool.drain()
    finally:
        pool.close()
    assert len({id(r) for r, _ in seen}) == 2                       # Playwright's browser belongs to one thread
    assert all(r.entered == thread == r.left for r, thread in seen)
    assert threading.get_ident() not in {t for _, t in seen}


def test_a_failed_card_keeps_its_error_and_the_others_are_still_made():
    done = []
    pool = visual_assets.CardPool(2, None)
    try:
        bad = pool.submit(lambda r: 1 / 0)
        good = pool.submit(lambda r: done.append("ok"))
        pool.drain()
    finally:
        pool.close()
    assert isinstance(bad.error, ZeroDivisionError) and good.error is None and done == ["ok"]


def test_a_card_that_replaces_another_waits_for_it():
    order = []
    release = threading.Event()
    pool = visual_assets.CardPool(2, None)
    try:
        first = pool.submit(lambda r: (release.wait(10), order.append("first")))
        pool.submit(lambda r: order.append("second"), after=first)
        release.set()
        pool.drain()
    finally:
        pool.close()
    assert order == ["first", "second"]


def test_a_pool_that_made_nothing_starts_no_browser():
    FakeRenderer.made = []
    pool = visual_assets.CardPool(4, FakeRenderer)
    pool.drain()
    pool.close()
    assert FakeRenderer.made == []


def _chromium_ok() -> bool:
    try:
        with visual_assets.Renderer(64, 36):
            return True
    except Exception:
        return False


needs_tools = pytest.mark.skipif(not shutil.which("ffmpeg") or not _chromium_ok(), reason="needs ffmpeg and Chromium")


@needs_tools
def test_every_card_gets_its_own_content_when_made_side_by_side(tmp_path):
    """The cards are drawn after the loop has moved on to later shots: each must still be drawn from its own page."""
    cfg = {"visuals": {"width": 320, "height": 180, "fps": 25, "card_workers": 3}}
    shots = [visuals.Shot("face", "", "", 0, 2)]
    shots += [visuals.Shot("visual", "title", f"Title {k}", 2 + 2 * k, 4 + 2 * k) for k in range(5)]
    shots.append(visuals.Shot("visual", "number", "84% | of firms", 12, 14))
    clips, _ = visual_assets.build(shots, [], cfg, tmp_path)
    assert set(clips) == set(range(1, 7))
    assert all(Path(p).exists() and Path(p).stat().st_size > 0 for p in clips.values())
    assert len({Path(p).name for p in clips.values()}) == 6          # six different cards, six different clips
    one = dict(cfg, visuals=dict(cfg["visuals"], card_workers=1))
    alone, _ = visual_assets.build([visuals.Shot("face", "", "", 0, 2), visuals.Shot("visual", "title", "Title 3", 2, 4)],
                                   [], one, tmp_path / "alone")
    from pipeline.post import edit
    # the clip keyed as "Title 3" really shows Title 3: the same card made on its own has the same name and length
    assert Path(alone[1]).name == Path(clips[4]).name
    assert abs(edit.duration(Path(alone[1])) - edit.duration(Path(clips[4]))) < 0.05
    assert Path(alone[1]).read_bytes() == Path(clips[4]).read_bytes()


@needs_tools
def test_the_same_card_twice_in_an_episode_is_made_once(tmp_path, monkeypatch):
    made = []
    real = visual_assets.card_clip
    monkeypatch.setattr(visual_assets, "card_clip", lambda *a, **k: (made.append(1), real(*a, **k))[1])
    cfg = {"visuals": {"width": 320, "height": 180, "fps": 25}}
    shots = [visuals.Shot("face", "", "", 0, 2), visuals.Shot("visual", "title", "Chips", 2, 4),
             visuals.Shot("visual", "title", "Chips", 4, 6)]
    clips, _ = visual_assets.build(shots, [], cfg, tmp_path)
    assert len(made) == 1 and clips[1] == clips[2] and Path(clips[1]).exists()


@needs_tools
def test_a_card_that_fails_becomes_a_house_shot(tmp_path, monkeypatch):
    monkeypatch.setattr(visual_assets, "library_clips", lambda path=None: [])

    def broken(*a, **k):
        raise RuntimeError("ffmpeg said no")
    monkeypatch.setattr(visual_assets, "card_clip", broken)
    cfg = {"visuals": {"width": 320, "height": 180, "fps": 25}}
    shots = [visuals.Shot("face", "", "", 0, 2), visuals.Shot("visual", "title", "Chips", 2, 4)]
    clips, _ = visual_assets.build(shots, [], cfg, tmp_path)
    assert Path(clips[1]).exists()
    assert "asset failed: ffmpeg said no" in shots[1].notes
    assert shots[1].notes[-1].endswith("house network animation")


def test_a_held_card_is_scaled_once_before_the_hold(tmp_path, monkeypatch):
    """The hold repeats the card's last frame for the rest of the shot. Scaling after the hold converted that
    same frame about 195 times for a 6.5 s card; scaling first gives the same file for less work (measured
    2026-12-01: 13.0 to 11.4 core-seconds at 4K, 4.5 to 3.1 at 1080p, byte-identical clips)."""
    seen = []
    monkeypatch.setattr(visual_assets, "_ff", lambda *a: seen.append(a))
    visual_assets.card_clip(tmp_path, 30, 6.5, tmp_path / "c.mp4", 1920, 1080, 30)
    vf = seen[0][seen[0].index("-vf") + 1]
    assert vf.index("scale=3840:2160") < vf.index("tpad=") < vf.index("zoompan=")


@needs_tools
def test_a_house_shot_takes_only_a_library_clip_that_fits_the_line(tmp_path, monkeypatch):
    # 2026-12-01: in file order, a boardroom with a desk bell went under a Dubai cafe line
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.setattr(visual_assets, "library_clips", lambda path=None: [
        ("empty boardroom table, dark blue light", "https://x/a.mp4"), ("data center server racks", "https://x/b.mp4")])
    tried = []
    real_own = visual_assets.own_clip

    def own(payload, table, cache):
        if payload in ("empty boardroom table, dark blue light", "data center server racks"):
            tried.append(payload)
            return None
        return real_own(payload, table, cache)
    monkeypatch.setattr(visual_assets, "own_clip", own)
    cfg = {"visuals": {"width": 320, "height": 180, "fps": 25}}
    shots = [visuals.Shot("face", "", "", 0, 2), visuals.Shot("visual", "stock", "network nodes", 2, 4),
             visuals.Shot("visual", "stock", "Emirati men talking in a Dubai cafe", 4, 6),
             visuals.Shot("visual", "stock", "server racks in a data center", 6, 8)]
    visual_assets.build(shots, [], cfg, tmp_path)
    assert "empty boardroom table, dark blue light" not in tried
    assert tried == ["data center server racks"]


@needs_tools
def test_a_deliberate_house_shot_takes_no_library_clip(tmp_path, monkeypatch):
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.setattr(visual_assets, "library_clips", lambda path=None: [("coins falling, dark background, animation", "https://x/c.mp4")])
    tried = []
    real_own = visual_assets.own_clip

    def own(payload, table, cache):
        if payload.startswith("coins"):
            tried.append(payload)
            return None
        return real_own(payload, table, cache)
    monkeypatch.setattr(visual_assets, "own_clip", own)
    cfg = {"visuals": {"width": 320, "height": 180, "fps": 25}}
    shots = [visuals.Shot("face", "", "", 0, 2), visuals.Shot("visual", "motion", "house animation", 2, 4),
             visuals.Shot("visual", "motion", "house animation", 4, 6)]
    visual_assets.build(shots, [], cfg, tmp_path)
    assert tried == []
