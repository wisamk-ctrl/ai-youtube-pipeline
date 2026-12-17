"""Shorts / Reels / TikTok posting on the platforms' own APIs (pipeline/publish/social.py)."""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from pipeline.publish import social

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


class Resp:
    def __init__(self, data, status=200):
        self.data, self.status_code, self.text = data, status, json.dumps(data)

    def json(self):
        return self.data


class FakeHttp:
    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def _hit(self, method, url, **kw):
        self.calls.append((method, url, kw))
        for key, val in self.routes.items():
            if key[0] == method and key[1] in url:
                return Resp(*val) if isinstance(val, tuple) else Resp(val.pop(0) if isinstance(val, list) else val)
        raise AssertionError(f"unexpected {method} {url}")

    def get(self, url, **kw):
        return self._hit("GET", url, **kw)

    def post(self, url, **kw):
        return self._hit("POST", url, **kw)

    def put(self, url, **kw):
        return self._hit("PUT", url, **kw)


CFG = {"publish": {"hashtags_en": ["#AI"], "tags_en": ["AI"]},
       "social": {"days": [0, 2, 4], "hour_utc": 15, "require_approval": True, "max_attempts": 2}}


def week(tmp_path, n=3):
    out = tmp_path / "2026-W45-en"
    (out / "shorts").mkdir(parents=True)
    (out / "shorts" / "shorts.json").write_text(json.dumps(
        [{"title": f"Clip {i}", "file": f"short_{i:02d}.mp4"} for i in range(1, n + 1)]))
    return out


def test_plan_week_spreads_clips_over_the_chosen_days_and_waits_for_approval(tmp_path):
    q = []
    start = datetime(2026, 11, 15, 10, tzinfo=timezone.utc)          # a Sunday
    new = social.plan_week(week(tmp_path), CFG, q, lambda f: f"https://x/{f}", start)
    assert [e["due"] for e in new] == ["2026-11-16T15:00:00Z", "2026-11-18T15:00:00Z", "2026-11-20T15:00:00Z"]
    assert all(not e["approved"] for e in new) and new[0]["url"] == "https://x/2026-W45-en-short-01.mp4"
    assert "#Shorts" in new[0]["captions"]["youtube"] and "#Shorts" not in new[0]["captions"]["tiktok"]
    assert "digital twin" in new[0]["captions"]["instagram"]
    assert social.plan_week(week(tmp_path / "again"), CFG, q, lambda f: f, start) == []   # never queued twice


def test_post_due_posts_only_approved_due_entries_and_retries_only_the_failed_platform(tmp_path):
    q = []
    social.plan_week(week(tmp_path, 2), CFG, q, lambda f: f, datetime(2026, 11, 15, tzinfo=timezone.utc))
    q[0]["approved"] = True
    calls = []

    def ok(e, f):
        calls.append(("yt", e["id"]))
        return {"url": "u"}

    def bad(e, f):
        calls.append(("ig", e["id"]))
        raise RuntimeError("container ERROR")
    now = datetime(2026, 11, 30, tzinfo=timezone.utc)
    lines = social.post_due(q, CFG, lambda e: Path("x.mp4"), {"youtube": ok, "instagram": bad}, now)
    assert calls == [("yt", "2026-W45-en#1"), ("ig", "2026-W45-en#1")]          # #2 is not approved
    assert q[0]["posts"]["youtube"]["status"] == "posted" and q[0]["posts"]["instagram"]["status"] == "failed"
    assert q[0]["posts"]["tiktok"]["status"] == "queued" and any(x.startswith("❌") for x in lines)
    calls.clear()
    social.post_due(q, CFG, lambda e: Path("x.mp4"), {"youtube": ok, "instagram": bad}, now)
    assert calls == [("ig", "2026-W45-en#1")]                                    # YouTube is not posted twice
    assert q[0]["posts"]["instagram"]["status"] == "skipped"                     # max_attempts reached


def test_instagram_reel_waits_for_the_container_then_publishes():
    http = FakeHttp({("GET", "/me"): {"user_id": "17841"}, ("POST", "/17841/media_publish"): {"id": "M1"},
                     ("POST", "/17841/media"): {"id": "C1"},
                     ("GET", "/C1"): [{"status_code": "IN_PROGRESS"}, {"status_code": "FINISHED"}]})
    ig = social.Instagram("tok", http=http, sleep=lambda s: None)
    assert ig.post_reel("https://x/v.mp4", "caption") == "M1"
    media = next(kw for m, u, kw in http.calls if u.endswith("/17841/media"))
    assert media["data"]["media_type"] == "REELS" and media["data"]["video_url"] == "https://x/v.mp4"
    assert media["data"]["is_ai_generated"] == "true" and ig.ai_label == "set"   # Instagram AI label, 2 Dec 2026 rule


def test_instagram_reel_still_posts_when_the_ai_label_is_refused():
    class Refuses(FakeHttp):
        def post(self, url, data=None, **kw):
            if url.endswith("/17841/media") and "is_ai_generated" in (data or {}):
                self.calls.append(("POST", url, {"data": data}))
                raise RuntimeError("Instagram: (#100) Invalid parameter is_ai_generated")
            return super().post(url, data=data, **kw)
    http = Refuses({("GET", "/me"): {"user_id": "17841"}, ("POST", "/17841/media_publish"): {"id": "M1"},
                    ("POST", "/17841/media"): {"id": "C1"}, ("GET", "/C1"): {"status_code": "FINISHED"}})
    ig = social.Instagram("tok", http=http, sleep=lambda s: None)
    assert ig.post_reel("https://x/v.mp4", "caption") == "M1"
    assert ig.ai_label.startswith("refused:")
    assert "is_ai_generated" not in [kw for m, u, kw in http.calls if u.endswith("/17841/media")][-1]["data"]


def test_instagram_container_error_is_raised():
    http = FakeHttp({("GET", "/me"): {"user_id": "1"}, ("POST", "/1/media"): {"id": "C"},
                     ("GET", "/C"): {"status_code": "ERROR"}})
    with pytest.raises(RuntimeError, match="ERROR"):
        social.Instagram("t", http=http, sleep=lambda s: None).post_reel("u", "c")


def test_tiktok_uploads_in_chunks_and_falls_back_to_private_when_unaudited(tmp_path, monkeypatch):
    monkeypatch.setattr(social.TikTok, "CHUNK", 10)
    monkeypatch.setattr(social.TikTok, "SINGLE", 20)
    f = tmp_path / "v.mp4"
    f.write_bytes(b"x" * 25)
    http = FakeHttp({
        ("POST", "creator_info"): {"data": {"privacy_level_options": ["SELF_ONLY"]}, "error": {"code": "ok"}},
        ("POST", "video/init"): {"data": {"publish_id": "P", "upload_url": "https://up/1"}, "error": {"code": "ok"}},
        ("PUT", "https://up/1"): ({}, 206),
        ("POST", "status/fetch"): [{"data": {"status": "PROCESSING_UPLOAD"}, "error": {"code": "ok"}},
                                   {"data": {"status": "PUBLISH_COMPLETE"}, "error": {"code": "ok"}}]})
    res = social.TikTok("tok", http=http, sleep=lambda s: None).post_video(f, "caption")
    assert res["privacy"] == "SELF_ONLY" and res["status"] == "PUBLISH_COMPLETE"
    init = next(kw for m, u, kw in http.calls if "video/init" in u)["json"]
    assert init["source_info"] == {"source": "FILE_UPLOAD", "video_size": 25, "chunk_size": 10, "total_chunk_count": 2}
    assert init["post_info"]["is_aigc"] is True
    ranges = [kw["headers"]["Content-Range"] for m, u, kw in http.calls if m == "PUT"]
    assert ranges == ["bytes 0-9/25", "bytes 10-24/25"]                          # the last chunk takes the rest


