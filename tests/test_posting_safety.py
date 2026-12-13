"""Posting safety (2026-12-12 review): no token reaches the public queue, and a crash never loses a live post."""
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from pipeline.publish import social

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "IGAAtesttoken0123456789abcdefABCDEF0123456789"
NOW = datetime(2026, 12, 12, 12, tzinfo=timezone.utc)


def _entry(i, platforms=("instagram",)):
    return {"id": f"s{i}#1", "week": "w", "approved": True, "due": "2026-12-12T10:00:00Z", "file": f"{i}.mp4",
            "posts": {p: {"status": "queued"} for p in platforms}}


def _conn_error(*a):
    # what requests says when the connection fails: the full URL, query string included
    raise RuntimeError("HTTPSConnectionPool(host='graph.instagram.com', port=443): Max retries exceeded with url: "
                       f"/v23.0/me?fields=id&access_token={TOKEN} (Caused by NameResolutionError)")


def test_a_token_in_a_connection_error_never_reaches_the_saved_queue(tmp_path, monkeypatch):
    """requests puts the whole URL in a connection error, and Instagram reads carry the token in the query."""
    monkeypatch.setenv("INSTAGRAM_GRAPH_TOKEN", TOKEN)
    q = [_entry(1)]
    lines = social.post_due(q, {"social": {}}, lambda e: tmp_path / "1.mp4", {"instagram": _conn_error}, now=NOW)
    path = tmp_path / "queue.json"
    social.save_queue(path, q)
    saved = path.read_text()
    assert TOKEN not in saved and TOKEN[:20] not in saved
    assert "access_token=***" in saved
    assert not any(TOKEN[:20] in x for x in lines)


def test_a_relay_note_and_a_bearer_header_are_scrubbed_too(tmp_path, monkeypatch):
    monkeypatch.delenv("INSTAGRAM_GRAPH_TOKEN", raising=False)       # pattern-based, even with no env value
    q = [_entry(1)]
    q[0]["posts"]["instagram"].update(status="posted", note=f"own app refused (url ...?access_token={TOKEN}&x=1); went "
                                      "through the relay", error=f"Authorization: Bearer {TOKEN}")
    path = tmp_path / "queue.json"
    social.save_queue(path, q)
    saved = path.read_text()
    assert TOKEN[:20] not in saved and "&x=1" in saved and "Bearer ***" in saved


def test_scrub_leaves_ordinary_text_alone():
    s = "✅ s1#1 instagram: {'url': 'https://www.instagram.com/reel/Dg1unufySGb/', 'via': 'own app'}"
    assert social.scrub(s) == s


def test_a_file_that_cannot_be_fetched_skips_that_short_only(tmp_path):
    """2026-12-12 review: a failed `gh release download` for one Short escaped post_due, so Shorts already posted
    that hour were never saved and went out again next hour."""
    q = [_entry(1), _entry(2)]
    sent = []

    def fetch(e):
        if e["id"] == "s2#1":
            raise RuntimeError("gh release download: HTTP 502")
        return tmp_path / e["file"]

    # spacing off: this is about a fetch failure, not the one-clip-a-day rule (tests/test_social_spacing.py)
    lines = social.post_due(q, {"social": {"min_gap_hours": 0, "twin_gap_hours": 0}}, fetch,
                            {"instagram": lambda e, f: sent.append(e["id"]) or {"url": "u"}}, now=NOW)
    assert sent == ["s1#1"]
    assert q[0]["posts"]["instagram"]["status"] == "posted"
    r2 = q[1]["posts"]["instagram"]
    assert r2["status"] == "queued" and int(r2.get("attempts", 0)) == 0 and "502" in r2["error"]
    assert any(x.startswith("❌ s2#1") and "not fetched" in x for x in lines)


def test_the_hourly_run_saves_what_went_out_even_when_it_crashes(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("social_script_safety", ROOT / "scripts" / "social.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    path = tmp_path / "social_queue.json"
    path.write_text(json.dumps([_entry(1)]))
    monkeypatch.setattr(script, "QUEUE", path)
    monkeypatch.setattr(script, "load_settings", lambda: {"social": {}})
    monkeypatch.setattr(script.social, "posters", lambda cfg: {})
    monkeypatch.delenv("BUFFER_API_KEY", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)

    def crash(queue, *a, **k):
        queue[0]["posts"]["instagram"].update(status="posted", url="https://www.instagram.com/reel/X/")
        raise RuntimeError("something after the post broke")

    monkeypatch.setattr(script.social, "post_due", crash)
    with pytest.raises(RuntimeError):
        script.post(None)
    assert json.loads(path.read_text())[0]["posts"]["instagram"]["status"] == "posted"
