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
    line = fp.send("story:a", ledger, p, p.go, lambda k: saved.append(json.dumps(ledger)), NOW)
    assert json.loads(saved[0])["story:a"]["status"] == "sending"
    assert ledger["story:a"]["status"] == "unconfirmed" and line.startswith("⚠️")


def test_a_refusal_before_publishing_is_a_plain_failure():
    ledger, p = {}, Page("upload", RuntimeError("bad file"))
    assert fp.send("story:a", ledger, p, p.go, lambda k: None, NOW).startswith("❌")
    assert ledger["story:a"]["status"] == "failed" and ledger["story:a"]["attempts"] == 1


def test_a_post_that_went_out_keeps_its_link():
    ledger, p = {}, Page()
    fp.send("2026-W51-en/slides", ledger, p, p.go, lambda k: None, NOW)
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
def test_both_parts_have_a_switch():
    import yaml
    s = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))["social"]
    assert isinstance(s["facebook_stories"], bool) and isinstance(s["facebook_posts"], bool)


def test_only_the_owner_can_approve_and_the_reply_never_reaches_the_shell():
    import yaml
    text = (ROOT / ".github" / "workflows" / "facebook.yml").read_text(encoding="utf-8")
    jobs = yaml.safe_load(text)["jobs"]
    cond = jobs["approve"]["if"]
    assert "author_association == 'OWNER'" in cond and "github.repository_owner" in cond
    assert "'Facebook posts:'" in cond and "!github.event.issue.pull_request" in cond
    assert "github.event.issue.user.login == 'github-actions[bot]'" in cond
    for j in jobs.values():      # a queued or re-run job must read the record as it is now, not as it was when it was asked
        assert j["steps"][0]["with"]["ref"] == "main"
        assert "FACEBOOK_PAGE_TOKEN" not in j["env"]                # only the step that posts sees it
    runs = "\n".join(str(st.get("run", "")) for j in jobs.values() for st in j["steps"])
    assert "github.event.comment" not in runs and "github.event.issue" not in runs and "inputs." not in runs


def test_the_record_merges_entry_by_entry():
    assert "data/facebook.json merge=jsonq" in (ROOT / ".gitattributes").read_text(encoding="utf-8")


# --- the independent review of 2026-12-25 ------------------------------------------------------------------------------
def test_a_token_quoted_in_an_error_never_reaches_the_public_record(tmp_path):
    f = tmp_path / "facebook.json"
    exc = RuntimeError("Max retries: /v23.0/V1?fields=status&access_token=EAAsecretsecret " + "x" * 600)
    ledger, p = {}, Page("upload", exc)
    line = fp.send("story:a", ledger, p, p.go, lambda k: None, NOW)
    fp.put(f, "story:a", {**ledger["story:a"], "note": str(exc)})
    text = f.read_text() + line + json.dumps(ledger)
    assert "EAAsecret" not in text and text.count("access_token=***") == 4


def test_saving_one_record_keeps_what_another_job_added_meanwhile(tmp_path):
    f = tmp_path / "facebook.json"
    f.write_text(json.dumps({"2026-W51/slides": {"status": "approved"}}))
    fp.put(f, "story:a", {"status": "posted"})
    assert set(json.loads(f.read_text())) == {"2026-W51/slides", "story:a"}


def test_nothing_is_published_when_the_record_cannot_be_saved_first():
    def no_save(_k):
        raise RuntimeError("push failed")
    ledger, p = {"2026-W51/slides": {"status": "approved", "due": "2026-12-28T06:00:00Z"}}, Page()
    line = fp.send("2026-W51/slides", ledger, p, p.go, no_save, NOW)
    assert line.startswith("❌") and p.stage == "" and ledger["2026-W51/slides"]["status"] == "approved"


def test_an_answer_without_an_id_after_publishing_is_doubtful():
    ledger, p = {}, Page("done", KeyError("id"))
    assert fp.send("x/slides", ledger, p, p.go, lambda k: None, NOW).startswith("⚠️")
    assert ledger["x/slides"]["status"] == "unconfirmed"


