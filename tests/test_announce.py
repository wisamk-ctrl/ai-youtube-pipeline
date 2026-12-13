"""The episode's announcement (pipeline/publish/announce.py): never twice on one channel, never silently missing."""
import json

from pipeline.publish import announce as an


def boom():
    raise RuntimeError("HTTP 500")


def test_posts_each_channel_once_and_records_it():
    calls = []
    posters = {"linkedin": lambda: calls.append("li") or "urn:li:1", "facebook": lambda: calls.append("fb") or "99"}
    done, problems = an.announce("text", {}, posters)
    assert done == {"linkedin": "urn:li:1", "facebook": "99"} and problems == [] and calls == ["li", "fb"]


def test_a_channel_already_announced_is_never_posted_again():
    calls = []
    done, problems = an.announce("text", {"linkedin": "urn:li:1"},
                                 {"linkedin": lambda: calls.append("li"), "facebook": lambda: "99"})
    assert calls == [] and done == {"linkedin": "urn:li:1", "facebook": "99"} and problems == []


def test_one_failure_is_reported_and_does_not_stop_the_other_channel():
    done, problems = an.announce("text", {}, {"linkedin": boom, "facebook": lambda: "99"})
    assert done == {"facebook": "99"}
    assert len(problems) == 1 and "linkedin" in problems[0] and "HTTP 500" in problems[0]


def test_missing_text_is_a_problem_not_a_quiet_skip():
    calls = []
    done, problems = an.announce("  ", {}, {"linkedin": lambda: calls.append("li")})
    assert calls == [] and done == {} and "linkedin_post_ar" in problems[0] and "linkedin" in problems[0]
    assert an.announce("", {"linkedin": "x"}, {"linkedin": boom}) == ({"linkedin": "x"}, [])   # nothing left to post


def test_the_record_survives_on_disk_per_week(tmp_path):
    f = tmp_path / "announced.json"
    assert an.load(f, "2026-W47-en") == {}
    an.save(f, "2026-W47-en", {"linkedin": "urn:li:1"})
    an.save(f, "2026-W48-en", {"facebook": "99"})
    assert an.load(f, "2026-W47-en") == {"linkedin": "urn:li:1"}
    assert set(json.loads(f.read_text(encoding="utf-8"))) == {"2026-W47-en", "2026-W48-en"}


def test_channels_line_names_tiktok_as_drafts():
    from pipeline.publish.social import channels_line
    cfg = {"social": {"platforms": ["youtube", "instagram", "facebook", "tiktok", "linkedin"], "tiktok_mode": "inbox"}}
    on = lambda name: True
    assert channels_line(cfg, on) == "YouTube, Instagram, Facebook and LinkedIn, and to your TikTok drafts"
    cfg["social"]["tiktok_mode"] = "direct"
    assert channels_line(cfg, on) == "YouTube, Instagram, Facebook, TikTok and LinkedIn"
    assert channels_line({"social": {"platforms": ["youtube"]}}, on) == "YouTube"


