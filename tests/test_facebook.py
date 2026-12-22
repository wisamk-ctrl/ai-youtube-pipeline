from pathlib import Path

from pipeline.publish.social import FacebookPage, caption


class R:
    def __init__(self, code=200, data=None, url=""):
        self.status_code, self._d, self.url, self.text = code, data or {}, url, ""
    def json(self): return self._d


class Http:
    def __init__(self): self.calls = []
    def post(self, url, data=None, headers=None, files=None, timeout=None):
        self.calls.append(("POST", url, data, headers))
        if url.endswith("/video_reels") and data.get("upload_phase") == "start":
            return R(data={"video_id": "V1"})
        if "rupload" in url:
            return R(data={"success": True})
        if url.endswith("/videos"):
            return R(data={"id": "EP1"})
        return R(data={"success": True, "id": "P_1"})
    def get(self, url, params=None, timeout=None):
        self.calls.append(("GET", url, params, None))
        return R(data={"status": {"uploading_phase": {"status": "complete"}}})


def test_reel_is_started_fetched_and_published():
    h = Http()
    vid = FacebookPage("123", "tok", http=h, sleep=lambda s: None).post_reel("https://x/clip.mp4", "Caption")
    assert vid == "V1"
    upload = [c for c in h.calls if "rupload" in c[1]][0]
    assert upload[3]["file_url"] == "https://x/clip.mp4" and upload[3]["Authorization"] == "OAuth tok"
    finish = h.calls[-1][2]
    assert finish["upload_phase"] == "finish" and finish["video_state"] == "PUBLISHED" and finish["description"] == "Caption"


def test_facebook_caption_carries_the_channel_link():
    cfg = {"social": {"channel_url": "https://youtube.com/@x"}, "publish": {"hashtags_en": ["#AI"]}}
    assert "https://youtube.com/@x" in caption({"title": "T"}, cfg, "en", "facebook")


def test_captions_point_to_instagram_and_tiktok_not_the_whatsapp_channel():
    """Founder 2026-11-28: the WhatsApp Channel is no longer promoted; Instagram and TikTok are."""
    cfg = {"social": {"channel_url": "https://youtube.com/@x",
                      "follow": {"Instagram": "https://www.instagram.com/ig", "TikTok": "https://www.tiktok.com/@tt"}},
           "publish": {"hashtags_en": ["#AI"]}}
    for p in ("youtube", "linkedin", "facebook"):
        c = caption({"title": "T"}, cfg, "en", p)
        assert "Instagram: https://www.instagram.com/ig" in c and "TikTok: https://www.tiktok.com/@tt" in c, p
        assert "whatsapp" not in c.lower(), p
    for p in ("instagram", "tiktok"):                      # links are not clickable there
        assert "https://www.instagram.com/ig" not in caption({"title": "T"}, cfg, "en", p)
    ar = caption({"title": "T"}, cfg, "ar", "youtube")
    assert "تابعونا" in ar and "https://www.tiktok.com/@tt" in ar


def test_whatsapp_kit_is_for_the_status_only():
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from channel import kit_body
    b = kit_body("California sues OpenAI #Shorts", "https://youtu.be/x", "https://r/clip.mp4", True, "https://yt/@c")
    assert "WhatsApp Channel" not in b and "My status" in b and "⚡ California sues OpenAI" in b and "#Shorts" not in b
    assert "https://r/clip.mp4" in b

def test_the_kit_lists_the_studio_only_steps_when_the_switch_is_on():
    """Channel strategy 2026-12-06: end screen, card, Test & Compare, the pin and a Short's related video are
    Studio-only. Off by default (publish.studio_checklist)."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from channel import kit_body
    assert "YouTube Studio" not in kit_body("Ep", "https://youtu.be/x", "", False)
    ep = kit_body("Ep", "https://youtu.be/x", "", False, studio=True)
    assert "End screen" in ep and "Test & Compare" in ep and "Related video" not in ep and "My status" in ep
    short = kit_body("S #Shorts", "https://youtu.be/y", "https://r/c.mp4", True, studio=True)
    assert "Related video" in short and "End screen" not in short


# ── Our own Page token (2026-12-12): the AI label, and Composio as the fallback ────────────────────────────
def test_reel_is_marked_ai_generated_like_the_relay_does():
    h = Http()
    fb = FacebookPage("123", "tok", http=h, sleep=lambda s: None)
    fb.post_reel("https://x/clip.mp4", "Caption")
    assert h.calls[-1][2]["is_ai_generated"] == "true" and fb.ai_label == "set" and fb.stage == "done"


def test_reel_still_posts_when_facebook_refuses_the_ai_flag():
    class Refuses(Http):
        def post(self, url, data=None, headers=None, files=None, timeout=None):
            if data and data.get("upload_phase") == "finish" and "is_ai_generated" in data:
                self.calls.append(("POST", url, data, headers))
                return R(400, {"error": {"message": "(#100) Invalid parameter is_ai_generated", "code": 100}})
            return super().post(url, data=data, headers=headers, files=files, timeout=timeout)
    h = Refuses()
    fb = FacebookPage("123", "tok", http=h, sleep=lambda s: None)
    assert fb.post_reel("https://x/clip.mp4", "Caption") == "V1"
    assert fb.ai_label.startswith("refused:") and "is_ai_generated" not in h.calls[-1][2]


def _own_page(monkeypatch, reel):
    from pipeline.publish import social
    for k in ("BUFFER_API_KEY", "INSTAGRAM_TOKEN", "INSTAGRAM_GRAPH_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("FACEBOOK_PAGE_ID", "123")
    monkeypatch.setenv("FACEBOOK_PAGE_TOKEN", "tok")
    monkeypatch.setenv("COMPOSIO_API_KEY", "c")
    sent = []
    monkeypatch.setattr(social.Composio, "post", lambda self, *a, **kw: sent.append(a) or {"via": "composio"})
    monkeypatch.setattr(social.FacebookPage, "post_reel", reel)
    entry = {"url": "https://example.com/a.mp4", "title": "Clip", "captions": {"facebook": "FB text"}}
    return social, social.posters({"social": {"platforms": ["facebook"]}})["facebook"], entry, sent


def test_own_page_token_posts_and_records_the_label(monkeypatch):
    def reel(self, url, text, **kw):
        self.ai_label, self.stage = "set", "done"
        return "V9"
    social, post, entry, sent = _own_page(monkeypatch, reel)
    assert post(entry, None) == {"video_id": "V9", "url": "https://www.facebook.com/reel/V9", "via": "own app", "ai_label": "set"}
    assert sent == []


def test_own_page_token_refused_before_publishing_goes_through_the_relay(monkeypatch):
    def reel(self, url, text, **kw):
        self.stage = "start"
        raise RuntimeError("Facebook: HTTP 400 [190]: Error validating access token")
    social, post, entry, sent = _own_page(monkeypatch, reel)
    res = post(entry, None)
    assert res["via"] == "composio" and res["note"].startswith("own token refused") and len(sent) == 1


def test_own_page_token_failing_at_publish_is_unconfirmed_and_not_sent_again(monkeypatch):
    import pytest

    def reel(self, url, text, **kw):
        self.stage = "publish"
        raise RuntimeError("Facebook: HTTP 500: unknown")
    social, post, entry, sent = _own_page(monkeypatch, reel)
    with pytest.raises(social.Unconfirmed):
        post(entry, None)
    assert sent == []


def test_the_facebook_sign_in_link_asks_only_for_permissions_the_app_has(monkeypatch):
    """2026-12-12: Meta answered "Invalid Scopes: publish_video"; Page Reels and videos need only these three."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts import connect
    assert connect.FB_SCOPES == "pages_show_list,pages_manage_posts,pages_read_engagement,read_insights"


