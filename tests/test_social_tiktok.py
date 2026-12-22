"""TikTok review 2026-12-14 (founder 2026-12-15): TikTok gets its own caption line, tags, 17:00 Dubai slot, gap and,
while the tests run, only security and money stories. The other platforms keep their rules."""
from datetime import datetime, timezone

from pipeline.publish import social

TT = {"more": {"en": "", "ar": ""}, "hashtags_en": ["#AI", "#CyberSecurity", "#UAE", "#Dubai"],
      "hour_utc": 13, "min_gap_hours": 20, "topics": ["security", "money"], "topics_until": "2026-12-28"}
CFG = {"publish": {}, "social": {"hashtags_en": ["#UAE", "#GCC", "#AI"], "per_platform": {"tiktok": TT},
                                 "topic_words": {"security": ["breach", "hack"], "money": ["ipo", "billion"]}}}


def test_tiktok_caption_drops_the_youtube_line_and_uses_its_own_tags():
    short = {"title": "DoorDash data hit in AI breach", "hashtags": ["#DoorDash"]}
    tt = social.caption(short, CFG, "en", "tiktok")
    assert "YouTube" not in tt and "link in bio" not in tt
    assert tt.splitlines()[-1] == "#DoorDash #AI #CyberSecurity #UAE #Dubai"
    ig = social.caption(short, CFG, "en", "instagram")   # unchanged elsewhere
    assert "Full episode on YouTube" in ig and "#GCC" in ig


def _e(id_, due, title="Hackers hit DoorDash in AI breach", posts=None, **kw):
    return {"id": id_, "week": id_.split("#")[0], "lang": "en", "due": due, "approved": True, "title": title,
            "posts": posts or {"instagram": {"status": "queued"}, "tiktok": {"status": "queued"}},
            "captions": {"instagram": "x", "tiktok": "x"}, **kw}


def _run(queue, now):
    sent = []
    posters = {p: (lambda p: lambda e, local: sent.append((e["id"], p)) or {})(p) for p in ("instagram", "tiktok")}
    lines = social.post_due(queue, CFG, lambda e: None, posters, now=now)
    return sent, lines


def test_tiktok_waits_for_its_own_17h_dubai_slot():
    queue = [_e("2026-W51#1", "2026-12-21T15:00:00Z")]
    sent, _ = _run(queue, datetime(2026, 12, 21, 15, 23, tzinfo=timezone.utc))
    assert sent == [("2026-W51#1", "instagram")]
    assert queue[0]["posts"]["tiktok"]["status"] == "queued"
    sent, _ = _run(queue, datetime(2026, 12, 22, 13, 23, tzinfo=timezone.utc))
    assert sent == [("2026-W51#1", "tiktok")]


def test_tiktok_posts_at_least_its_gap_apart():
    done = _e("2026-12-21-brk-a-en#1", "2026-12-21T09:00:00Z",
              posts={"instagram": {"status": "posted", "at": "2026-12-21T09:23:00Z"},
                     "tiktok": {"status": "posted", "at": "2026-12-21T19:00:00Z"}})
    nxt = _e("2026-W51#1", "2026-12-21T15:00:00Z",
             posts={"instagram": {"status": "posted", "at": "2026-12-22T09:30:00Z"}, "tiktok": {"status": "queued"}})
    sent, _ = _run([done, nxt], datetime(2026, 12, 22, 13, 10, tzinfo=timezone.utc))
    assert sent == []                       # 13:10 is 18 h after 19:00 the day before
    sent, _ = _run([done, nxt], datetime(2026, 12, 22, 15, 10, tzinfo=timezone.utc))
    assert sent == [("2026-W51#1", "tiktok")]


def test_during_the_tests_tiktok_skips_stories_off_topic():
    queue = [_e("2026-12-17-brk-x-en#1", "2026-12-17T09:00:00Z", title="EU leader urges AI limits")]
    sent, lines = _run(queue, datetime(2026, 12, 17, 13, 23, tzinfo=timezone.utc))
    assert sent == [("2026-12-17-brk-x-en#1", "instagram")]
    assert queue[0]["posts"]["tiktok"]["status"] == "skipped"
    assert "TikTok test" in queue[0]["posts"]["tiktok"]["note"]
    on = _e("2026-12-18-brk-y-en#1", "2026-12-18T09:00:00Z", title="Anthropic IPO prices at $90 billion")
    sent, _ = _run([on], datetime(2026, 12, 18, 13, 23, tzinfo=timezone.utc))
    assert ("2026-12-18-brk-y-en#1", "tiktok") in sent


def test_after_the_test_window_every_topic_goes_to_tiktok_and_a_set_topic_wins():
    late = _e("2026-12-30-brk-x-en#1", "2026-12-30T09:00:00Z", title="EU leader urges AI limits")
    sent, _ = _run([late], datetime(2026, 12, 30, 13, 23, tzinfo=timezone.utc))
    assert ("2026-12-30-brk-x-en#1", "tiktok") in sent
    assert social.topic_of({"title": "EU leader urges limits", "topic": "money"}, CFG["social"]) == "money"
    assert social.topic_of({"title": "Hackers breach a lab"}, CFG["social"]) == "security"


