"""The channel dashboard's data files (pipeline/publish/dashboard.py), written by the Monday report."""
import csv

from pipeline.publish import dashboard as db


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_retention_numbers_from_the_curve():
    curve = [(0.0, 1.0), (0.05, 0.62), (0.1, 0.45), (0.3, 0.3), (0.5, 0.2), (1.0, 0.05)]
    got = db.retention_numbers(curve, 600)
    assert got == {"half_gone_seconds": 60, "three_quarters_gone_seconds": 300,
                   "steepest_drop_seconds": 30, "steepest_drop_points": 38}
    assert db.retention_numbers([], 600) is None


def test_writes_every_file_with_the_dashboard_columns(tmp_path):
    db.write_files(tmp_path, as_of="2026-11-23",
                   channel={"subscriberCount": "20", "viewCount": "300"},
                   analytics=(180, 210.0, 100, 4),
                   videos=[("Episode", "Ep one", 50, 10, 4, 0, "abc"), ("Short", "Short one", 7, 7, 0, 1, "def")],
                   retention=[("Ep one", {"half_gone_seconds": 45, "three_quarters_gone_seconds": 102,
                                          "steepest_drop_seconds": 45, "steepest_drop_points": 27})],
                   queue=[{"posts": {"youtube": {"status": "posted"}, "tiktok": {"status": "queued"},
                                     "instagram": {"status": "queued"}}}],
                   runs=[{"job": "social", "last_run_utc": "2026-11-23 05:23", "result": "success"}])
    ch = read(tmp_path / "youtube_channel.csv")
    assert ch == [{"as_of": "2026-11-23", "subscribers": "20", "subscribers_gained_7d": "4", "total_views": "300",
                   "views_7d": "180", "watch_hours_7d": "3.5", "watch_hours_365d": "",
                   "avg_view_seconds": "100"}]
    v = read(tmp_path / "youtube_videos.csv")
    assert v[0] == {"type": "Episode", "origin": "", "title": "Ep one", "url": "https://youtu.be/abc", "views": "50",
                    "views_7d": "10", "likes": "4", "comments": "0", "subscribers_gained": "",
                    "avg_viewed_pct": "", "views_first_2_days": "", "impressions": "", "ctr_pct": ""}
    assert read(tmp_path / "retention.csv")[0]["episode"] == "Ep one"
    p = {r["platform"]: r for r in read(tmp_path / "platforms.csv")}
    assert p["YouTube"]["posted"] == "1" and p["YouTube"]["followers"] == "20" and p["TikTok"]["waiting"] == "1"
    assert p["Instagram"]["state"] == "working" and p["WhatsApp"]["posted"] == ""
    job = read(tmp_path / "pipeline.csv")[0]
    assert job["job"] == "social" and job["result"] == "success" and job["schedule"] == "hourly"


def test_missing_analytics_leaves_the_week_blank_not_zero(tmp_path):
    db.write_files(tmp_path, as_of="2026-11-23", channel={"subscriberCount": "20", "viewCount": "300"},
                   analytics=None, videos=[], retention=[], queue=[], runs=[])
    ch = read(tmp_path / "youtube_channel.csv")[0]
    assert ch["views_7d"] == "" and ch["watch_hours_7d"] == "" and ch["subscribers"] == "20"


# ── Enhancements (founder 2026-11-20: "all of them") ─────────────────────────
def test_history_keeps_one_row_per_week(tmp_path):
    f = tmp_path / "history.csv"
    db.append_history(f, {"as_of": "2026-11-23", "subscribers": 20, "watch_hours_7d": "3.5"})
    db.append_history(f, {"as_of": "2026-11-24", "subscribers": 21, "watch_hours_7d": "3.6"})   # same ISO week
    db.append_history(f, {"as_of": "2026-11-30", "subscribers": 25, "watch_hours_7d": "4.0"})
    rows = read(f)
    assert [(r["week"], r["subscribers"]) for r in rows] == [("2026-W48", "21"), ("2026-W49", "25")]