def test_facebook_saying_no_success_is_not_recorded_as_posted():
    class No(Http):
        def post(self, url, data=None, **kw):
            r = super().post(url, data, **kw)
            return R(data={"success": False}) if (data or {}).get("upload_phase") == "finish" else r
    fb = page(No())
    with pytest.raises(RuntimeError):
        fb.post_story("https://x/clip.mp4")
    assert fb.stage == "publish"


def test_overdue_posts_still_go_out_a_day_apart():
    ledger = {"a/slides": {"status": "posted", "due": "2026-12-25T06:00:00Z", "at": "2026-12-28T05:00:00Z"},
              "b/slides": {"status": "approved", "due": "2026-12-26T06:00:00Z"}}
    assert fp.due_posts(ledger, NOW) == []
    assert fp.due_posts(ledger, NOW + timedelta(hours=24)) == ["b/slides"]


def test_a_late_approval_never_replaces_a_post_that_went_out():
    import json_merge
    base, out, ours = {}, {"k": {"status": "posted"}}, {"k": {"status": "approved"}}
    assert json_merge.merge(base, out, ours) == out and json_merge.merge(base, ours, out) == out


@pytest.fixture
def script(tmp_path, monkeypatch):
    """scripts/facebook.py on a small folder of its own: one public week in both languages, no network."""
    import facebook as f
    monkeypatch.setattr(f, "ROOT", tmp_path)
    for name, file in (("LEDGER", "facebook"), ("QUEUE", "social_queue"), ("RELEASES", "releases")):
        monkeypatch.setattr(f, name, tmp_path / "data" / f"{file}.json")
    (tmp_path / "data").mkdir()
    f.RELEASES.write_text(json.dumps([{"week": w, "status": "public", "video_id": w} for w in ("2026-W51-en", "2026-W51")]))
    for w in ("2026-W51-en", "2026-W51"):
        d = tmp_path / "reviewed" / w
        d.mkdir(parents=True)
        (d / "script.md").write_text("It cost $49B. w1 w2", encoding="utf-8")
        (d / "carousel.json").write_text(json.dumps(DATA), encoding="utf-8")
    monkeypatch.setattr(f, "settings", lambda: {"social": {"facebook_stories": True, "facebook_posts": True}})
    monkeypatch.setattr(f, "claim", lambda key, r: fp.put(f.LEDGER, key, r))
    monkeypatch.setattr(f, "pictures", lambda ed, kind, data, dest: [Path("1.jpg"), Path("2.jpg")])
    monkeypatch.setattr(f, "upload", lambda files: [f"https://x/{x}" for x in files])
    monkeypatch.setattr(f, "seconds", lambda url: 40.0)
    monkeypatch.setenv("FACEBOOK_PAGE_ID", "77")
    monkeypatch.setenv("FACEBOOK_PAGE_TOKEN", "tok")
    f.sent = []
    monkeypatch.setattr(FacebookPage, "post_photos", lambda self, urls, text, alts: f.sent.append(text) or "77_1")
    monkeypatch.setattr(FacebookPage, "post_story", lambda self, url: f.sent.append(url) or "77_2")
    return f


def reply(f, monkeypatch, body="facebook slides en", title="Facebook posts: 2026-W51"):
    monkeypatch.setenv("TITLE", title)
    monkeypatch.setenv("REPLY", body)
    return f.approve()


def test_an_approved_post_goes_out_once(script, monkeypatch):
    reply(script, monkeypatch)
    assert script.run() == 0 and script.run() == 0
    assert len(script.sent) == 1 and fp.load(script.LEDGER)["2026-W51-en/slides"]["status"] == "posted"


def test_switching_posts_off_holds_what_was_approved(script, monkeypatch):
    reply(script, monkeypatch)
    monkeypatch.setattr(script, "settings", lambda: {"social": {"facebook_posts": False}})
    assert script.run() == 0 and script.sent == []


def test_words_changed_after_the_approval_need_a_new_one(script, monkeypatch):
    reply(script, monkeypatch)
    f = script.ROOT / "reviewed" / "2026-W51-en" / "carousel.json"
    f.write_text(json.dumps({**DATA, "post": "Other words."}), encoding="utf-8")
    assert script.run() == 1 and script.sent == []
    assert fp.load(script.LEDGER)["2026-W51-en/slides"]["status"] == "skipped"
    reply(script, monkeypatch)
    assert script.run() == 0 and script.sent[0].startswith("Other words.")


