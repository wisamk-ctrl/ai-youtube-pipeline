"""`social.py cover --id`: send a posted Short's YouTube cover again (2026-12-22, the chip-curbs cover refused once)."""
import importlib.util
import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("social_script_cover", ROOT / "scripts" / "social.py")
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)


def _queue(tmp_path, status="posted", url="https://youtube.com/shorts/aN0QX_tNRFA"):
    q = tmp_path / "q.json"
    e = {"id": "x-en#1", "week": "x-en", "lang": "en", "due": "2026-12-22T06:00:00Z", "approved": True,
         "file": "x.mp4", "cover": "x-cover.png", "posts": {"youtube": {"status": status, "url": url, "cover": "refused: 403"}}}
    q.write_text(json.dumps([e]), encoding="utf-8")
    return q


def test_cover_sends_the_image_to_the_posted_short_and_records_it(tmp_path, monkeypatch):
    q = _queue(tmp_path)
    monkeypatch.setattr(script, "QUEUE", q)
    monkeypatch.setattr(script, "ROOT", tmp_path)
    fetched, sent = [], []
    monkeypatch.setattr(script, "gh", lambda *a: fetched.append(a) or "")
    monkeypatch.setattr(script, "repo", lambda: "o/r")
    monkeypatch.setitem(sys.modules, "pipeline.google_auth", types.SimpleNamespace(client=lambda name: "yt"))
    from pipeline.publish import youtube_upload as yu
    monkeypatch.setattr(yu, "set_short_cover", lambda yt, vid, path: sent.append((yt, vid, path.name)) or "set")
    assert script.cover("x-en#1") == 0
    assert sent == [("yt", "aN0QX_tNRFA", "x-cover.png")]
    assert any("x-cover.png" in a for a in fetched)
    assert json.loads(q.read_text())[0]["posts"]["youtube"]["cover"] == "set"


def test_cover_refuses_an_entry_not_posted_on_youtube(tmp_path, monkeypatch):
    monkeypatch.setattr(script, "QUEUE", _queue(tmp_path, status="queued", url=""))
    assert script.cover("x-en#1") == 1
    assert script.cover("missing#1") == 1