def test_views_over_the_last_7_days_do_not_reset_on_monday(tmp_path):
    """2026-12-28: the per-video total fell from 1,078 to 6 between two Monday runs."""
    f = tmp_path / "v.csv"
    assert db.views_7_days_ago(f, "2026-12-20", {"a": 10}) == {}
    for n, day in enumerate(("2026-12-21", "2026-12-22", "2026-12-23"), 1):
        db.views_7_days_ago(f, day, {"a": 10 + n, "b": n})
    assert db.views_7_days_ago(f, "2026-12-28", {"a": 90, "b": 50}) == {"a": 11, "b": 1}   # Monday's first run
    assert db.views_7_days_ago(f, "2026-12-28", {"a": 95, "b": 51}) == {"a": 11, "b": 1}   # a later run, the same base
    assert [r["views"] for r in read(f) if r["date"] == "2026-12-28"] == ["90", "50"]      # the day's first is kept
    assert db.views_7_days_ago(f, "2026-12-31", {"a": 99}) == {"a": 13, "b": 3}            # a missed day: the last before


def test_views_history_keeps_two_weeks_and_starts_from_the_oldest(tmp_path):
    f = tmp_path / "v.csv"
    db.views_7_days_ago(f, "2026-12-01", {"a": 1})
    assert db.views_7_days_ago(f, "2026-12-03", {"a": 5}) == {"a": 1}                      # under a week of readings
    db.views_7_days_ago(f, "2026-12-16", {"a": 9})
    assert {r["date"] for r in read(f)} == {"2026-12-03", "2026-12-16"}
    db.views_7_days_ago(f, "2026-12-17", {})                                               # nothing read: no empty day
    assert "2026-12-17" not in {r["date"] for r in read(f)}


def test_short_origin_from_the_posting_record():
    queue = [{"week": "2026-11-18-brk-outages-en", "posts": {"youtube": {"url": "https://youtube.com/shorts/qTj"}}},
             {"week": "2026-W46-en", "posts": {"youtube": {"url": "https://youtube.com/shorts/ObU"}}}]
    assert db.short_origin("qTj", queue) == "Breaking"
    assert db.short_origin("ObU", queue) == "Episode clip"
    assert db.short_origin("zzz", queue) == ""


def test_chapters_from_a_description():
    d = "Intro text\n\nIn this episode:\n00:00 Opening\n0:20 Welcome\n01:50 Anthropic's IPO\n1:02:03 Long\nnot a chapter"
    assert db.chapters(d) == [(0, "Opening"), (20, "Welcome"), (110, "Anthropic's IPO"), (3723, "Long")]


def test_curve_rows_in_seconds_and_percent():
    assert db.curve_rows("Ep", [(0.0, 1.0), (0.5, 0.42)], 600) == [
        {"episode": "Ep", "second": 0, "watching_pct": 100.0}, {"episode": "Ep", "second": 300, "watching_pct": 42.0}]


def test_needs_you_lists_what_waits_on_the_founder():
    issues = [{"number": 46, "title": "Review: episode (2026-W47)", "url": "u46", "createdAt": "2026-11-20T06:30:00Z"},
              {"number": 47, "title": "Run failed: render job (x)", "url": "u47", "createdAt": "2026-11-20T03:04:00Z"},
              {"number": 45, "title": "Weekly numbers 2026-11-19", "url": "u45", "createdAt": "2026-11-19T13:00:00Z"}]
    breaking = [{"body": "**Ready to check: `2026-11-20-brk-a-en`**", "createdAt": "2026-11-20T01:00:00Z"},
                {"body": "**Ready to check: `2026-11-19-brk-b-en`**", "createdAt": "2026-11-19T01:00:00Z"},
                {"body": "**Posted: `2026-11-19-brk-b-en`**\n\n- youtube: posted", "createdAt": "2026-11-19T02:00:00Z"}]
    rows = db.needs_you(issues, breaking, linkedin_until="2026-12-01", today="2026-11-20", breaking_url="ub")
    kinds = [(r["kind"], r["item"]) for r in rows]
    assert ("Approve", "Review: episode (2026-W47)") in kinds
    assert ("Fix", "Run failed: render job (x)") in kinds
    assert ("Your call", "Breaking Short 2026-11-20-brk-a-en: post it or let it expire") in kinds
    assert not any("brk-b" in i for _, i in kinds) and not any("Weekly numbers" in i for _, i in kinds)
    assert ("Renew", "LinkedIn token expires in 11 days") in kinds
    assert not any(k == "Unblock" for k, i in kinds)   # Instagram and Facebook post automatically now


def test_linkedin_token_far_off_is_not_listed():
    rows = db.needs_you([], [], linkedin_until="2027-03-01", today="2026-11-20", breaking_url="ub")
    assert not any(r["kind"] == "Renew" for r in rows)