def test_missing_secrets_use_up_no_attempt(script, monkeypatch):
    reply(script, monkeypatch)
    monkeypatch.setenv("FACEBOOK_PAGE_TOKEN", "")
    assert script.run() == 1
    assert fp.load(script.LEDGER)["2026-W51-en/slides"]["status"] == "approved"


def test_a_broken_slides_file_stops_after_three_tries(script, monkeypatch):
    reply(script, monkeypatch)
    monkeypatch.setattr(script.fp, "text", lambda *a: {}["post"])
    for _ in range(4):
        script.run()
    assert fp.load(script.LEDGER)["2026-W51-en/slides"]["attempts"] == 3


def test_an_invented_figure_or_an_unreleased_episode_cannot_be_approved(script, monkeypatch, capsys):
    f = script.ROOT / "reviewed" / "2026-W51-en" / "carousel.json"
    f.write_text(json.dumps({**DATA, "post": "It cost $77B."}), encoding="utf-8")
    reply(script, monkeypatch)
    script.RELEASES.write_text(json.dumps([{"week": "2026-W51", "status": "waiting", "video_id": "v"}]))
    reply(script, monkeypatch, "facebook slides ar")
    assert not fp.load(script.LEDGER) and "77" in capsys.readouterr().out


def test_a_short_over_a_minute_is_skipped_as_a_story(script, monkeypatch):
    at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    script.QUEUE.write_text(json.dumps([{"id": "a#1", "url": "https://x/a.mp4", "posts": {"facebook": {"status": "posted", "at": at}}}]))
    monkeypatch.setattr(script, "seconds", lambda url: 75.0)
    assert script.run() == 0 and script.sent == []
    assert fp.load(script.LEDGER)["story:a#1"]["status"] == "skipped"


def test_sending_is_on_main_before_anything_is_published_and_a_failed_push_leaves_no_trace(tmp_path, monkeypatch):
    import shutil
    import subprocess

    import facebook as f
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "t")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "t@example.com")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("PUSH_RETRY_SLEEP", "0")
    origin, work = tmp_path / "o.git", tmp_path / "w"

    def git(*a, cwd=work):
        return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout
    git("init", "-q", "--bare", "-b", "main", str(origin), cwd=tmp_path)
    git("clone", "-q", str(origin), str(work), cwd=tmp_path)
    git("checkout", "-q", "-B", "main")
    (work / "scripts").mkdir()
    (work / "data").mkdir()
    for name in ("push_main.sh", "json_merge.py"):
        shutil.copy(ROOT / "scripts" / name, work / "scripts" / name)
    (work / ".gitattributes").write_text("data/facebook.json merge=jsonq\n")
    (work / "data" / "facebook.json").write_text("{}\n")
    git("add", "-A")
    git("commit", "-qm", "init")
    git("push", "-q", "origin", "main")
    monkeypatch.setattr(f, "ROOT", work)
    monkeypatch.setattr(f, "LEDGER", work / "data" / "facebook.json")
    # main moves on meanwhile, and the runner has no git name of its own: the first test Story (2026-12-25, run
    # 51801966792) stopped here, "Committer identity unknown", because only the commit was given one, not the rebase
    other = tmp_path / "other"
    git("clone", "-q", str(origin), str(other), cwd=tmp_path)
    (other / "news.txt").write_text("x")
    git("add", "-A", cwd=other)
    git("commit", "-qm", "news", cwd=other)
    git("push", "-q", "origin", "main", cwd=other)
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.delenv(f"GIT_{who}_NAME")
        monkeypatch.delenv(f"GIT_{who}_EMAIL")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", "/dev/null")
    git("config", "user.useConfigOnly", "true")
    f.claim("story:a", {"status": "sending"})
    assert json.loads(git("show", "main:data/facebook.json", cwd=origin)) == {"story:a": {"status": "sending"}}
    assert "news.txt" in git("ls-tree", "--name-only", "main", cwd=origin)
    git("remote", "set-url", "origin", str(tmp_path / "gone.git"))
    with pytest.raises(RuntimeError):
        f.claim("story:b", {"status": "sending"})
    assert set(fp.load(f.LEDGER)) == {"story:a"} and git("status", "--porcelain") == ""
