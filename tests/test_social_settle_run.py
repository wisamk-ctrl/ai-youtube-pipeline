"""The hourly `social post` run asks Buffer again about unconfirmed posts before posting (scripts/social.py)."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("social_script_settle", ROOT / "scripts" / "social.py")
social_script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(social_script)


class FakeBuffer:
    asked: list[str] = []

    def __init__(self, key):
        self.key = key

    def status(self, pid):
        FakeBuffer.asked.append(pid)
        return {"status": "sent", "url": "https://tiktok.com/@aithisweek/video/77", "error": ""}


def _run(tmp_path, monkeypatch, key):
    q = tmp_path / "social_queue.json"
    q.write_text(json.dumps([{"id": "s#1", "approved": True, "due": "2026-12-11T07:00:00Z", "file": "a.mp4",
                              "posts": {"tiktok": {"status": "unconfirmed", "ref": "p1", "via": "buffer",
                                                   "error": "Buffer tiktok: post p1 still sending after 900 s"}}}]))
    monkeypatch.setattr(social_script, "QUEUE", q)
    monkeypatch.setattr(social_script, "load_settings", lambda: {"social": {}})
    monkeypatch.setattr(social_script.social, "posters", lambda cfg: {})
    monkeypatch.setattr(social_script.social, "Buffer", FakeBuffer)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    if key:
        monkeypatch.setenv("BUFFER_API_KEY", key)
    else:
        monkeypatch.delenv("BUFFER_API_KEY", raising=False)
    FakeBuffer.asked = []
    code = social_script.post(None)
    return code, json.loads(q.read_text())[0]["posts"]["tiktok"]


def test_hourly_run_records_an_unconfirmed_buffer_post_that_went_live(tmp_path, monkeypatch):
    code, r = _run(tmp_path, monkeypatch, "key")
    assert code == 0 and FakeBuffer.asked == ["p1"]
    assert r["status"] == "posted" and r["url"].endswith("/77") and "ref" not in r


def test_hourly_run_without_a_buffer_key_leaves_it_unconfirmed(tmp_path, monkeypatch):
    code, r = _run(tmp_path, monkeypatch, "")
    assert FakeBuffer.asked == [] and r["status"] == "unconfirmed"