def test_post_due_never_reposts_when_the_platform_may_already_have_the_video(tmp_path):
    """2026-11-17: TikTok took the upload, the run then errored, and the retry posted the Short a second time."""
    q = []
    social.plan_week(week(tmp_path, 1), CFG, q, lambda f: f, datetime(2026, 11, 15, tzinfo=timezone.utc))
    q[0]["approved"] = True
    calls = []

    def maybe(e, f):
        calls.append(e["id"])
        raise social.Unconfirmed("TikTok publish P: still PROCESSING_UPLOAD", ref="P")
    now = datetime(2026, 11, 30, tzinfo=timezone.utc)
    lines = social.post_due(q, CFG, lambda e: Path("x.mp4"), {"tiktok": maybe}, now)
    r = q[0]["posts"]["tiktok"]
    assert r["status"] == "unconfirmed" and r["ref"] == "P" and lines[0].startswith("⚠️")
    social.post_due(q, CFG, lambda e: Path("x.mp4"), {"tiktok": maybe}, now)
    assert calls == ["2026-W45-en#1"]                                             # never sent a second time


def test_tiktok_status_timeout_after_upload_is_unconfirmed_not_failed(tmp_path):
    f = tmp_path / "v.mp4"
    f.write_bytes(b"x" * 5)
    http = FakeHttp({
        ("POST", "creator_info"): {"data": {"privacy_level_options": ["PUBLIC_TO_EVERYONE"]}, "error": {"code": "ok"}},
        ("POST", "video/init"): {"data": {"publish_id": "P", "upload_url": "https://up/1"}, "error": {"code": "ok"}},
        ("PUT", "https://up/1"): ({}, 201),
        ("POST", "status/fetch"): {"data": {"status": "PROCESSING_UPLOAD"}, "error": {"code": "ok"}}})
    with pytest.raises(social.Unconfirmed) as exc:
        social.TikTok("tok", http=http, sleep=lambda s: None).post_video(f, "caption", wait_s=0)
    assert exc.value.ref == "P"


def test_tiktok_failed_upload_before_tiktok_has_it_stays_retryable(tmp_path):
    f = tmp_path / "v.mp4"
    f.write_bytes(b"x" * 5)
    http = FakeHttp({
        ("POST", "creator_info"): {"data": {"privacy_level_options": ["PUBLIC_TO_EVERYONE"]}, "error": {"code": "ok"}},
        ("POST", "video/init"): {"data": {"publish_id": "P", "upload_url": "https://up/1"}, "error": {"code": "ok"}},
        ("PUT", "https://up/1"): ({}, 500)})
    with pytest.raises(RuntimeError) as exc:
        social.TikTok("tok", http=http, sleep=lambda s: None).post_video(f, "caption")
    assert not isinstance(exc.value, social.Unconfirmed)


def test_merge_posts_keeps_this_runs_results_over_a_concurrent_queue_change():
    """2026-11-17: the queue save hit a git conflict and the 'posted' record was lost, so the next run reposted."""
    remote = [{"id": "A", "approved": True, "posts": {"tiktok": {"status": "queued"}, "youtube": {"status": "posted"}}},
              {"id": "B", "approved": False, "posts": {"tiktok": {"status": "queued"}}}]
    ours = [{"id": "A", "approved": False, "posts": {"tiktok": {"status": "posted", "attempts": 1, "at": "t"},
                                                     "youtube": {"status": "posted"}}}]
    merged = social.merge_posts(remote, ours)
    assert merged[0]["posts"]["tiktok"] == {"status": "posted", "attempts": 1, "at": "t"}   # our result kept
    assert merged[0]["approved"] is True and [e["id"] for e in merged] == ["A", "B"]      # their changes kept
    remote[0]["posts"]["tiktok"] = {"status": "posted", "attempts": 2, "at": "later"}
    assert social.merge_posts(remote, ours)[0]["posts"]["tiktok"]["at"] == "later"       # never go back in time


def test_tiktok_api_error_is_raised():
    http = FakeHttp({("POST", "creator_info"): {"data": {}, "error": {"code": "access_token_invalid", "message": "x"}}})
    with pytest.raises(RuntimeError, match="access_token_invalid"):
        social.TikTok("t", http=http).privacy("PUBLIC_TO_EVERYONE")


def test_connect_reads_the_code_from_a_pasted_address():
    import connect
    assert connect.code_of("http://localhost/?state=x&code=4/0Ab-c_d&scope=a") == "4/0Ab-c_d"
    assert connect.code_of("https://github.com/o/r?code=AQB12#_") == "AQB12"
    assert connect.code_of("  plaincode ") == "plaincode"


class Hdr(Resp):
    def __init__(self, data, status=200, headers=None):
        super().__init__(data, status)
        self.headers = headers or {}


def test_linkedin_uploads_in_parts_waits_for_processing_then_posts(tmp_path):
    f = tmp_path / "v.mp4"
    f.write_bytes(b"y" * 30)
    calls = []

    class Http:
        status = [{"status": "PROCESSING"}, {"status": "AVAILABLE"}]

        def get(self, url, **kw):
            calls.append(("GET", url))
            return Hdr({"sub": "abc"}) if url.endswith("/v2/userinfo") else Hdr(self.status.pop(0))

        def post(self, url, **kw):
            calls.append(("POST", url, kw.get("json")))
            if "initializeUpload" in url:
                return Hdr({"value": {"video": "urn:li:video:V", "uploadToken": "",
                                      "uploadInstructions": [{"uploadUrl": "https://up/1", "firstByte": 0, "lastByte": 19},
                                                             {"uploadUrl": "https://up/2", "firstByte": 20, "lastByte": 29}]}})
            if "finalizeUpload" in url:
                return Hdr({})
            return Hdr({}, 201, {"x-restli-id": "urn:li:share:9"})

        def put(self, url, **kw):
            calls.append(("PUT", url, len(kw["data"])))
            return Hdr({}, 200, {"ETag": f"etag-{url[-1]}"})
    res = social.LinkedIn("tok", http=Http(), sleep=lambda s: None).post_video(f, "text", "Title")
    assert res["url"] == "https://www.linkedin.com/feed/update/urn:li:share:9"
    assert [c[2] for c in calls if c[0] == "PUT"] == [20, 10]
    final = next(c[2] for c in calls if c[0] == "POST" and "finalizeUpload" in c[1])
    assert final["finalizeUploadRequest"]["uploadedPartIds"] == ["etag-1", "etag-2"]
    post = next(c[2] for c in calls if c[0] == "POST" and c[1].endswith("/rest/posts"))
    assert post["author"] == "urn:li:person:abc" and post["content"]["media"]["id"] == "urn:li:video:V"