def test_the_queue_keeps_each_clips_opening_variant_and_topic(tmp_path):
    import json
    out = tmp_path / "2026-12-16-brk-x-en"
    (out / "shorts").mkdir(parents=True)
    (out / "shorts" / "shorts.json").write_text(json.dumps([{"title": "Hackers hit X", "file": "short_01.mp4",
                                                             "hook_variant": "B", "topic": "security"}]))
    cfg = {"publish": {}, "social": {"platforms": ["tiktok"], "require_approval": False}}
    new = social.plan_week(out, cfg, [], lambda n: f"https://x/{n}", datetime(2026, 12, 16, 9, tzinfo=timezone.utc))
    assert new[0]["variant"] == "B" and new[0]["topic"] == "security"


def test_breaking_shorts_keep_to_one_story():
    """The DoorDash Short's line on US encryption guidance came from the same article but read as another story."""
    from pipeline import breaking
    assert "side-story" in breaking.SHAPE and breaking.SHAPE in breaking.SYSTEM


def test_the_tracker_adds_each_tiktok_post_and_lists_those_due_a_72h_read():
    import importlib.util
    spec = importlib.util.spec_from_file_location("tt", "scripts/tiktok_tracker.py")
    tt = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tt)
    queue = [{"id": "2026-12-16-brk-a-en#1", "lang": "en", "variant": "B", "title": "Hackers hit A",
              "posts": {"tiktok": {"status": "posted", "at": "2026-12-16T13:23:00Z"}}},
             {"id": "2026-12-17-brk-b-en#1", "lang": "en", "variant": "C", "title": "B raises $1 billion",
              "posts": {"tiktok": {"status": "posted", "at": "2026-12-17T13:23:00Z"}}},
             {"id": "2026-12-10-brk-old-en#1", "lang": "en", "title": "Old",
              "posts": {"tiktok": {"status": "posted", "at": "2026-12-10T13:23:00Z"}}},
             {"id": "2026-12-17-brk-c-en#1", "lang": "en", "posts": {"tiktok": {"status": "skipped"}}}]
    rows = tt.sync(queue, [], "2026-12-16", {"topic_words": {"money": ["billion"], "security": ["hack"]}})
    assert [r["id"] for r in rows] == ["2026-12-16-brk-a-en#1", "2026-12-17-brk-b-en#1"]
    assert rows[1]["topic"] == "money" and rows[0]["variant"] == "B"
    rows = tt.sync(queue, rows, "2026-12-16", {})          # no duplicates on a second run
    assert len(rows) == 2
    due = tt.due_for_read(rows, datetime(2026, 12, 19, 14, tzinfo=timezone.utc))
    assert [r["id"] for r in due] == ["2026-12-16-brk-a-en#1"]


def test_the_topic_filter_spares_clips_due_before_the_tests_start():
    """The TAMM Short (due 11 Dec, held by the gap) was approved for every platform on 14 Dec."""
    s = {**CFG["social"], "per_platform": {"tiktok": {**TT, "topics_from": "2026-12-16"}}}
    tamm = _e("2026-12-11-gitex-wrap-en#3", "2026-12-11T15:00:00Z", title="Abu Dhabi's TAMM Gets GovIQ")
    assert social.platform_rule(tamm, "tiktok", [tamm], datetime(2026, 12, 16, 13, 23, tzinfo=timezone.utc), s) == ("", "")
    new = _e("2026-12-16-brk-x-en#1", "2026-12-16T09:00:00Z", title="EU leader urges AI limits")
    assert social.platform_rule(new, "tiktok", [new], datetime(2026, 12, 16, 13, 23, tzinfo=timezone.utc), s)[0] == "skip"


PAGE = ("Updated in real time. Overview Viewers Engagement One cloud or two? Microsoft Outage Grounds IndiGo #UAE "
        "Posted on 14/12/2026 1,085 29 2 3 4 Video views 1,085 Total play time 0h:05m:40s Average watch time 5.6s "
        "Watched full video 2.4% New followers 9 Retention rate Most viewers stopped watching at 0:01.")


def _tt():
    import importlib.util
    spec = importlib.util.spec_from_file_location("tt", "scripts/tiktok_tracker.py")
    tt = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tt)
    return tt


def test_the_studio_page_text_is_parsed_in_code():
    got = _tt().parse_studio(PAGE)
    assert got == {"views": "1085", "avg_watch_s": "5.6", "watched_to_end_pct": "2.4", "follows": "9",
                   "likes": "29", "comments": "2", "shares": "3"}
    assert _tt().parse_studio("Log in to TikTok") == {}


def test_a_reading_fills_its_row_once():
    tt = _tt()
    rows = [{**{c: "" for c in tt.COLUMNS}, "id": "a#1", "video_id": "77", "posted_at": "2026-12-16T13:23:00Z"}]
    rows = tt.record(rows, {"77": PAGE}, datetime(2026, 12, 19, 14, tzinfo=timezone.utc))
    assert rows[0]["views"] == "1085" and rows[0]["read_at"] == "2026-12-19T14:00:00Z"
    assert tt.record(rows, {"77": "Log in"}, datetime(2026, 12, 20, tzinfo=timezone.utc))[0]["views"] == "1085"


def test_the_overview_with_labelled_figures_is_parsed_too():
    """A TinyFish read returns the overview as label-and-value lines, with no icon row (2026-12-22)."""
    page = ("Video views\n432\nTotal play time\n0h:47m:53s\nAverage watch time\n5.84s\nWatched full video\n3.1%\n"
            "New followers\n2\nLikes\n8\nComments\n0\nShares\n1")
    assert _tt().parse_studio(page) == {"views": "432", "avg_watch_s": "5.84", "watched_to_end_pct": "3.1",
                                        "follows": "2", "likes": "8", "comments": "0", "shares": "1"}