def test_a_plain_refusal_at_the_finish_call_is_marked_as_not_published():
    import pytest

    class Refuses(Http):
        def post(self, url, data=None, headers=None, files=None, timeout=None):
            if data and data.get("upload_phase") == "finish":
                return R(400, {"error": {"message": "(#200) Permissions error", "code": 200}})
            return super().post(url, data=data, headers=headers, files=files, timeout=timeout)
    fb = FacebookPage("123", "tok", http=Refuses(), sleep=lambda s: None)
    with pytest.raises(RuntimeError, match="Permissions error"):
        fb.post_reel("https://x/clip.mp4", "Caption")
    assert fb.stage == "refused"          # so the poster may send it through the relay instead


class ChunkHttp:
    """Facebook's chunked Page-video upload: start → transfer (offsets from Facebook) → finish."""
    def __init__(self, size, step=4, fail=None):
        self.size, self.step, self.fail, self.calls = size, step, fail, []
    def post(self, url, data=None, headers=None, files=None, timeout=None):
        chunk = files["video_file_chunk"][1] if files else None
        self.calls.append((url, dict(data or {}), chunk))
        if self.fail and self.fail(url, data):
            return R(413, {}, url)
        ph = (data or {}).get("upload_phase")
        if ph == "start":
            return R(data={"upload_session_id": "S1", "video_id": "EP9", "start_offset": "0", "end_offset": str(min(self.step, self.size))})
        if ph == "transfer":
            nxt = int(data["start_offset"]) + len(chunk)
            return R(data={"start_offset": str(nxt), "end_offset": str(min(nxt + self.step, self.size))})
        if ph == "finish":
            return R(data={"success": True})
        return R(data={"id": "EP1"})


def test_episode_goes_up_in_chunks_facebook_sizes(tmp_path):
    """2026-12-12: the GITEX wrap (a few hundred MB) got HTTP 413 as one request. The Page video now uses the
    chunked upload (upload_phase start/transfer/finish, still in Meta's Page Videos reference), with the
    offsets Facebook returns, and needs only the Page token."""
    f = tmp_path / "ep.mp4"
    f.write_bytes(b"0123456789")
    h = ChunkHttp(10, step=4)
    assert FacebookPage("123", "tok", http=h).post_video(f, "Title", "Text") == "EP9"
    phases = [c[1].get("upload_phase") for c in h.calls]
    assert phases == ["start", "transfer", "transfer", "transfer", "finish"]
    assert h.calls[0][1]["file_size"] == "10"
    assert b"".join(c[2] for c in h.calls if c[2] is not None) == b"0123456789"
    assert all("graph-video.facebook.com" in c[0] and c[0].endswith("/123/videos") for c in h.calls)
    fin = h.calls[-1][1]
    assert fin["upload_session_id"] == "S1" and fin["title"] == "Title" and fin["description"] == "Text"
    assert all(c[1]["access_token"] == "tok" for c in h.calls)


def test_a_refused_chunk_names_no_page_id(tmp_path):
    """The Page id is stored as a secret, so an error that quotes it makes GitHub withhold the whole failure
    text from the alert (2026-12-12, #281). Facebook errors say <page> instead."""
    f = tmp_path / "ep.mp4"
    f.write_bytes(b"0123456789")
    h = ChunkHttp(10, fail=lambda url, data: data.get("upload_phase") == "transfer")
    import pytest
    with pytest.raises(RuntimeError) as e:
        FacebookPage("1536506582869115", "tok", http=h).post_video(f, "T", "X")
    assert "1536506582869115" not in str(e.value) and "<page>" in str(e.value) and "413" in str(e.value)
    assert "tok" not in str(e.value)