def test_linkedin_caption_links_the_channel_and_caps_tags_per_platform(tmp_path, monkeypatch):
    from pipeline.publish import playlists
    monkeypatch.setattr(playlists, "latest_episode_url", lambda root=None, **k: "")
    cfg = {"publish": {"hashtags_en": [f"#T{i}" for i in range(12)]},
           "social": {"channel_url": "https://www.youtube.com/@AIThisWeekME",
                      "platforms": ["linkedin", "tiktok"], "require_approval": True}}
    q = []
    social.plan_week(week(tmp_path, 1), cfg, q, lambda f: f, datetime(2026, 11, 15, tzinfo=timezone.utc))
    li, tt = q[0]["captions"]["linkedin"], q[0]["captions"]["tiktok"]
    assert "Full episode: https://www.youtube.com/@AIThisWeekME" in li and "link in bio" in tt
    assert li.count("#") == 3 and tt.count("#") == 5 and "linkedin" in q[0]["posts"]   # caps (research 2026-12-07)


def test_tiktok_sends_a_file_under_the_single_chunk_limit_whole(tmp_path, monkeypatch):
    """W46-en: a 15 MB Short sent as one chunk declared 10 MB was refused ("The chunk size is invalid")."""
    monkeypatch.setattr(social.TikTok, "CHUNK", 10)
    monkeypatch.setattr(social.TikTok, "SINGLE", 64)
    f = tmp_path / "v.mp4"
    f.write_bytes(b"x" * 15)
    http = FakeHttp({
        ("POST", "creator_info"): {"data": {"privacy_level_options": ["SELF_ONLY"]}, "error": {"code": "ok"}},
        ("POST", "video/init"): {"data": {"publish_id": "P", "upload_url": "https://up/1"}, "error": {"code": "ok"}},
        ("PUT", "https://up/1"): ({}, 201),
        ("POST", "status/fetch"): {"data": {"status": "PUBLISH_COMPLETE"}, "error": {"code": "ok"}}})
    social.TikTok("tok", http=http, sleep=lambda s: None).post_video(f, "caption")
    init = next(kw for m, u, kw in http.calls if "video/init" in u)["json"]
    assert init["source_info"] == {"source": "FILE_UPLOAD", "video_size": 15, "chunk_size": 15, "total_chunk_count": 1}
    assert [kw["headers"]["Content-Range"] for m, u, kw in http.calls if m == "PUT"] == ["bytes 0-14/15"]


def test_tiktok_drafts_mode_sends_the_short_to_the_inbox_with_the_caption_to_paste(tmp_path):
    """2026-11-20: an unaudited app may post only to private accounts, and @aithisweek is public. Drafts land in the
    founder's TikTok inbox; he pastes the caption and taps Post in the app."""
    f = tmp_path / "v.mp4"
    f.write_bytes(b"x" * 5)
    http = FakeHttp({
        ("POST", "inbox/video/init"): {"data": {"publish_id": "P", "upload_url": "https://up/1"}, "error": {"code": "ok"}},
        ("PUT", "https://up/1"): ({}, 201),
        ("POST", "status/fetch"): {"data": {"status": "SEND_TO_USER_INBOX"}, "error": {"code": "ok"}}})
    res = social.TikTok("tok", http=http, sleep=lambda s: None).post_video(f, "Title\n\n#AI", mode="inbox")
    assert res["status"] == "SEND_TO_USER_INBOX" and res["privacy"] == "draft"
    assert "Title" in res["note"] and "#AI" in res["note"]
    init = next(kw for m, u, kw in http.calls if "inbox/video/init" in u)["json"]
    assert set(init) == {"source_info"}                       # drafts take no post settings
    assert not any("creator_info" in u for _, u, _ in http.calls)


# ── Buffer: Instagram and the Facebook Page through a publishing service (founder 2026-11-22) ───────────────
ORGS = {"data": {"account": {"organizations": [{"id": "org1", "name": "AI This Week"}]}}}
CHANNELS = {"data": {"channels": [{"id": "ch-ig", "name": "aithisweekme", "service": "instagram"},
                                  {"id": "ch-fb", "name": "AI This Week", "service": "facebook"}]}}


def _created(pid="p1"):
    return {"data": {"createPost": {"post": {"id": pid, "status": "sending"}}}}


def _status(status, **more):
    return {"data": {"post": {"id": "p1", "status": status, "externalLink": None, "error": None, **more}}}


def _buffer(*responses):
    http = FakeHttp({("POST", "api.buffer.com"): [ORGS, CHANNELS, *responses]})
    return social.Buffer("key", http=http, sleep=lambda s: None), http


def _input(http, n=2):
    return http.calls[n][2]["json"]["variables"]["input"]


def test_buffer_posts_a_reel_now_and_waits_until_it_is_live():
    bf, http = _buffer(_created(), _status("sending"), _status("sent", externalLink="https://instagram.com/reel/X"))
    res = bf.post("instagram", "Caption", video_url="https://example.com/a.mp4")
    assert res == {"buffer_id": "p1", "url": "https://instagram.com/reel/X", "via": "buffer"}
    sent = _input(http)
    assert sent["channelId"] == "ch-ig" and sent["mode"] == "shareNow" and sent["schedulingType"] == "automatic"
    assert sent["assets"] == [{"video": {"url": "https://example.com/a.mp4"}}]
    assert sent["metadata"] == {"instagram": {"type": "reel", "shouldShareToFeed": True, "isAiGenerated": True}}
    assert all(c[2]["headers"]["Authorization"] == "Bearer key" for c in http.calls)


def test_buffer_facebook_video_is_a_reel_and_a_link_is_a_link_post():
    bf, http = _buffer(_created(), _status("sent"), _created(), _status("sent"))
    bf.post("facebook", "Clip", video_url="https://example.com/a.mp4")
    assert _input(http)["metadata"] == {"facebook": {"type": "reel"}}
    bf.post("facebook", "Episode text", link="https://youtu.be/abc")
    sent = _input(http, 4)                       # the channel list is read once, not per post
    assert sent["assets"] == [] and sent["text"] == "Episode text"
    assert sent["metadata"] == {"facebook": {"type": "post", "linkAttachment": {"url": "https://youtu.be/abc"}}}


def test_buffer_refusal_is_a_plain_failure_that_may_be_retried():
    bf, _ = _buffer({"data": {"createPost": {"message": "Posting limit reached"}}})
    with pytest.raises(RuntimeError, match="Posting limit reached") as exc:
        bf.post("instagram", "x", video_url="https://example.com/a.mp4")
    assert not isinstance(exc.value, social.Unconfirmed)


def test_buffer_publishing_error_and_api_errors_are_raised():
    bf, _ = _buffer(_created(), _status("error", error={"message": "Instagram rejected the video"}))
    with pytest.raises(RuntimeError, match="Instagram rejected the video"):
        bf.post("instagram", "x", video_url="https://example.com/a.mp4")
    http = FakeHttp({("POST", "api.buffer.com"): [{"errors": [{"message": "Unauthorized"}]}]})
    with pytest.raises(RuntimeError, match="Unauthorized"):
        social.Buffer("bad", http=http, sleep=lambda s: None).post("facebook", "x", link="https://youtu.be/a")


def test_buffer_still_sending_at_the_deadline_is_unconfirmed_not_failed():
    bf, _ = _buffer(_created(), *[_status("sending") for _ in range(4)])
    with pytest.raises(social.Unconfirmed) as exc:
        bf.post("instagram", "x", video_url="https://example.com/a.mp4", wait_s=30)
    assert exc.value.ref == "p1"


