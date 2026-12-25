"""Facebook Stories and picture posts (founder 2026-12-25)."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from pipeline.publish import facebook_posts as fp  # noqa: E402
from pipeline.publish.social import FacebookPage  # noqa: E402

NOW = datetime(2026, 12, 28, 6, 0, tzinfo=timezone.utc)


class R:
    def __init__(self, code=200, data=None):
        self.status_code, self._d, self.url, self.text = code, data or {}, "", json.dumps(data or {})

    def json(self):
        return self._d


class Http:
    def __init__(self, fail_at: str = ""):
        self.calls, self.fail_at, self.n = [], fail_at, 0

    def post(self, url, data=None, headers=None, files=None, timeout=None):
        self.calls.append((url, dict(data or {}), headers))
        step = url if "rupload" in url else url.rsplit("/", 1)[-1] + ":" + str((data or {}).get("upload_phase", ""))
        if self.fail_at and self.fail_at in step:
            return R(400, {"error": {"message": "refused"}})
        if (data or {}).get("upload_phase") == "start":
            return R(data={"video_id": "V1", "upload_url": "https://rupload.facebook.com/x"})
        self.n += 1
        return R(data={"success": True, "id": f"P{self.n}", "post_id": f"77_{self.n}"})

    def get(self, url, params=None, timeout=None):
        return R(data={"status": {"uploading_phase": {"status": "complete"}}})


def page(http):
    return FacebookPage("77", "tok", http=http, sleep=lambda s: None)


# --- the API calls ---------------------------------------------------------------------------------------------
def test_a_story_is_uploaded_from_the_link_and_published_with_the_ai_label():
    h = Http()
    fb = page(h)
    assert fb.post_story("https://x/clip.mp4") == "77_2"
    assert h.calls[0][0].endswith("/77/video_stories") and h.calls[0][1]["upload_phase"] == "start"
    assert "rupload" in h.calls[1][0] and h.calls[1][2]["file_url"] == "https://x/clip.mp4"
    done = h.calls[-1][1]
    assert done["upload_phase"] == "finish" and done["video_id"] == "V1" and done["is_ai_generated"] == "true"
    assert fb.stage == "done"


def test_a_story_refused_before_or_at_publish_says_so():
    for at, stage in (("video_stories:start", "start"), ("rupload", "upload"), ("video_stories:finish", "refused")):
        fb = page(Http(at))
        with pytest.raises(RuntimeError):
            fb.post_story("https://x/clip.mp4")
        assert fb.stage == stage


def test_slides_are_uploaded_unpublished_then_posted_together_in_order():
    h = Http()
    assert page(h).post_photos(["https://x/1.jpg", "https://x/2.jpg"], "Text", ["one", "two"]) == "P3"
    up = h.calls[:2]
    assert [c[1]["url"] for c in up] == ["https://x/1.jpg", "https://x/2.jpg"]
    assert all(c[0].endswith("/77/photos") and c[1]["published"] == "false" for c in up)
    assert [c[1]["alt_text_custom"] for c in up] == ["one", "two"]
    url, data, _ = h.calls[2]
    assert url.endswith("/77/feed") and data["message"] == "Text"
    assert json.loads(data["attached_media[0]"]) == {"media_fbid": "P1"}
    assert json.loads(data["attached_media[1]"]) == {"media_fbid": "P2"}


# --- Stories: which clip is due ----------------------------------------------------------------------------------
def reel(i, hours_ago, status="posted", **kw):
    at = (NOW - timedelta(hours=hours_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"id": i, "url": f"https://x/{i}.mp4", "posts": {"facebook": {"status": status, "at": at}}, **kw}


def test_only_a_reel_that_went_out_in_the_last_day_becomes_a_story_oldest_first():
    q = [reel("a", 30), reel("b", 3), reel("c", 10), reel("d", 1, status="unconfirmed"), {"id": "e", "posts": {}}]
    assert [e["id"] for e in fp.due_stories(q, {}, NOW)] == ["c", "b"]


def test_a_story_goes_out_once_and_a_failure_is_retried_three_times_at_most():
    q = [reel("a", 3)]
    for status, attempts, due in (("posted", 1, False), ("sending", 1, False), ("unconfirmed", 1, False),
                                  ("skipped", 1, False), ("failed", 2, True), ("failed", 3, False)):
        ledger = {"story:a": {"status": status, "attempts": attempts}}
        assert bool(fp.due_stories(q, ledger, NOW)) is due, (status, attempts)


# --- the record ----------------------------------------------------------------------------------------------------
class Page:
    def __init__(self, stage="done", exc=None):
        self.stage, self.at, self.exc = "", stage, exc

    def go(self):
        self.stage = self.at
        if self.exc:
            raise self.exc
        return "77_9"


def test_the_record_is_saved_before_the_call_and_a_doubtful_publish_is_never_sent_again():
    saved, ledger, p = [], {}, Page("publish", RuntimeError("timeout"))
    line = fp.send("story:a", ledger, p, p.go, lambda: saved.append(json.dumps(ledger)), NOW)
    assert json.loads(saved[0])["story:a"]["status"] == "sending"
    assert ledger["story:a"]["status"] == "unconfirmed" and line.startswith("⚠️")


def test_a_refusal_before_publishing_is_a_plain_failure():
    ledger, p = {}, Page("upload", RuntimeError("bad file"))
    assert fp.send("story:a", ledger, p, p.go, lambda: None, NOW).startswith("❌")
    assert ledger["story:a"]["status"] == "failed" and ledger["story:a"]["attempts"] == 1


def test_a_post_that_went_out_keeps_its_link():
    ledger, p = {}, Page()
    fp.send("2026-W51-en/slides", ledger, p, p.go, lambda: None, NOW)
    r = ledger["2026-W51-en/slides"]
    assert r["status"] == "posted" and r["url"] == "https://www.facebook.com/77_9" and "error" not in r


def test_a_run_that_died_mid_post_is_marked_doubtful_not_resent():
    ledger = {"story:a": {"status": "sending", "attempts": 1}}
    assert fp.settle(ledger) and ledger["story:a"]["status"] == "unconfirmed"


# --- approvals -----------------------------------------------------------------------------------------------------
def test_a_reply_names_the_kind_and_the_language():
    assert fp.parse_reply("facebook slides") == ("slides", ["en", "ar"])
    assert fp.parse_reply("Facebook picture AR\nthanks") == ("picture", ["ar"])
    for other in ("post slides", "facebook", "facebook slides fr", "facebook slides en now", ""):
        assert fp.parse_reply(other) is None, other


def test_the_week_comes_from_the_issue_title_only_in_its_exact_form():
    assert fp.issue_week("Facebook posts: 2026-W51") == "2026-W51"
    assert fp.issue_week("Facebook posts: ../../etc") == "" and fp.issue_week("Review: 2026-W51") == ""


def test_approved_posts_go_out_a_day_apart_english_first():
    ledger = {}
    fp.approve(ledger, "2026-W51", "slides", ["en", "ar"], NOW)
    fp.approve(ledger, "2026-W51", "picture", ["en"], NOW)
    assert ledger["2026-W51-en/slides"]["due"] == "2026-12-28T06:00:00Z"
    assert ledger["2026-W51/slides"]["due"] == "2026-12-29T06:00:00Z"
    assert ledger["2026-W51-en/picture"]["due"] == "2026-12-30T06:00:00Z"
    assert fp.due_posts(ledger, NOW) == ["2026-W51-en/slides"]
    assert fp.approve(ledger, "2026-W51", "slides", ["en"], NOW) == []          # approved already: unchanged


def test_a_story_does_not_push_the_posts_back():
    ledger = {"story:a": {"status": "posted", "at": "2026-12-28T05:00:00Z"}}
    fp.approve(ledger, "2026-W51", "slides", ["en"], NOW)
    assert ledger["2026-W51-en/slides"]["due"] == "2026-12-28T06:00:00Z"


def test_the_week_drafted_is_the_newest_public_weekly_episode():
    q = [{"week": "2026-W50", "status": "public", "release_at": "2026-12-13T14:00:00Z"},
         {"week": "2026-W51-en", "status": "public", "release_at": "2026-12-20T13:00:00Z"},
         {"week": "2026-s2e05-gulf-data-centres", "status": "public", "release_at": "2026-12-24T14:00:00Z"},
         {"week": "2026-W52-en", "status": "waiting", "release_at": "2026-12-27T13:00:00Z"}]
    assert fp.latest_week(q) == "2026-W51"


# --- words and the picture -----------------------------------------------------------------------------------------
DATA = {"cover": "C?", "close": "Watch", "post": "First line.", "question": "Cloud or own servers?",
        "stories": [{"headline": "No number here", "what": "w1"},
                    {"headline": "PIF buys <AI>", "number": "$49B", "number_label": "invested abroad", "what": "w2"}]}
CFG = {"social": {"hashtags_en": ["#UAE", "#AI", "#GCC", "#X"], "hashtags_ar": ["#الخليج"],
                  "hashtag_limits": {"facebook": 3}}}


def test_the_picture_shows_the_first_story_with_a_number_else_the_question():
    assert fp.picture_story(DATA)["number"] == "$49B"
    page_ = fp.picture_html(DATA, "en")
    assert "$49B" in page_ and "PIF buys &lt;AI&gt;" in page_ and page_.count('<section class="page') == 1
    q = {**DATA, "stories": DATA["stories"][:1]}
    assert fp.picture_story(q) is None and "Cloud or own servers?" in fp.picture_html(q, "en")
    assert 'dir="rtl"' in fp.picture_html(DATA, "ar")
    long = {**DATA, "stories": [{"headline": "h", "number": "49 مليار دولار"}]}
    assert "font-size:107px" in fp.picture_html(long, "ar") and "font-size:200px" in page_
    assert "110px/1.4" in page_ and "white-space:nowrap" in page_        # 2026-12-25: the foil cut the hamza off أسابيع


def test_captions_link_the_episode_and_keep_the_tag_limit():
    s = fp.text(DATA, CFG, "en", "https://youtu.be/x", "slides")
    assert s.startswith("First line.") and "Full episode: https://youtu.be/x" in s and s.count("#") == 3
    p = fp.text(DATA, CFG, "en", "", "picture")
    assert p.startswith("PIF buys <AI>") and "w2" in p and "Cloud or own servers?" in p and "Full episode" not in p
    assert "الحلقة الكاملة" in fp.text(DATA, CFG, "ar", "https://youtu.be/x", "slides")


# --- switches and wiring ---------------------------------------------------------------------------------------------
def test_both_parts_ship_switched_off():
    import yaml
    s = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))["social"]
    assert s["facebook_stories"] is False and s["facebook_posts"] is False


def test_only_the_owner_can_approve_and_the_reply_never_reaches_the_shell():
    import yaml
    text = (ROOT / ".github" / "workflows" / "facebook.yml").read_text(encoding="utf-8")
    jobs = yaml.safe_load(text)["jobs"]
    cond = jobs["approve"]["if"]
    assert "author_association == 'OWNER'" in cond and "github.repository_owner" in cond
    assert "'Facebook posts:'" in cond and "!github.event.issue.pull_request" in cond
    runs = "\n".join(str(st.get("run", "")) for j in jobs.values() for st in j["steps"])
    assert "github.event.comment" not in runs and "github.event.issue" not in runs and "inputs." not in runs


def test_the_record_merges_entry_by_entry():
    assert "data/facebook.json merge=jsonq" in (ROOT / ".gitattributes").read_text(encoding="utf-8")