def test_connection_report_does_not_call_a_relayed_platform_unconnected(monkeypatch):
    from pipeline.publish import social
    from scripts import connect
    for k in ("LINKEDIN_TOKEN", "INSTAGRAM_TOKEN", "FACEBOOK_PAGE_TOKEN", "FACEBOOK_PAGE_ID", "BUFFER_API_KEY",
              "YOUTUBE_REFRESH_TOKEN", "TIKTOK_REFRESH_TOKEN", "COMPOSIO_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    bare = connect.check()
    assert "- Instagram: not connected" in bare and "- Facebook: not connected" in bare

    class Fake:
        def __init__(self, *a): pass
        def pages(self): return [{"name": "AI This Week"}]
        def _run(self, *a, **k): return {"username": "aithisweek"}
    monkeypatch.setattr(social, "Composio", Fake)
    monkeypatch.setenv("COMPOSIO_API_KEY", "x")
    text = connect.check()
    assert "- Instagram: not connected" not in text and "- Facebook: not connected" not in text
    assert "- Composio, Instagram: connected as **@aithisweek**" in text and "Page **AI This Week**" in text


def test_a_publish_render_is_refused_without_announcement_text():
    """W48-en, 2026-11-30: the episode went public and only then did the announcement fail for want of text."""
    assert "linkedin_post_en" in an.text_fault({"episode_title_en": "x"})
    assert "linkedin_post_en" in an.text_fault({"linkedin_post_en": "  "})
    assert an.text_fault({"linkedin_post_en": "New episode: {url}"}) == ""
    assert an.text_fault({}, breaking=True) == ""          # a breaking Short is posted by its own flow


def test_the_arabic_edition_is_announced_in_arabic_only():
    """Founder 2026-12-07: the Arabic W49 post went out with the English text and English title."""
    plan = {"linkedin_post_en": "New episode: {url}", "linkedin_post_ar": "حلقة جديدة: {url}",
            "episode_title_en": "UAE trains 80,000", "episode_title_ar": "الإمارات تدرّب 80 ألف"}
    assert an.post_text(plan, "ar", "L") == "حلقة جديدة: L" and an.post_title(plan, "ar") == "الإمارات تدرّب 80 ألف"
    assert an.post_text(plan, "en", "L") == "New episode: L" and an.post_title(plan, "en") == "UAE trains 80,000"
    only_en = {"linkedin_post_en": "x {url}", "episode_title_en": "x"}
    assert an.post_text(only_en, "ar") == "" and an.post_title(only_en, "ar") == "أسبوع الذكاء الاصطناعي"
    assert "linkedin_post_ar" in an.text_fault(only_en, lang="ar")
    assert an.text_fault({"linkedin_post_ar": "حلقة: {url}"}, lang="ar") == ""


def test_a_live_post_is_rewritten_in_its_own_language(tmp_path):
    import json as _j
    from scripts.edit_announcement import plan_edit
    from pipeline.publish.social import LinkedIn
    (tmp_path / "reviewed" / "2026-W49").mkdir(parents=True)
    (tmp_path / "reviewed" / "2026-W49" / "meta.yaml").write_text(
        "linkedin_post_en: 'English {url}'\nlinkedin_post_ar: 'عربي {url}'\n", encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "releases.json").write_text(_j.dumps([{"week": "2026-W49", "video_id": "VID"}]))
    (tmp_path / "data" / "announced.json").write_text(_j.dumps(
        {"2026-W49": {"linkedin": "https://www.linkedin.com/feed/update/urn:li:ugcPost:1"}}))
    post, text = plan_edit("2026-W49", tmp_path)
    assert text == "عربي https://youtu.be/VID" and post.endswith("urn:li:ugcPost:1")

    sent = {}

    class R:
        status_code, text = 204, ""

    class H:
        def post(self, url, **kw):
            sent.update(url=url, **kw)
            return R()
    LinkedIn("t", http=H()).edit_text(post, text)
    assert sent["url"].endswith("/rest/posts/urn%3Ali%3AugcPost%3A1")
    assert sent["headers"]["X-RestLi-Method"] == "PARTIAL_UPDATE"
    assert sent["json"] == {"patch": {"$set": {"commentary": text}}}


def test_a_facebook_post_is_edited_through_composio():
    from pipeline.publish.social import Composio
    sent = {}

    class R:
        status_code = 200

        def json(self):
            return {"successful": True, "data": {"success": True}}

    class H:
        def post(self, url, **kw):
            sent.update(url=url, **kw)
            return R()
    Composio("k", http=H()).edit_post("https://www.facebook.com/1_2", "نص")
    assert sent["url"].endswith("/FACEBOOK_UPDATE_POST")
    assert sent["json"]["arguments"] == {"post_id": "1_2", "message": "نص"}


def test_text_notes_flag_an_announcing_opening_and_too_many_hashtags_and_pass_a_claim():
    """Channel strategy 2026-12-06 (LinkedIn): the first 140 characters are a claim, three hashtags at most."""
    from pipeline.publish.announce import text_notes
    assert text_notes("The UAE will train 80,000 staff to work with AI agents.\n\n{url}\n\n#AI #UAE #GCC") == []
    notes = text_notes("New episode of AI This Week is out now.\n#AI #UAE #GCC #Tech")
    assert len(notes) == 2 and "announce an episode" in notes[0] and "4 hashtags" in notes[1]


def test_text_notes_check_the_right_to_left_layout_of_an_arabic_post_only():
    from pipeline.publish.announce import text_notes
    good = "أعلنت الإمارات عن خطة لتدريب 80,000 موظف.\n\nشركة OpenAI ضمن الشركاء.\n\n{url}\n\n#الذكاء_الاصطناعي"
    assert text_notes(good, "ar") == []
    bad = "OpenAI أعلنت عن نموذج جديد.\nشاهد الحلقة: https://youtu.be/x\n#AI #الخليج"
    notes = text_notes(bad, "ar")
    assert any(n.startswith("line 1: opens in Latin letters") for n in notes)
    assert any(n.startswith("line 2: a link beside Arabic words") for n in notes)
    assert any("Latin hashtags in an Arabic post: #AI" in n for n in notes)
    assert text_notes("OpenAI said so. https://youtu.be/x", "en") == []      # an English post has no such rule
    assert "announce an episode" in text_notes("حلقة جديدة من البرنامج", "ar")[0]


def test_connection_report_says_which_account_the_own_app_token_reaches(monkeypatch):
    from pipeline.publish import social
    from scripts import connect
    for k in ("LINKEDIN_TOKEN", "INSTAGRAM_TOKEN", "FACEBOOK_PAGE_TOKEN", "FACEBOOK_PAGE_ID", "BUFFER_API_KEY",
              "YOUTUBE_REFRESH_TOKEN", "TIKTOK_REFRESH_TOKEN", "COMPOSIO_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("INSTAGRAM_GRAPH_TOKEN", "EAAtoken")
    monkeypatch.setenv("INSTAGRAM_USER_ID", "1784")
    monkeypatch.setattr(social.Instagram, "whoami", lambda self: "aithisweekme")
    text = connect.check()
    assert "- Instagram (own app): connected as **@aithisweekme**" in text and "- Instagram: not connected" not in text

    def refused(self):
        raise RuntimeError("Instagram: HTTP 400 [190]: Invalid OAuth access token")
    monkeypatch.setattr(social.Instagram, "whoami", refused)
    assert "- Instagram (own app): the saved token was refused" in connect.check()


def test_connection_report_reads_the_account_id_without_the_yaml_library(monkeypatch):
    """2026-12-12: the connect workflow installs only `requests`; importing the settings loader crashed the check."""
    import builtins
    from pipeline.publish import social
    from scripts import connect
    for k in ("LINKEDIN_TOKEN", "INSTAGRAM_TOKEN", "FACEBOOK_PAGE_TOKEN", "FACEBOOK_PAGE_ID", "BUFFER_API_KEY",
              "YOUTUBE_REFRESH_TOKEN", "TIKTOK_REFRESH_TOKEN", "COMPOSIO_API_KEY", "INSTAGRAM_USER_ID"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("INSTAGRAM_GRAPH_TOKEN", "EAAtoken")
    real = builtins.__import__

    def no_yaml(name, *a, **kw):
        if name == "yaml" or name == "pipeline.config":
            raise ModuleNotFoundError(name)
        return real(name, *a, **kw)
    monkeypatch.setattr(builtins, "__import__", no_yaml)
    seen = {}
    monkeypatch.setattr(social.Instagram, "whoami", lambda self: seen.update(uid=self.uid) or "aithisweekme")
    assert "- Instagram (own app): connected as **@aithisweekme**" in connect.check()
    assert seen["uid"] == "17841465579773696"