def test_buffer_needs_exactly_one_connected_channel_per_platform():
    http = FakeHttp({("POST", "api.buffer.com"): [ORGS, {"data": {"channels": [
        {"id": "ch-ig", "name": "a", "service": "instagram"}]}}]})
    with pytest.raises(RuntimeError, match="facebook.*not connected in Buffer"):
        social.Buffer("key", http=http, sleep=lambda s: None).post("facebook", "x", link="https://youtu.be/a")


def test_buffer_carries_instagram_and_facebook_only_when_their_own_tokens_are_missing(monkeypatch):
    for k in ("INSTAGRAM_TOKEN", "FACEBOOK_PAGE_ID", "FACEBOOK_PAGE_TOKEN", "BUFFER_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    cfg = {**CFG, "social": {**CFG["social"], "platforms": ["instagram", "facebook"]}}
    assert social.posters(cfg) == {}
    monkeypatch.setenv("BUFFER_API_KEY", "key")
    calls = []
    monkeypatch.setattr(social.Buffer, "post", lambda self, service, text, **kw: calls.append((service, text, kw)) or {"via": "buffer"})
    made = social.posters(cfg)
    entry = {"url": "https://example.com/a.mp4", "title": "Clip", "captions": {"instagram": "IG text", "facebook": "FB text"}}
    assert made["instagram"](entry, None) == {"via": "buffer"} and made["facebook"](entry, None) == {"via": "buffer"}
    assert calls == [("instagram", "IG text", {"video_url": "https://example.com/a.mp4"}),
                     ("facebook", "FB text", {"video_url": "https://example.com/a.mp4"})]
    monkeypatch.setenv("FACEBOOK_PAGE_ID", "1")
    monkeypatch.setenv("FACEBOOK_PAGE_TOKEN", "t")
    calls.clear()
    monkeypatch.setattr(social.FacebookPage, "post_reel", lambda self, url, text, **kw: "v9")
    assert social.posters(cfg)["facebook"](entry, None)["video_id"] == "v9" and calls == []


# ── Composio: the same two platforms through the account the founder already has (founder 2026-11-22) ───────
def _done(data):
    return {"successful": True, "error": None, "data": data}


PAGES = _done({"data": [{"id": "1536", "name": "AI This Week"}]})


def _composio(*responses, user="me-1"):
    http = FakeHttp({("POST", "backend.composio.dev"): list(responses)})
    return social.Composio("key", user, http=http, sleep=lambda s: None), http


def _call(http, n):
    method, url, kw = http.calls[n]
    return url.rsplit("/", 1)[1], kw["json"]["arguments"], kw


def test_composio_instagram_reel_makes_the_container_publishes_and_returns_the_permalink():
    cp, http = _composio(_done({"id": "c1"}), _done({"id": "m1"}), _done({"id": "m1", "permalink": "https://instagram.com/reel/X"}))
    res = cp.post("instagram", "Caption #AI", video_url="https://example.com/a.mp4")
    assert res == {"media_id": "m1", "url": "https://instagram.com/reel/X", "via": "composio", "ai_label": "requested"}
    slug, args, kw = _call(http, 0)
    assert slug == "INSTAGRAM_POST_IG_USER_MEDIA" and kw["headers"]["x-api-key"] == "key" and kw["json"]["user_id"] == "me-1"
    assert args == {"ig_user_id": "me", "video_url": "https://example.com/a.mp4", "caption": "Caption #AI",
                    "media_type": "REELS", "share_to_feed": True, "is_ai_generated": True}
    slug, args, _ = _call(http, 1)
    assert slug == "INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH" and args["creation_id"] == "c1" and args["max_wait_seconds"] == 300


def test_composio_facebook_reel_is_published_on_the_one_managed_page_and_marked_ai_generated():
    cp, http = _composio(PAGES, _done({"video_id": "v7", "success": True}))
    res = cp.post("facebook", "Clip", video_url="https://example.com/a.mp4")
    assert res == {"video_id": "v7", "url": "https://www.facebook.com/reel/v7", "via": "composio"}
    assert _call(http, 0)[1] == {"fields": "id,name"}          # never ask for the Page's access token
    slug, args, _ = _call(http, 1)
    assert slug == "FACEBOOK_PUBLISH_PAGE_REEL"
    assert args == {"page_id": "1536", "file_url": "https://example.com/a.mp4", "description": "Clip",
                    "video_state": "PUBLISHED", "is_ai_generated": True}


def test_composio_facebook_link_post_carries_the_text_and_the_link():
    cp, http = _composio(PAGES, _done({"id": "1536_99"}))
    res = cp.post("facebook", "Episode text", link="https://youtu.be/abc")
    assert res == {"post_id": "1536_99", "url": "https://www.facebook.com/1536_99", "via": "composio"}
    slug, args, _ = _call(http, 1)
    assert slug == "FACEBOOK_CREATE_POST"
    assert args == {"page_id": "1536", "message": "Episode text", "link": "https://youtu.be/abc", "published": True}


def test_composio_unsuccessful_tool_is_a_failure_even_with_http_200():
    cp, _ = _composio({"successful": False, "error": "No connected account found for instagram", "data": {}})
    with pytest.raises(RuntimeError, match="No connected account") as exc:
        cp.post("instagram", "x", video_url="https://example.com/a.mp4")
    assert not isinstance(exc.value, social.Unconfirmed)


def test_composio_publish_with_no_id_back_is_unconfirmed_not_retried():
    cp, _ = _composio(_done({"id": "c1"}), _done({}))
    with pytest.raises(social.Unconfirmed) as exc:
        cp.post("instagram", "x", video_url="https://example.com/a.mp4")
    assert exc.value.ref == "c1"


def test_composio_needs_exactly_one_page_unless_told_which():
    two = _done({"data": [{"id": "1", "name": "A"}, {"id": "2", "name": "B"}]})
    cp, _ = _composio(two)
    with pytest.raises(RuntimeError, match="2 Facebook Pages"):
        cp.post("facebook", "x", link="https://youtu.be/a")
    http = FakeHttp({("POST", "backend.composio.dev"): [_done({"id": "2_5"})]})
    cp = social.Composio("key", "u", page_id="2", http=http, sleep=lambda s: None)
    assert cp.post("facebook", "x", link="https://youtu.be/a")["post_id"] == "2_5"


def test_composio_is_preferred_over_buffer_and_the_direct_token_over_both(monkeypatch):
    for k in ("INSTAGRAM_TOKEN", "FACEBOOK_PAGE_ID", "FACEBOOK_PAGE_TOKEN", "BUFFER_API_KEY", "COMPOSIO_API_KEY", "COMPOSIO_USER_ID"):
        monkeypatch.delenv(k, raising=False)
    cfg = {**CFG, "social": {**CFG["social"], "platforms": ["instagram", "facebook"]}}
    monkeypatch.setenv("BUFFER_API_KEY", "b")
    monkeypatch.setenv("COMPOSIO_API_KEY", "c")
    monkeypatch.setattr(social.Buffer, "post", lambda self, *a, **kw: {"via": "buffer"})
    monkeypatch.setattr(social.Composio, "post", lambda self, *a, **kw: {"via": "composio"})
    entry = {"url": "https://example.com/a.mp4", "title": "Clip", "captions": {"instagram": "IG", "facebook": "FB"}}
    made = social.posters(cfg)
    assert made["instagram"](entry, None) == {"via": "composio"} and made["facebook"](entry, None) == {"via": "composio"}
    assert type(social.relay()).__name__ == "Composio"
    monkeypatch.delenv("COMPOSIO_API_KEY")
    assert type(social.relay()).__name__ == "Buffer"
    monkeypatch.delenv("BUFFER_API_KEY")
    assert social.relay() is None


def test_merge_posts_keeps_an_entry_this_run_planned_and_posted():
    """2026-11-24: two breaking Shorts were posted one after the other. The second run planned its entry, posted
    it on five platforms, hit a conflict saving the queue, and the merge kept only entries already on main: the
    record of a live post was dropped, the run was green, and its "Posted" comment was empty."""
    remote = [{"id": "a#1", "posts": {"youtube": {"status": "posted", "attempts": 1}}}]
    ours = [{"id": "a#1", "posts": {"youtube": {"status": "queued"}}},
            {"id": "b#1", "posts": {"youtube": {"status": "posted", "attempts": 1, "url": "https://youtube.com/shorts/x"}}}]
    merged = social.merge_posts(remote, ours)
    assert [e["id"] for e in merged] == ["a#1", "b#1"]
    assert merged[0]["posts"]["youtube"]["status"] == "posted"            # main's newer record is not undone
    assert merged[1]["posts"]["youtube"]["url"] == "https://youtube.com/shorts/x"


def test_every_breaking_short_posted_today_is_on_record():
    import json
    q = json.loads((Path(__file__).resolve().parent.parent / "data" / "social_queue.json").read_text(encoding="utf-8"))
    teams = [e for e in q if e["id"] == "2026-11-24-brk-microsoft-teams-outage-en#1"]
    assert len(teams) == 1 and {r["status"] for r in teams[0]["posts"].values()} == {"posted"}
    assert teams[0]["posts"]["youtube"]["url"] == "https://youtube.com/shorts/M7JxV3FOt7Q"


# ── TikTok through Buffer: public posts without our own app audit (founder 2026-11-25) ───────────────────────
def test_buffer_tiktok_post_carries_the_ai_generated_label():
    chans = {"data": {"channels": [{"id": "ch-tt", "name": "aithisweek", "service": "tiktok"}]}}
    http = FakeHttp({("POST", "api.buffer.com"): [ORGS, chans, _created(), _status("sent", externalLink="https://www.tiktok.com/@aithisweek/video/1")]})
    out = social.Buffer("key", http=http, sleep=lambda s: None).post("tiktok", "cap", video_url="https://example.com/a.mp4")
    assert out["url"].startswith("https://www.tiktok.com/") and out["via"] == "buffer"
    body = [c for c in http.calls if "createPost" in str(c)][0]
    assert '"tiktok": {"isAiGenerated": true}' in json.dumps(body) and "ch-tt" in json.dumps(body)


def _tiktok_env(monkeypatch, buffer=True, native=True):
    for k in ("BUFFER_API_KEY", "COMPOSIO_API_KEY", "TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    if buffer:
        monkeypatch.setenv("BUFFER_API_KEY", "b")
    if native:
        for k in ("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN"):
            monkeypatch.setenv(k, "x")
    monkeypatch.setattr(social, "tiktok_poster", lambda cfg: (lambda e, local: {"url": "in your TikTok drafts"}))


TT_CFG = {**CFG, "social": {**CFG["social"], "platforms": ["tiktok"], "tiktok_via": "buffer"}}
TT_ENTRY = {"url": "https://example.com/a.mp4", "title": "Clip", "captions": {"tiktok": "TT text"}}


def test_tiktok_goes_through_buffer_when_set(monkeypatch):
    _tiktok_env(monkeypatch)
    calls = []
    monkeypatch.setattr(social.Buffer, "post", lambda self, service, text, **kw: calls.append((service, text, kw)) or {"via": "buffer"})
    assert social.posters(TT_CFG)["tiktok"](TT_ENTRY, None) == {"via": "buffer"}
    assert calls == [("tiktok", "TT text", {"video_url": "https://example.com/a.mp4", "dedupe_days": 7,
                                                "thumbnail_url": ""})]


def test_tiktok_falls_back_to_drafts_when_buffer_has_no_tiktok_channel(monkeypatch):
    _tiktok_env(monkeypatch)

    def refuse(self, service, text, **kw):
        raise RuntimeError("Buffer: tiktok is not connected in Buffer")
    monkeypatch.setattr(social.Buffer, "post", refuse)
    assert social.posters(TT_CFG)["tiktok"](TT_ENTRY, None) == {"url": "in your TikTok drafts"}


def test_tiktok_buffer_failure_after_posting_is_not_retried_as_a_draft(monkeypatch):
    _tiktok_env(monkeypatch)

    def fail(self, service, text, **kw):
        raise RuntimeError("Buffer tiktok: publishing failed")
    monkeypatch.setattr(social.Buffer, "post", fail)
    with pytest.raises(RuntimeError, match="publishing failed"):
        social.posters(TT_CFG)["tiktok"](TT_ENTRY, None)


def test_tiktok_via_buffer_needs_only_the_buffer_key(monkeypatch):
    _tiktok_env(monkeypatch, native=False)
    monkeypatch.setattr(social.Buffer, "post", lambda self, *a, **kw: {"via": "buffer"})
    assert social.posters(TT_CFG)["tiktok"](TT_ENTRY, None) == {"via": "buffer"}
    _tiktok_env(monkeypatch, buffer=False)
    assert social.posters(TT_CFG)["tiktok"](TT_ENTRY, None) == {"url": "in your TikTok drafts"}


def test_settings_route_tiktok_through_buffer():
    import yaml
    s = yaml.safe_load((Path(__file__).resolve().parents[1] / "config/settings.yaml").read_text(encoding="utf-8"))
    assert s["social"]["tiktok_via"] == "buffer"


def test_captions_link_the_latest_episode_when_one_is_public(monkeypatch):
    from pipeline.publish import playlists
    monkeypatch.setattr(playlists, "latest_episode_url", lambda root=None, **k: "https://youtu.be/abc")
    cfg = {"publish": {}, "social": {"channel_url": "https://www.youtube.com/@AIThisWeekME"}}
    yt = social.caption({"title": "S"}, cfg, "en", "youtube")
    assert "Latest full episode: https://youtu.be/abc" in yt and "Channel: https://www.youtube.com/@AIThisWeekME" in yt
    assert "link in bio" in social.caption({"title": "S"}, cfg, "en", "tiktok")


def test_a_short_with_a_licensed_photo_credits_its_author_and_licence(tmp_path, monkeypatch):
    """CC BY / BY-SA photos need attribution where they are shown: the Short's own caption."""
    from pipeline.publish import playlists
    monkeypatch.setattr(playlists, "latest_episode_url", lambda root=None, **k: None)
    cfg = {"publish": {}, "social": {}}
    credits = [{"provider": "Wikimedia Commons", "author": "Jane Doe", "license": "CC BY-SA 4.0", "title": "File:a.jpg"},
               {"provider": "pixabay", "author": "someone"}]
    for platform in ("youtube", "tiktok", "instagram", "linkedin", "facebook"):
        text = social.caption({"title": "S"}, cfg, "en", platform, credits=credits)
        assert "Photo: Jane Doe, CC BY-SA 4.0, via Wikimedia Commons" in text
        assert "someone" not in text
    assert "Photo" not in social.caption({"title": "S"}, cfg, "en", "youtube")


def test_plan_week_reads_the_photo_credits_of_the_render(tmp_path):
    out = week(tmp_path, 1)
    (out / "credits.json").write_text(json.dumps([{"provider": "Wikimedia Commons", "author": "Jane Doe",
                                                   "license": "CC BY 2.0", "title": "File:a.jpg"}]))
    new = social.plan_week(out, CFG, [], lambda f: f, datetime(2026, 11, 2, tzinfo=timezone.utc))
    assert all("Photo: Jane Doe, CC BY 2.0, via Wikimedia Commons" in c for c in new[0]["captions"].values())


def test_a_short_that_asks_leads_its_caption_with_the_question_and_carries_it_to_the_queue(tmp_path, monkeypatch):
    """Founder 2026-11-27: the question is the caption's first line on every platform."""
    from pipeline.publish import playlists
    monkeypatch.setattr(playlists, "latest_episode_url", lambda root=None, **k: None)
    q = "Would your company trust one cloud provider now?"
    for platform in ("youtube", "tiktok", "instagram", "linkedin", "facebook"):
        text = social.caption({"title": "Six Outages", "question": q}, CFG, "en", platform)
        assert text.startswith(q + " Answer in the comments.")
    assert social.caption({"title": "S"}, CFG, "en", "youtube").startswith("S")
    out = week(tmp_path, 1)
    (out / "shorts" / "shorts.json").write_text(json.dumps([{"title": "Six Outages", "file": "short_01.mp4", "question": q}]))
    new = social.plan_week(out, CFG, [], lambda f: f, datetime(2026, 11, 2, tzinfo=timezone.utc))
    assert new[0]["question"] == q


class FakeYT:
    def __init__(self, fail=False):
        self.sent, self.fail = [], fail

    def commentThreads(self):
        return self

    def insert(self, part, body):
        self.sent.append(body)
        return self

    def execute(self):
        if self.fail:
            raise RuntimeError("quota")
        return {"id": "c1"}


def test_the_channel_asks_the_question_as_the_first_comment_and_a_failure_never_stops_the_post():
    yt = FakeYT()
    assert social.ask_first(yt, "vid", {"question": "Yes or no?"}) == "c1"
    assert yt.sent[0]["snippet"]["videoId"] == "vid"
    assert yt.sent[0]["snippet"]["topLevelComment"]["snippet"]["textOriginal"].startswith("Yes or no?")
    assert social.ask_first(FakeYT(), "vid", {}) == ""
    assert social.ask_first(FakeYT(fail=True), "vid", {"question": "Yes or no?"}) == ""


# ── Covers on the other platforms (founder 2026-12-02) ──────────────────────────
def test_instagram_reel_carries_its_cover():
    http = FakeHttp({("GET", "/me"): {"user_id": "17841"}, ("POST", "/17841/media_publish"): {"id": "M1"},
                     ("POST", "/17841/media"): {"id": "C1"}, ("GET", "/C1"): [{"status_code": "FINISHED"}]})
    ig = social.Instagram("tok", http=http, sleep=lambda s: None)
    assert ig.post_reel("https://x/v.mp4", "caption", cover_url="https://x/c.jpg") == "M1"
    media = next(kw for m, u, kw in http.calls if u.endswith("/17841/media"))
    assert media["data"]["cover_url"] == "https://x/c.jpg" and ig.cover == "set"


def test_instagram_refusing_the_cover_still_posts_the_reel_and_says_so():
    class Picky(FakeHttp):
        def post(self, url, **kw):
            if "cover_url" in kw.get("data", {}):
                self.calls.append(("POST", url, kw))
                return Resp({"error": {"message": "bad cover"}}, 400)
            return super().post(url, **kw)
    http = Picky({("GET", "/me"): {"user_id": "17841"}, ("POST", "/17841/media_publish"): {"id": "M1"},
                  ("POST", "/17841/media"): {"id": "C1"}, ("GET", "/C1"): [{"status_code": "FINISHED"}]})
    ig = social.Instagram("tok", http=http, sleep=lambda s: None)
    assert ig.post_reel("https://x/v.mp4", "caption", cover_url="https://x/c.jpg") == "M1"
    tries = [kw["data"] for m, u, kw in http.calls if u.endswith("/17841/media")]
    assert "cover_url" in tries[0] and "cover_url" not in tries[1] and ig.cover.startswith("refused:")


def test_composio_instagram_reel_carries_its_cover():
    cp, http = _composio(_done({"id": "c1"}), _done({"id": "m1"}), _done({"id": "m1", "permalink": "https://i/X"}))
    res = cp.post("instagram", "Caption", video_url="https://e/a.mp4", cover_url="https://e/c.jpg")
    assert _call(http, 0)[1]["cover_url"] == "https://e/c.jpg" and res["cover"] == "set"


def test_composio_refusing_the_cover_still_posts_the_reel_and_says_so():
    cp, http = _composio({"successful": False, "error": "unknown argument cover_url", "data": None},
                         _done({"id": "c1"}), _done({"id": "m1"}), _done({"id": "m1", "permalink": "https://i/X"}))
    res = cp.post("instagram", "Caption", video_url="https://e/a.mp4", cover_url="https://e/c.jpg")
    assert "cover_url" not in _call(http, 1)[1] and res["media_id"] == "m1" and res["cover"].startswith("refused:")
    assert [_call(http, n)[0] for n in range(3)].count("INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH") == 1   # published once


def _linkedin_http(calls, thumb_status=200):
    class Http:
        def get(self, url, **kw):
            return Hdr({"sub": "abc"}) if url.endswith("/v2/userinfo") else Hdr({"status": "AVAILABLE"})

        def post(self, url, **kw):
            calls.append(("POST", url, kw.get("json")))
            if "initializeUpload" in url:
                want = kw["json"]["initializeUploadRequest"]["uploadThumbnail"]
                return Hdr({"value": {"video": "urn:li:video:V", "uploadToken": "",
                                      **({"thumbnailUploadUrl": "https://up/thumb"} if want else {}),
                                      "uploadInstructions": [{"uploadUrl": "https://up/1", "firstByte": 0, "lastByte": 9}]}})
            return Hdr({}, 201, {"x-restli-id": "urn:li:share:9"})

        def put(self, url, **kw):
            calls.append(("PUT", url, kw.get("headers")))
            return Hdr({}, thumb_status if url.endswith("thumb") else 200, {"ETag": "e1"})
    return Http()


def test_linkedin_video_carries_its_cover_before_the_upload_is_finished(tmp_path):
    f, c, calls = tmp_path / "v.mp4", tmp_path / "c.jpg", []
    f.write_bytes(b"y" * 10)
    c.write_bytes(b"j")
    res = social.LinkedIn("tok", http=_linkedin_http(calls), sleep=lambda s: None).post_video(f, "text", "Title", cover=c)
    order = [x[1] for x in calls]
    assert order.index("https://up/thumb") < next(i for i, u in enumerate(order) if "finalizeUpload" in u)
    thumb = next(x for x in calls if x[1] == "https://up/thumb")
    assert thumb[2]["media-type-family"] == "STILLIMAGE" and res["cover"] == "set"


def test_linkedin_refusing_the_cover_still_posts_the_video_and_says_so(tmp_path):
    f, c, calls = tmp_path / "v.mp4", tmp_path / "c.jpg", []
    f.write_bytes(b"y" * 10)
    c.write_bytes(b"j")
    res = social.LinkedIn("tok", http=_linkedin_http(calls, 403), sleep=lambda s: None).post_video(f, "text", "Title", cover=c)
    assert res["url"].endswith("urn:li:share:9") and res["cover"].startswith("refused:")


def test_linkedin_without_a_cover_asks_for_no_thumbnail_slot(tmp_path):
    f, calls = tmp_path / "v.mp4", []
    f.write_bytes(b"y" * 10)
    res = social.LinkedIn("tok", http=_linkedin_http(calls), sleep=lambda s: None).post_video(f, "text", "Title")
    assert calls[0][2]["initializeUploadRequest"]["uploadThumbnail"] is False and "cover" not in res


def test_the_queue_carries_a_jpeg_cover_for_the_platforms_that_need_one(tmp_path):
    out = week(tmp_path, 1)
    meta = [{"title": "Clip 1", "file": "short_01.mp4", "cover": "short_01_cover.png"}]
    (out / "shorts" / "shorts.json").write_text(json.dumps(meta))
    (out / "shorts" / "short_01_cover.png").write_bytes(b"x")
    e = social.plan_week(out, CFG, [], lambda f: f"https://x/{f}", datetime(2026, 11, 15, 10, tzinfo=timezone.utc))[0]
    assert e["cover_jpg"] == "2026-W45-en-short-01-cover.jpg" and e["cover_jpg_url"] == "https://x/2026-W45-en-short-01-cover.jpg"


# ── Settling "unconfirmed" Buffer posts on a later run (2026-12-11: an Arabic TikTok Short was live while the
#    record still said unconfirmed, because Buffer's status check outlasted the 900 s wait) ────────────────────
def test_buffer_unconfirmed_names_buffer_so_a_later_run_can_ask_again():
    bf, _ = _buffer(_created(), *[_status("sending") for _ in range(4)])
    with pytest.raises(social.Unconfirmed) as exc:
        bf.post("instagram", "x", video_url="https://example.com/a.mp4", wait_s=30)
    assert exc.value.via == "buffer" and exc.value.ref == "p1"


def test_post_due_records_which_service_left_a_post_unconfirmed():
    q = [{"id": "s#1", "approved": True, "due": "2026-12-01T00:00:00Z", "file": "a.mp4", "posts": {"tiktok": {}}}]

    def slow(e, local):
        raise social.Unconfirmed("Buffer tiktok: post p9 still sending after 900 s", ref="p9", via="buffer")
    social.post_due(q, CFG, lambda e: Path("a.mp4"), {"tiktok": slow}, now=datetime(2026, 12, 2, tzinfo=timezone.utc))
    r = q[0]["posts"]["tiktok"]
    assert r["status"] == "unconfirmed" and r["ref"] == "p9" and r["via"] == "buffer"


def _unconfirmed(platform="tiktok", **rec):
    base = {"status": "unconfirmed", "attempts": 1, "ref": "p1", "at": "2026-12-11T07:46:54Z",
            "error": "Buffer tiktok: post p1 still sending after 900 s"}
    return {"id": "s#1", "title": "T", "posts": {platform: {**base, **rec}}}


def _status_only(*responses):
    http = FakeHttp({("POST", "api.buffer.com"): list(responses)})
    return social.Buffer("key", http=http, sleep=lambda s: None), http


def test_settle_records_a_buffer_post_that_went_live_after_the_wait():
    bf, http = _status_only(_status("sent", externalLink="https://tiktok.com/@aithisweek/video/77"))
    q = [_unconfirmed()]                                    # an older record: no "via", the error names Buffer
    lines = social.settle_unconfirmed(q, bf)
    r = q[0]["posts"]["tiktok"]
    assert r["status"] == "posted" and r["url"] == "https://tiktok.com/@aithisweek/video/77"
    assert r["buffer_id"] == "p1" and r["via"] == "buffer" and "ref" not in r and "error" not in r
    assert r["attempts"] == 1 and r["at"] == "2026-12-11T07:46:54Z"
    assert lines and lines[0].startswith("✅") and len(http.calls) == 1


def test_settle_turns_a_buffer_publishing_error_into_an_ordinary_failure():
    bf, _ = _status_only(_status("error", error={"message": "TikTok rejected the video"}))
    q = [_unconfirmed(via="buffer")]
    lines = social.settle_unconfirmed(q, bf)
    r = q[0]["posts"]["tiktok"]
    assert r["status"] == "failed" and "TikTok rejected the video" in r["error"] and "ref" not in r
    assert lines[0].startswith("❌")


def test_settle_leaves_a_post_still_sending_or_unreadable_for_next_time():
    bf, _ = _status_only(_status("sending"))
    q = [_unconfirmed(via="buffer")]
    lines = social.settle_unconfirmed(q, bf)
    assert q[0]["posts"]["tiktok"]["status"] == "unconfirmed" and lines[0].startswith("⏳")
    bf, _ = _status_only({"errors": [{"message": "Unauthorized"}]})
    lines = social.settle_unconfirmed(q, bf)
    assert q[0]["posts"]["tiktok"]["status"] == "unconfirmed" and lines[0].startswith("⏳")


def test_settle_never_touches_unconfirmed_posts_from_other_services():
    bf, http = _status_only()
    q = [_unconfirmed("instagram", error="Composio Instagram Reel: published without an id back", ref="c1"),
         _unconfirmed("youtube", error="YouTube: upload made, status not read", ref="", via=""),
         {"id": "s#2", "posts": {"tiktok": {"status": "posted", "via": "buffer", "buffer_id": "p2"}}}]
    assert social.settle_unconfirmed(q, bf) == [] and http.calls == []
    assert q[0]["posts"]["instagram"]["status"] == "unconfirmed"


def test_a_link_free_platform_gets_no_link_and_the_others_keep_theirs(monkeypatch):
    """Channel strategy 2026-12-06: feeds rank a post with a link lower. Off by default (social.link_free)."""
    from pipeline.publish import playlists
    monkeypatch.setattr(playlists, "latest_episode_url", lambda root=None, **kw: "https://youtu.be/abc")
    s = {"channel_url": "https://www.youtube.com/@AIThisWeekME", "follow": {"Instagram": "https://www.instagram.com/x"}}
    before = {p: social.caption({"title": "S"}, {"publish": {}, "social": s}, "en", p) for p in ("facebook", "linkedin")}
    assert all("https://youtu.be/abc" in c and "Follow us" in c for c in before.values())     # unchanged when unset
    cfg = {"publish": {}, "social": {**s, "link_free": ["facebook", "linkedin"]}}
    for platform in ("facebook", "linkedin"):
        text = social.caption({"title": "S"}, cfg, "en", platform)
        assert "http" not in text and "link in bio" not in text
        assert "Full episode on YouTube: @AIThisWeekME" in text and "AI digital twin" in text
    assert "الحلقة الكاملة على يوتيوب: @AIThisWeekME" in social.caption({"title": "S"}, cfg, "ar", "facebook")
    assert "https://youtu.be/abc" in social.caption({"title": "S"}, cfg, "en", "youtube")


def test_the_send_prompt_goes_on_instagram_only_and_only_when_written(monkeypatch):
    """Instagram ranks on sends: one fixed line, the founder's words, empty by default (social.send_prompt)."""
    from pipeline.publish import playlists
    monkeypatch.setattr(playlists, "latest_episode_url", lambda root=None, **kw: None)
    assert social.caption({"title": "S"}, CFG, "en", "instagram") == social.caption(
        {"title": "S"}, {**CFG, "social": {**CFG["social"], "send_prompt": {"en": "", "ar": ""}}}, "en", "instagram")
    cfg = {**CFG, "social": {**CFG["social"], "send_prompt": {"en": "Send this to whoever runs IT."}}}
    text = social.caption({"title": "S", "question": "Q?"}, cfg, "en", "instagram")
    assert text.split("\n\n")[:3] == ["Q? Answer in the comments.", "S", "Send this to whoever runs IT."]
    assert "Send this" not in social.caption({"title": "S"}, cfg, "en", "tiktok")
    assert "Send this" not in social.caption({"title": "S"}, cfg, "ar", "instagram")      # no Arabic line written
    both = {**cfg, "social": {**cfg["social"], "send_prompt_platforms": ["instagram", "facebook"]}}
    assert "Send this" in social.caption({"title": "S"}, both, "en", "facebook")


def test_the_channel_strategy_switches_ship_off():
    """Merging the channel-strategy work changes nothing that is posted until the founder turns a switch on."""
    from pipeline.config import load_settings
    cfg = load_settings()
    s, p = cfg["social"], cfg["publish"]
    assert s["link_free"] == [] and not any(s["send_prompt"].values())
    assert p["first_comment"]["sources"] == 0 and p["studio_checklist"] is False


# ── Instagram through our own Meta app (2026-12-12): a Facebook-login token (EAA…) on graph.facebook.com ─────
IG_CFG = {**CFG, "social": {**CFG["social"], "platforms": ["instagram"], "instagram_user_id": "1784"}}
IG_ENTRY = {"url": "https://example.com/a.mp4", "title": "Clip", "captions": {"instagram": "IG text"}}


def test_instagram_with_a_given_account_posts_on_the_facebook_graph_host():
    http = FakeHttp({("POST", "/1784/media_publish"): {"id": "M1"}, ("POST", "/1784/media"): {"id": "C1"},
                     ("GET", "/C1"): {"status_code": "FINISHED"}, ("GET", "/M1"): {"permalink": "https://www.instagram.com/reel/X/"},
                     ("GET", "/1784"): {"username": "aithisweekme"}})
    ig = social.Instagram("tok", base=social.FB_GRAPH, uid="1784", http=http, sleep=lambda s: None)
    assert ig.whoami() == "aithisweekme"
    assert ig.post_reel("https://x/v.mp4", "caption") == "M1" and ig.stage == "done"
    assert ig.permalink("M1") == "https://www.instagram.com/reel/X/"
    assert all(u.startswith("https://graph.facebook.com/v23.0/") for m, u, kw in http.calls)
    assert not any(u.endswith("/me") for m, u, kw in http.calls)          # the account is given, not looked up


def _own_app(monkeypatch, whoami=lambda self: "aithisweekme"):
    for k in ("INSTAGRAM_TOKEN", "BUFFER_API_KEY", "COMPOSIO_API_KEY", "INSTAGRAM_USER_ID"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("INSTAGRAM_GRAPH_TOKEN", "EAAtoken")
    monkeypatch.setattr(social.Instagram, "whoami", whoami)
    monkeypatch.setattr(social.Instagram, "permalink", lambda self, mid: f"https://www.instagram.com/reel/{mid}/")


def test_own_app_token_posts_the_reel_and_records_its_link(monkeypatch):
    _own_app(monkeypatch)
    seen = {}

    def reel(self, url, text, cover_url="", **kw):
        seen.update(base=self.base, uid=self.uid, url=url, text=text)
        self.ai_label, self.cover, self.stage = "set", "no cover", "done"
        return "M1"
    monkeypatch.setattr(social.Instagram, "post_reel", reel)
    res = social.posters(IG_CFG)["instagram"](IG_ENTRY, None)
    assert res == {"media_id": "M1", "url": "https://www.instagram.com/reel/M1/", "via": "own app", "ai_label": "set"}
    assert seen == {"base": social.FB_GRAPH, "uid": "1784", "url": "https://example.com/a.mp4", "text": "IG text"}


def test_own_app_token_that_does_not_answer_leaves_instagram_with_the_relay(monkeypatch):
    def refused(self):
        raise RuntimeError("Instagram: HTTP 400 [190]: Invalid OAuth access token")
    _own_app(monkeypatch, whoami=refused)
    assert "instagram" not in social.posters(IG_CFG)                       # no relay either: not connected
    monkeypatch.setenv("COMPOSIO_API_KEY", "c")
    monkeypatch.setattr(social.Composio, "post", lambda self, *a, **kw: {"via": "composio"})
    assert social.posters(IG_CFG)["instagram"](IG_ENTRY, None) == {"via": "composio"}


def test_own_app_needs_the_account_id_or_the_relay_carries_it(monkeypatch):
    _own_app(monkeypatch)
    monkeypatch.setenv("COMPOSIO_API_KEY", "c")
    monkeypatch.setattr(social.Composio, "post", lambda self, *a, **kw: {"via": "composio"})
    cfg = {**IG_CFG, "social": {k: v for k, v in IG_CFG["social"].items() if k != "instagram_user_id"}}
    assert social.posters(cfg)["instagram"](IG_ENTRY, None) == {"via": "composio"}


def test_own_app_refusing_before_anything_is_published_falls_back_to_the_relay(monkeypatch):
    _own_app(monkeypatch)
    monkeypatch.setenv("COMPOSIO_API_KEY", "c")
    monkeypatch.setattr(social.Composio, "post", lambda self, *a, **kw: {"via": "composio"})

    def refuses_container(self, url, text, cover_url="", **kw):
        self.stage = "create"
        raise RuntimeError("Instagram: HTTP 400 [100]: Invalid parameter")
    monkeypatch.setattr(social.Instagram, "post_reel", refuses_container)
    res = social.posters(IG_CFG)["instagram"](IG_ENTRY, None)
    assert res["via"] == "composio" and res["note"].startswith("own app refused")


def test_own_app_failing_at_publish_is_never_sent_again_through_the_relay(monkeypatch):
    _own_app(monkeypatch)
    monkeypatch.setenv("COMPOSIO_API_KEY", "c")
    sent = []
    monkeypatch.setattr(social.Composio, "post", lambda self, *a, **kw: sent.append(a) or {"via": "composio"})

    def fails_at_publish(self, url, text, cover_url="", **kw):
        self.stage = "publish"
        raise RuntimeError("Instagram: HTTP 500: unknown")
    monkeypatch.setattr(social.Instagram, "post_reel", fails_at_publish)
    with pytest.raises(social.Unconfirmed):
        social.posters(IG_CFG)["instagram"](IG_ENTRY, None)
    assert sent == []


def test_an_instagram_login_token_still_comes_first(monkeypatch):
    _own_app(monkeypatch)
    monkeypatch.setenv("INSTAGRAM_TOKEN", "IGAAtoken")
    monkeypatch.setattr(social, "instagram_poster", lambda cfg: "login-route")
    assert social.posters(IG_CFG)["instagram"] == "login-route"