def test_write_files_adds_the_new_files(tmp_path):
    db.write_files(tmp_path, as_of="2026-11-23", channel={"subscriberCount": "20", "viewCount": "300"},
                   analytics=(180, 210.0, 100, 4), videos=[("Short", "S", 7, 7, 0, 1, "qTj")], retention=[],
                   queue=[{"week": "2026-11-18-brk-outages-en", "posts": {"youtube": {"url": "https://youtube.com/shorts/qTj"}}}],
                   runs=[], titles={"qTj": "Six US Outages in Six Days #Shorts"}, hours_365=12.5,
                   curves=[("Ep", [(0.0, 1.0)], 600)], chapter_rows=[("Ep", 0, "Opening")],
                   countries=[("AE", 40, 90.0)], traffic=[("YT_SEARCH", 10, 20.0)],
                   needs=[{"kind": "Fix", "item": "x", "since": "2026-11-20", "link": "u"}])
    v = read(tmp_path / "youtube_videos.csv")[0]
    assert v["title"] == "Six US Outages in Six Days" and v["origin"] == "Breaking"
    assert read(tmp_path / "youtube_channel.csv")[0]["watch_hours_365d"] == "12.5"
    assert read(tmp_path / "retention_curve.csv")[0] == {"episode": "Ep", "second": "0", "watching_pct": "100.0"}
    assert read(tmp_path / "chapters.csv")[0] == {"episode": "Ep", "second": "0", "chapter": "Opening"}
    assert read(tmp_path / "countries.csv")[0] == {"country": "AE", "views": "40", "watch_hours": "1.5"}
    assert read(tmp_path / "traffic.csv")[0] == {"source": "YouTube search", "views": "10", "watch_hours": "0.3"}
    assert read(tmp_path / "needs_you.csv")[0]["kind"] == "Fix"
    assert read(tmp_path / "history.csv")[0]["week"] == "2026-W48"


def test_needs_you_skips_old_reviews_and_stale_breaking_drafts():
    """2026-11-20 first real run: 8 finished Review issues (W41–W46) and 8 superseded breaking drafts were listed."""
    issues = [{"title": "Review: old (2026-W45)", "url": "u", "createdAt": "2026-11-07T06:00:00Z"},
              {"title": "Review: this week (2026-W47)", "url": "u", "createdAt": "2026-11-20T06:30:00Z"}]
    comments = [{"body": "**Ready to check: `2026-11-18-brk-old-en`**", "createdAt": "2026-11-18T09:00:00Z"},
                {"body": "**Ready to check: `2026-11-20-brk-new-en`**", "createdAt": "2026-11-20T01:00:00Z"}]
    rows = db.needs_you(issues, comments, linkedin_until="", today="2026-11-20", breaking_url="b",
                        now="2026-11-20T08:00:00Z")
    items = [r["item"] for r in rows]
    assert "Review: this week (2026-W47)" in items and "Review: old (2026-W45)" not in items
    assert any("brk-new" in i for i in items) and not any("brk-old" in i for i in items)
    assert db.TRAFFIC["YT_CHANNEL"] == "Channel pages"


def test_a_review_of_an_episode_already_public_or_scheduled_is_not_waiting():
    """2026-12-17: five approvals were listed; three were already public or scheduled (#280, #355, #361)."""
    issues = [{"title": "Review: episode (2026-s2e04-sovereign-ai)", "url": "u", "createdAt": "2026-12-14T06:00:00Z"},
              {"title": "Review: episode (2026-s2e05-gulf-data-centres)", "url": "u", "createdAt": "2026-12-15T06:00:00Z"},
              {"title": "Review: this week (2026-W51)", "url": "u", "createdAt": "2026-12-13T06:00:00Z"},
              {"title": "Review: episode (2026-s9e01-replaced-only)", "url": "u", "createdAt": "2026-12-15T06:00:00Z"}]
    releases = [{"week": "2026-s2e04-sovereign-ai-en", "status": "public"},
                {"week": "2026-s2e05-gulf-data-centres", "status": "waiting"},
                {"week": "2026-s9e01-replaced-only", "status": "replaced"}]
    rows = db.needs_you(issues, [], linkedin_until="", today="2026-12-17", breaking_url="b",
                        now="2026-12-17T18:00:00Z", releases=releases)
    assert [r["item"] for r in rows] == ["Review: this week (2026-W51)", "Review: episode (2026-s9e01-replaced-only)"]


