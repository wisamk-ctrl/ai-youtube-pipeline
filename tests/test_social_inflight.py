"""2026-12-17: one TikTok Short went out four times. The hourly job was killed at its 15-minute limit while
Buffer.post waited for "sent", so nothing was recorded and each next run posted it again. These tests pin the fix:
the record is on disk before the call, the Buffer id is saved the moment Buffer answers, a later run settles it,
Buffer is asked for an identical post first, and no in-run wait can outlast the job."""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from pipeline.publish import social
from tests.test_social import ORGS, FakeHttp, _created, _status

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 17, 13, 29, tzinfo=timezone.utc)
TT_CHANNELS = {"data": {"channels": [{"id": "ch-tt", "name": "aithisweek", "service": "tiktok"}]}}


class Killed(BaseException):
    """What GitHub's job timeout does to the run: nothing below the call runs."""


def _entry():
    return {"id": "s#1", "approved": True, "due": "2026-12-17T13:00:00Z", "file": "a.mp4", "title": "T",
            "captions": {"tiktok": "Anthropic Finds Encryption Flaws #AI"}, "posts": {"tiktok": {"status": "queued"}}}


def _bf(*responses):
    http = FakeHttp({("POST", "api.buffer.com"): [ORGS, TT_CHANNELS, *responses]})
    return social.Buffer("key", http=http, sleep=lambda s: None), http


def _posts(*nodes):
    return {"data": {"posts": {"edges": [{"node": n} for n in nodes]}}}


def _killed_run(tmp_path):
    """One run: Buffer takes the post, then the job is killed while waiting for 'sent'."""
    q, path = [_entry()], tmp_path / "social_queue.json"

    def poster(e, local):
        social.created("buf-7", "buffer")      # Buffer.post does this right after createPost
        raise Killed()
    poster.via = "buffer"
    with pytest.raises(Killed):
        social.post_due(q, {"social": {}}, lambda e: Path("a.mp4"), {"tiktok": poster}, now=NOW,
                        persist=lambda: social.save_queue(path, q))
    return json.loads(path.read_text())         # what the "Save the queue" step commits


def test_a_run_killed_mid_wait_leaves_the_buffer_id_on_disk(tmp_path):
    r = _killed_run(tmp_path)[0]["posts"]["tiktok"]
    assert r["status"] == "sending" and r["ref"] == "buf-7" and r["via"] == "buffer" and r["attempts"] == 1


def test_the_next_run_does_not_post_again_and_settles_it(tmp_path):
    q = _killed_run(tmp_path)
    calls = []
    social.post_due(q, {"social": {}}, lambda e: Path("a.mp4"),
                    {"tiktok": lambda e, l: calls.append(1) or {}}, now=NOW + timedelta(hours=1))
    assert calls == []                                              # 2026-12-17 posted it three more times
    bf, _ = _bf()
    bf.http.routes[("POST", "api.buffer.com")] = [_status("sent", externalLink="https://tiktok.com/@aithisweek/video/1")]
    lines = social.settle_unconfirmed(q, bf, now=NOW + timedelta(hours=1))
    r = q[0]["posts"]["tiktok"]
    assert r["status"] == "posted" and r["url"].endswith("/video/1") and lines[0].startswith("✅")


def test_still_sending_in_buffer_becomes_unconfirmed_never_sending_again(tmp_path):
    q = _killed_run(tmp_path)
    bf, _ = _bf()
    bf.http.routes[("POST", "api.buffer.com")] = [_status("sending")]
    social.settle_unconfirmed(q, bf, now=NOW + timedelta(hours=1))
    assert q[0]["posts"]["tiktok"]["status"] == "unconfirmed" and q[0]["posts"]["tiktok"]["ref"] == "buf-7"


def test_killed_before_buffer_answered_is_found_by_its_text():
    q = [_entry()]
    q[0]["posts"]["tiktok"] = {"status": "sending", "via": "buffer", "attempts": 1, "at": "2026-12-17T13:29:00Z"}
    bf, _ = _bf(_posts({"id": "buf-9", "text": "Anthropic Finds  Encryption Flaws #AI", "status": "sent",
                        "createdAt": "2026-12-17T13:29:04.512Z"}),
                _status("sent", externalLink="https://tiktok.com/@aithisweek/video/9"))
    social.settle_unconfirmed(q, bf, now=NOW + timedelta(hours=1))
    r = q[0]["posts"]["tiktok"]
    assert r["status"] == "posted" and r["buffer_id"] == "buf-9"


