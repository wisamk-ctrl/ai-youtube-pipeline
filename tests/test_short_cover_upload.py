"""A Short's cover goes to YouTube when the Short is published (founder 2026-12-02: Studio takes an uploaded 9:16
image for a Short). The cover must never cost us the Short, and a cover that was not set must say so."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from pipeline.publish import social
from pipeline.publish import youtube_upload as yu


class _Call:
    def __init__(self, yt, kw):
        self.yt, self.kw = yt, kw

    def execute(self):
        if self.yt.fail:
            raise RuntimeError(self.yt.fail)
        self.yt.set.append(self.kw)
        return {}


class _Thumbs:
    def __init__(self, yt):
        self.yt = yt

    def set(self, **kw):
        return _Call(self.yt, kw)


class FakeYT:
    def __init__(self, fail: str = ""):
        self.fail, self.set = fail, []

    def thumbnails(self):
        return _Thumbs(self)


def _cover(tmp_path, name="short_01_cover.png", size=1000):
    p = tmp_path / name
    p.write_bytes(b"x" * size)
    return p


def test_the_cover_is_sent_for_the_short(tmp_path, monkeypatch):
    monkeypatch.setattr(yu, "_media", lambda path, *a, **k: str(path))
    yt, cover = FakeYT(), _cover(tmp_path)
    assert yu.set_short_cover(yt, "VID", cover) == "set"
    assert yt.set == [{"videoId": "VID", "media_body": str(cover)}]


def test_a_refused_cover_is_reported_and_never_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(yu, "_media", lambda path, *a, **k: str(path))
    assert yu.set_short_cover(FakeYT(fail="forbidden"), "VID", _cover(tmp_path)).startswith("refused: forbidden")


def test_no_cover_and_an_oversize_cover_are_said_not_sent(tmp_path, monkeypatch):
    monkeypatch.setattr(yu, "_media", lambda path, *a, **k: str(path))
    yt = FakeYT()
    assert yu.set_short_cover(yt, "VID", None) == "no cover"
    assert yu.set_short_cover(yt, "VID", tmp_path / "gone.png") == "no cover"
    assert yu.set_short_cover(yt, "VID", _cover(tmp_path, size=yu.THUMB_MAX + 1)) == "over 2 MB"
    assert yt.set == []


CFG = {"publish": {"shorts": {"enabled": True}, "hashtags_en": ["#AI"], "tags_en": ["AI"]},
       "social": {"days": [0, 2, 4], "hour_utc": 15, "require_approval": True}}


def _week(tmp_path, covers=("short_01_cover.png", "")):
    out = tmp_path / "2026-W45-en"
    (out / "shorts").mkdir(parents=True)
    meta = []
    for n, c in enumerate(covers, 1):
        (out / "shorts" / f"short_{n:02d}.mp4").write_bytes(b"v")
        if c:
            (out / "shorts" / c).write_bytes(b"x")
        meta.append({"title": f"Clip {n}", "file": f"short_{n:02d}.mp4", **({"cover": c} if c else {})})
    (out / "shorts" / "shorts.json").write_text(json.dumps(meta))
    return out


def test_an_episodes_shorts_each_get_their_cover_and_say_how_it_went(tmp_path, monkeypatch):
    monkeypatch.setattr(yu, "_media", lambda path, *a, **k: str(path))
    ids = iter(["A", "B"])
    monkeypatch.setattr(yu, "_insert", lambda yt, body, f, **_k: next(ids))
    yt, out = FakeYT(), _week(tmp_path)
    done = yu.upload_shorts(out, "EP", CFG, datetime(2026, 11, 15, 14, tzinfo=timezone.utc), yt)
    assert [d["cover"] for d in done] == ["set", "no cover"]
    assert yt.set == [{"videoId": "A", "media_body": str(out / "shorts" / "short_01_cover.png")}]


def test_the_queue_carries_each_covers_file_and_link(tmp_path):
    new = social.plan_week(_week(tmp_path), CFG, [], lambda f: f"https://x/{f}",
                           datetime(2026, 11, 15, 10, tzinfo=timezone.utc))
    assert new[0]["cover"] == "2026-W45-en-short-01-cover.png"
    assert new[0]["cover_url"] == "https://x/2026-W45-en-short-01-cover.png"
    assert "cover" not in new[1] and "cover_url" not in new[1]


def test_a_cover_named_but_missing_is_not_queued(tmp_path):
    out = _week(tmp_path)
    (out / "shorts" / "short_01_cover.png").unlink()
    new = social.plan_week(out, CFG, [], lambda f: f, datetime(2026, 11, 15, 10, tzinfo=timezone.utc))
    assert "cover" not in new[0]


def test_an_oversize_png_cover_is_sent_as_its_jpeg_copy(tmp_path, monkeypatch):
    """Footage covers are photos: the PNG can pass 2 MB (2026-12-15, Copilot 2.08 MB). The JPEG beside it goes instead."""
    monkeypatch.setattr(yu, "_media", lambda path, *a, **k: str(path))
    yt = FakeYT()
    png = _cover(tmp_path, size=yu.THUMB_MAX + 1)
    jpg = _cover(tmp_path, name="short_01_cover.jpg", size=500_000)
    assert yu.set_short_cover(yt, "VID", png) == "set"
    assert yt.set == [{"videoId": "VID", "media_body": str(jpg)}]
