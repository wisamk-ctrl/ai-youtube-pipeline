"""Instagram review 2026-12-13: one clip a day, the two languages of a story a day apart, place tags over generic
ones, and the channel's own answer under its question."""
from datetime import datetime, timezone, timedelta

from pipeline.publish import social

NOW = datetime(2026, 12, 15, 15, 30, tzinfo=timezone.utc)


def _e(id_, at=None, due="2026-12-15T15:00:00Z"):
    posts = {"instagram": {"status": "posted", "at": at}} if at else {"instagram": {"status": "queued"}}
    return {"id": id_, "week": id_.split("#")[0], "lang": "en", "due": due, "approved": True, "posts": posts,
            "captions": {"instagram": "x"}}


def test_a_second_clip_waits_a_day():
    queue = [_e("2026-W51#1", at="2026-12-15T09:00:00Z"), _e("2026-W51#2")]
    assert "one clip per 20 h" in social.spacing_ok(queue[1], queue, NOW, {})
    assert social.spacing_ok(queue[1], queue, datetime(2026, 12, 16, 5, 1, tzinfo=timezone.utc), {}) == ""


def test_the_other_language_of_a_story_waits_24_hours():
    queue = [_e("2026-W51#1", at="2026-12-14T09:00:00Z"), _e("2026-W51-en#1")]
    later = datetime(2026, 12, 15, 6, 0, tzinfo=timezone.utc)          # 21 h: past the daily gap, not the twin one
    assert "24 h apart" in social.spacing_ok(queue[1], queue, later, {})
    assert social.story_key("2026-12-13-brk-x-en#1") == social.story_key("2026-12-13-brk-x-ar#1")


def test_post_due_holds_a_clip_and_posts_breaking_news_first():
    queue = [_e("2026-W51#2", due="2026-12-15T10:00:00Z"), _e("2026-12-15-brk-chips-en#1", due="2026-12-15T14:00:00Z")]
    sent = []
    lines = social.post_due(queue, {"social": {}}, lambda e: None,
                            {"instagram": lambda e, local: sent.append(e["id"]) or {}}, now=NOW)
    assert sent == ["2026-12-15-brk-chips-en#1"]
    assert queue[0]["posts"]["instagram"]["status"] == "queued" and "waits" in "\n".join(lines)


def test_the_newest_breaking_news_goes_first():
    # founder 2026-12-22: a backlog sent 12 Dec stories ahead of 22 Dec news; now the newest breaking Short leads,
    # and weekly clips still go oldest first after every breaking one
    queue = [_e("2026-12-12-brk-old-en#1", due="2026-12-12T15:00:00Z"), _e("2026-W51#1", due="2026-12-14T10:00:00Z"),
             _e("2026-12-15-brk-new-en#1", due="2026-12-15T07:00:00Z"), _e("2026-12-13-brk-mid-en#1", due="2026-12-13T15:00:00Z")]
    sent = []
    social.post_due(queue, {"social": {"min_gap_hours": 0, "twin_gap_hours": 0}}, lambda e: None,
                    {"instagram": lambda e, local: sent.append(e["id"]) or {}}, now=NOW)
    assert sent == ["2026-12-15-brk-new-en#1", "2026-12-13-brk-mid-en#1", "2026-12-12-brk-old-en#1", "2026-W51#1"]


def test_the_plan_gives_each_clip_its_own_day():
    taken = {"2026-12-15", "2026-12-16"}
    got = social.due_times(datetime(2026, 12, 14, 16, tzinfo=timezone.utc), 3, [0, 1, 2, 3, 4, 5], 15, taken)
    assert [f"{d:%Y-%m-%d}" for d in got] == ["2026-12-17", "2026-12-18", "2026-12-19"]


def test_topic_tags_only_when_the_short_names_them_and_its_own_tags_lead():
    cfg = {"publish": {}, "social": {"hashtags_en": ["#ChatGPT", "#UAE", "#AI"], "topic_only": ["#ChatGPT"]}}
    cap = social.caption({"title": "G42 opens a 200MW phase", "hashtags": ["#G42", "#DataSovereignty"]},
                         cfg, "en", "instagram")
    assert cap.splitlines()[-1] == "#G42 #DataSovereignty #UAE #AI"
    cap = social.caption({"title": "ChatGPT adds agents"}, cfg, "en", "instagram")
    assert "#ChatGPT" in cap


def test_the_first_comment_carries_the_channels_answer():
    e = {"lang": "en", "question": "Block, restrict or monitor: which would your portal pick?",
         "answer": "Our pick: monitor, because 17 states saw agents file claims."}
    assert social.first_comment_line(e).endswith("\n\nOur pick: monitor, because 17 states saw agents file claims.")
    assert social.first_comment_line({"lang": "en"}) == ""


def test_a_late_platform_catch_up_does_not_restart_the_gap():
    """Founder 2026-12-14: Short 2 went out Sun 15:29; its TikTok and LinkedIn followed Mon 05:34 once approved.
    The gap counts from the clip's first post, so the next clip may go Mon 11:29, not Tue 01:34."""
    first = _e("2026-W51#1", at="2026-12-13T15:29:00Z")
    first["posts"]["tiktok"] = {"status": "posted", "at": "2026-12-14T05:34:00Z"}
    queue = [first, _e("2026-W51#2", due="2026-12-14T05:00:00Z")]
    assert social.spacing_ok(queue[1], queue, datetime(2026, 12, 14, 12, 23, tzinfo=timezone.utc), {}) == ""
    assert "one clip per 20 h" in social.spacing_ok(queue[1], queue, datetime(2026, 12, 14, 10, 23, tzinfo=timezone.utc), {})


def test_a_clip_sent_out_again_does_not_restart_the_gap():
    """Founder 2026-12-28: the TAMM Short went out again in a calmer voice; the breaking Shorts waiting behind it kept
    their evening slot, because the gap counts from its first post."""
    again = _e("2026-W51#1", at="2026-12-28T13:10:00Z")
    p = next(iter(again["posts"]))
    again["posts"][p]["first_post"] = {"at": "2026-12-27T00:43:00Z"}
    queue = [again, _e("2026-W51#2", due="2026-12-28T05:00:00Z")]
    now = datetime(2026, 12, 28, 20, 50, tzinfo=timezone.utc)
    assert social.spacing_ok(queue[1], queue, now, {}) == ""
    del again["posts"][p]["first_post"]
    assert "one clip per 20 h" in social.spacing_ok(queue[1], queue, now, {})


def test_a_repost_is_not_taken_for_the_post_it_replaces():
    e = {"posts": {"tiktok": {"status": "queued", "first_post": {"at": "2026-12-25T16:27:23Z"}}}}
    assert social.repost_after(e, "tiktok") == datetime(2026, 12, 25, 17, 27, 23, tzinfo=timezone.utc)
    assert social.repost_after({"posts": {"tiktok": {"status": "queued"}}}, "tiktok") is None

    seen = []
    buf = social.Buffer.__new__(social.Buffer)

    def find(service, text, since=None):
        seen.append(since)
        return {"id": "old", "status": "sent", "url": "https://tiktok.com/x"}
    buf.find = find
    after = datetime.now(timezone.utc) - timedelta(days=2)
    buf.post("tiktok", "t", video_url="u", dedupe_days=7, made_after=after)
    buf.post("tiktok", "t", video_url="u", dedupe_days=7)
    assert seen[0] == after and seen[1] < after