def test_never_reached_buffer_is_retried_only_after_a_while():
    q = [_entry()]
    q[0]["posts"]["tiktok"] = {"status": "sending", "via": "buffer", "attempts": 1, "at": "2026-12-17T13:29:00Z"}
    bf, _ = _bf(_posts())
    social.settle_unconfirmed(q, bf, now=NOW + timedelta(minutes=10))
    assert q[0]["posts"]["tiktok"]["status"] == "sending"                         # too soon to call it lost
    bf, _ = _bf(_posts())
    social.settle_unconfirmed(q, bf, now=NOW + timedelta(hours=1))
    assert q[0]["posts"]["tiktok"]["status"] == "failed"                          # the usual retry and limit apply


def test_a_stopped_post_on_another_route_is_never_resent():
    q = [_entry()]
    q[0]["posts"]["tiktok"] = {"status": "sending", "attempts": 1, "at": "2026-12-17T13:29:00Z"}
    social.settle_unconfirmed(q, None, now=NOW)
    assert q[0]["posts"]["tiktok"]["status"] == "unconfirmed"


def test_buffer_post_reports_its_id_before_it_waits():
    seen = []
    bf, http = _bf(_created("buf-1"), _status("sending"), _status("sent", externalLink="u"))
    token = social._CREATED.set(lambda ref, via: seen.append((ref, via, len(http.calls))))
    try:
        bf.post("tiktok", "x", video_url="https://example.com/a.mp4")
    finally:
        social._CREATED.reset(token)
    assert seen == [("buf-1", "buffer", 3)]          # right after createPost, before any status read


def test_buffer_does_not_send_a_post_it_already_has():
    text = "Anthropic Finds Encryption Flaws #AI"
    recent = (datetime.now(timezone.utc) - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    bf, http = _bf(_posts({"id": "old", "text": text, "status": "sent", "createdAt": recent, "externalLink": "u"}))
    assert bf.post("tiktok", text, video_url="https://example.com/a.mp4", dedupe_days=7)["buffer_id"] == "old"
    assert not any("createPost" in c[2]["json"]["query"] for c in http.calls)
    bf, _ = _bf(_posts({"id": "old", "text": text, "status": "sending", "createdAt": recent}))
    with pytest.raises(social.Unconfirmed) as exc:
        bf.post("tiktok", text, video_url="https://example.com/a.mp4", dedupe_days=7)
    assert exc.value.ref == "old" and exc.value.via == "buffer"


def test_an_old_or_failed_post_with_the_same_text_does_not_block_a_new_one():
    text = "same"
    bf, http = _bf(_posts({"id": "a", "text": text, "status": "error", "createdAt": "2026-12-17T10:00:00Z"},
                          {"id": "b", "text": text, "status": "sent", "createdAt": "2025-01-01T00:00:00Z"}),
                   _created("new"), _status("sent", externalLink="u"))
    assert bf.post("tiktok", text, video_url="https://example.com/a.mp4", dedupe_days=7)["buffer_id"] == "new"


def test_no_poster_waits_longer_than_the_job_allows():
    yml = (ROOT / ".github/workflows/social.yml").read_text()
    job_s = int(re.search(r"timeout-minutes:\s*(\d+)", yml).group(1)) * 60
    import inspect
    buffer_wait = inspect.signature(social.Buffer.post).parameters["wait_s"].default
    assert buffer_wait * 3 <= job_s / 2          # room for setup and for other platforms in the same run


def test_the_queue_is_written_whole(tmp_path):
    path = tmp_path / "q.json"
    social.save_queue(path, [_entry()])
    assert json.loads(path.read_text())[0]["id"] == "s#1" and not list(tmp_path.glob("*.tmp"))


# ── Covers on TikTok (founder 2026-12-17: the grid was the opening frame, tile after tile) ──────────────────────
def test_the_tiktok_post_carries_the_footage_cover():
    bf, http = _bf(_created("c1"), _status("sent", externalLink="u"))
    bf.post("tiktok", "x", video_url="https://example.com/a.mp4", thumbnail_url="https://example.com/a-cover.jpg")
    video = http.calls[2][2]["json"]["variables"]["input"]["assets"][0]["video"]
    assert video == {"url": "https://example.com/a.mp4", "thumbnailUrl": "https://example.com/a-cover.jpg"}


def test_a_refused_cover_never_costs_the_post():
    refused = {"data": {"createPost": {"message": "thumbnailUrl is not supported for this channel"}}}
    bf, http = _bf(refused, _created("c2"), _status("sent", externalLink="u"))
    assert bf.post("tiktok", "x", video_url="https://example.com/a.mp4",
                   thumbnail_url="https://example.com/c.jpg")["buffer_id"] == "c2"
    assert "thumbnailUrl" not in http.calls[3][2]["json"]["variables"]["input"]["assets"][0]["video"]