def test_a_review_whose_week_already_went_out_is_not_waiting():
    """2026-11-20: the W46 Review issue was still open although W46-en had been published."""
    issues = [{"title": "Review: done (2026-W46)", "url": "u", "createdAt": "2026-11-14T06:00:00Z"},
              {"title": "Review: new (2026-W47)", "url": "u", "createdAt": "2026-11-20T06:30:00Z"}]
    rows = db.needs_you(issues, [], linkedin_until="", today="2026-11-20", breaking_url="b",
                        now="2026-11-20T08:00:00Z", published_weeks={"2026-W46-en", "2026-W45-en"})
    items = [r["item"] for r in rows]
    assert "Review: new (2026-W47)" in items and "Review: done (2026-W46)" not in items



def test_a_breaking_draft_that_repeats_a_posted_story_is_hidden():
    """2026-11-20: the outage had been posted on 18 Nov, yet five later outage drafts were listed as waiting."""
    comments = [{"body": "**Ready to check: `2026-11-20-brk-ms-outage-en`**", "createdAt": "2026-11-20T04:00:00Z"},
                {"body": "**Ready to check: `2026-11-20-brk-anthropic-ipo-en`**", "createdAt": "2026-11-20T03:00:00Z"}]
    titles = {"2026-11-20-brk-ms-outage-en": ["Microsoft outage brings enterprise resilience gaps to light"],
              "2026-11-20-brk-anthropic-ipo-en": ["Why Anthropic Stock Is Up (and Down) Today"],
              "2026-11-18-brk-outages-en": ["Microsoft reveals hidden bug behind global Microsoft 365 outage"]}
    rows = db.needs_you([], comments, linkedin_until="", today="2026-11-20", breaking_url="b", now="2026-11-20T08:00:00Z",
                        breaking_titles=titles, posted_weeks={"2026-11-18-brk-outages-en"})
    items = [r["item"] for r in rows]
    assert not any("ms-outage" in i for i in items) and any("anthropic-ipo" in i for i in items)


def test_monetisation_rows_give_pace_and_date():
    rows = db.monetisation_rows(subscribers=41, hours_365=5.0, shorts_90=1200, subs_per_day=1.0, hours_per_day=0.1,
                                shorts_per_day=40, today="2026-11-24")
    get = {(r["tier"], r["metric"]): r for r in rows}
    s = get[("Fan funding", "Subscribers")]
    assert s["target"] == 500 and s["eta"] == "2028-02-26"   # 459 more at 1 a day
    assert get[("Ad revenue", "Shorts views")]["eta"] == "not at this pace"
    assert get[("Ad revenue", "Watch hours (long videos)")]["eta"] == "over 3 years at this pace"
    assert get[("Ad revenue", "Subscribers")]["current"] == 41
    assert get[("Ad revenue", "Shorts views")]["needed_per_day"] == 111111
    none = db.monetisation_rows(subscribers=None, hours_365=None, shorts_90=None, subs_per_day=None,
                                hours_per_day=None, shorts_per_day=None, today="2026-11-24")
    assert all(r["eta"] == "" for r in none)
    done = db.monetisation_rows(subscribers=600, hours_365=1, shorts_90=1, subs_per_day=0, hours_per_day=0,
                                shorts_per_day=0, today="2026-11-24")
    assert done[0]["eta"] == "reached" and done[1]["eta"] == "not at this pace"


def test_weekday_rows_average_each_day():
    rows = db.weekday_rows([("2026-11-23", 10, 60), ("2026-11-16", 20, 120), ("2026-11-22", 5, 0)])
    assert rows == [{"weekday": "Monday", "days": 2, "avg_views": 15.0, "avg_watch_hours": 1.5},
                    {"weekday": "Sunday", "days": 1, "avg_views": 5.0, "avg_watch_hours": 0.0}]


def test_episode_steps_from_the_review_issue_and_release():
    issue = {"url": "u", "createdAt": "2026-11-27T06:00:00Z", "comments": [
        {"author": {"login": "someone"}, "body": "approve", "createdAt": "2026-11-27T07:00:00Z"},
        {"author": {"login": "owner"}, "body": "Approve please", "createdAt": "2026-11-27T08:00:00Z"},
        {"author": {"login": "bot"}, "body": "**Episode ready to check: `2026-W48-en`**", "createdAt": "2026-11-28T01:00:00Z"}]}
    rows = db.episode_steps("2026-W48", issue, "owner", [], 0)
    st = [(r["step"], r["status"], r["date"]) for r in rows]
    assert st[:4] == [("Script ready for review", "done", "2026-11-27"), ("Script approved", "done", "2026-11-27"),
                      ("Episode and Shorts rendered", "done", "2026-11-28"), ("Publish approved", "next", "")]
    assert st[5][1] == "waiting" and st[6] == ("Shorts posted (0)", "waiting", "")
    pub = db.episode_steps("2026-W47", None, "o", [{"week": "2026-W47-en", "video_id": "v", "status": "public",
                                                   "release_at": "2026-11-22T13:00:00Z", "at": "2026-11-22T14:40Z"}], 3)
    assert {r["status"] for r in pub} == {"done"} and pub[0]["date"] == ""      # it is public, so every step is behind it
    assert pub[5]["date"] == "2026-11-22" and pub[5]["link"] == "https://youtu.be/v"


def test_episode_steps_use_the_live_upload_not_a_replaced_one():
    """2026-12-28: W52 had two replaced uploads and a held one before the public one, and never showed as public."""
    rel = lambda v, st, **k: {"week": "2026-W52", "video_id": v, "status": st, "release_at": "2026-12-27T14:00:00Z", **k}   # noqa: E731
    rows = db.episode_steps("2026-W52", None, "o", [rel("a", "replaced"), rel("b", "held"), rel("c", "replaced"),
                                                    rel("d", "public", at="2026-12-27T14:08:52Z")], 0)
    assert rows[5]["link"] == "https://youtu.be/d" and [r["status"] for r in rows[:6]] == ["done"] * 6
    # Scheduled but not approved: the date alone does not tick the approvals.
    rows = db.episode_steps("2026-W52", None, "o", [rel("a", "replaced"), rel("e", "waiting")], 0)
    assert rows[0]["status"] == "next" and rows[4]["link"] == "" and rows[4]["date"] == "2026-12-27"
    assert db.episode_steps("2026-W52", None, "o", [rel("a", "replaced")], 0)[4]["date"] == ""


def test_alerts_and_post_stats(tmp_path):
    alerts = db.alert_rows([{"job": "weekly", "result": "failure", "last_run_utc": "x"},
                            {"job": "social", "result": "success"}],
                           {"instagram": ("failing", "2 failed"), "youtube": ("working", "")}, False, "https://g")
    assert [a["level"] for a in alerts] == ["bad", "bad", "warn"]
    assert alerts[0]["link"] == "https://g/actions/workflows/weekly.yml"
    q = [{"title": "S", "week": "w", "posts": {"instagram": {"status": "posted", "media_id": "m1", "at": "2026-11-23"},
                                               "facebook": {"status": "posted", "video_id": "f1", "at": "2026-11-23"}}}]
    row = db.post_rows(q, stats={"m1": {"views": 120, "likes": 4}})[0]
    assert row["instagram_views"] == 120 and row["instagram_likes"] == 4 and row["facebook_views"] is None
    db.write_files(tmp_path, as_of="2026-11-24", channel={}, analytics=None, videos=[("Short", "S", 7, 7, 0, 1, "a")],
                   retention=[], queue=q, runs=[], video_subs={}, post_stats={"f1": {"views": 9}},
                   video_pct={"a": 71.4}, first_days={"a": 12},
                   money=[], weekdays=[], episode=[], alerts=alerts)
    v = read(tmp_path / "youtube_videos.csv")[0]
    assert v["subscribers_gained"] == "0" and v["avg_viewed_pct"] == "71.4" and v["views_first_2_days"] == "12"
    assert read(tmp_path / "posts.csv")[0]["facebook_views"] == "9"
    assert len(read(tmp_path / "alerts.csv")) == 3


def test_comments_count_viewers_not_the_channels_own_first_comment(tmp_path):
    """Founder 2026-12-01: the channel's own question under a Short is not a viewer comment."""
    from pipeline.publish import dashboard
    queue = [{"week": "2026-11-30-brk-x-en", "posts": {"youtube": {"url": "https://youtube.com/shorts/abc",
                                                                    "first_comment": "c1"}}},
             {"week": "2026-11-30-brk-y-en", "posts": {"youtube": {"url": "https://youtube.com/shorts/def"}}}]
    releases = [{"video_id": "ep1", "first_comment": "c2"}]
    assert dashboard.own_comment_videos(queue, releases) == {"abc", "ep1"}
    rows = [("Short", "X", 3, 0, 0, 3, "abc"), ("Short", "Y", 9, 0, 0, 2, "def"), ("Episode", "E", 50, 0, 1, 1, "ep1")]
    dashboard.write_files(tmp_path, as_of="2026-12-01", channel={}, analytics=None, videos=rows, retention=[],
                          queue=queue, runs=[], releases=releases)
    import csv
    got = {r["url"][-3:]: r["comments"] for r in csv.DictReader(open(tmp_path / "youtube_videos.csv"))}
    assert got == {"abc": "2", "def": "2", "ep1": "0"}


def test_tiktok_state_follows_what_the_queue_records():
    """A TikTok record with a link is a public post; only one without a link went to the founder's drafts."""
    from datetime import datetime, timedelta, timezone
    at = lambda h: (datetime.now(timezone.utc) - timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    public = lambda h: {"status": "posted", "at": at(h), "via": "buffer",  # noqa: E731
                        "url": "https://tiktok.com/@aithisweek/video/1"}
    draft = lambda h: {"status": "posted", "at": at(h), "url": "in your TikTok drafts"}  # noqa: E731
    q = lambda *rs: [{"posts": {"tiktok": r}} for r in rs]  # noqa: E731
    assert db.live_states(q(public(5), public(3)))["tiktok"] == ("working", "2 posted in the last 14 days")
    state, note = db.live_states(q(draft(9), public(3)))["tiktok"]
    assert state == "working" and note.startswith("1 posted") and "1 earlier" in note
    state, note = db.live_states(q(public(9), draft(3)))["tiktok"]
    assert state == "manual" and note.startswith("1 sent to your TikTok drafts") and "1 posted public" in note
    assert db.live_states(q(draft(3)))["tiktok"] == (
        "manual", "1 sent to your TikTok drafts in 14 days: post them from the app")


def test_kpi_lines_give_thirty_second_retention_and_subscribers_per_thousand_views():
    """Channel strategy 2026-12-06: the two weekly numbers the Monday report lacked. Read, never estimated."""
    curve = [(0.0, 1.0), (0.05, 0.62), (0.1, 0.45), (1.0, 0.05)]            # 600 s: 0.05 of it is 0:30
    assert round(db.watching_at(curve, 600), 3) == 0.62
    assert round(db.watching_at(curve, 600, 45), 3) == 0.535              # halfway between two points
    assert db.watching_at([], 600) is None and db.watching_at(curve, 0) is None and db.watching_at(curve, 20, 30) is None
    lines = db.kpi_lines((2000, 210.0, 100, 5), [("Ep one", curve, 600), ("No data", [], 600)])
    assert lines[1] == "### Strategy numbers"
    assert "- **Ep one**: 62% still watching at 0:30" in lines and not any("No data" in x for x in lines)
    assert "- Subscribers per 1,000 views, last 7 days: 2.5" in lines
    assert db.kpi_lines((40, 5.0, 30, 1), []) == ["", "### Strategy numbers", "",
                                                  "- Subscribers per 1,000 views: too few views to read (40 in 7 days)"]
    assert db.kpi_lines(None, []) == []


def test_subscriber_counts_a_day_and_a_video_and_the_latest_note():
    """Founder 2026-12-18: gained and lost a day and a video (YouTube names nobody), and each waiting Review shows
    what the pipeline last said."""
    assert db.subscriber_day_rows([["2026-12-17", 3, 1], ["2026-12-16", 0, 2]]) == [
        {"date": "2026-12-16", "gained": 0, "lost": 2, "net": -2}, {"date": "2026-12-17", "gained": 3, "lost": 1, "net": 2}]
    rows = db.subscriber_video_rows([["a", 5, 0], ["b", 1, 3], ["c", 0, 0]], {"a": "Episode A"})
    assert [(r["title"], r["net"]) for r in rows] == [("b", -2), ("Episode A", 5)]
    assert db.first_line("\n# Listen first (2026-W51)\n\n10 of 11 lines") == "Listen first (2026-W51)"
    assert db.first_line("**Edit ready** (run https://github.com/x/y/actions/runs/1)") == "Edit ready"
    issues = [{"number": 7, "title": "Review: this week (2026-W51)", "url": "u", "createdAt": "2026-12-16T06:00:00Z"}]
    row = db.needs_you(issues, [], linkedin_until="", today="2026-12-18", breaking_url="b",
                       now="2026-12-18T08:00:00Z", latest={7: ("Listen first (2026-W51)", "2026-12-18")})[0]
    assert (row["latest"], row["latest_at"], row["number"]) == ("Listen first (2026-W51)", "2026-12-18", 7)
