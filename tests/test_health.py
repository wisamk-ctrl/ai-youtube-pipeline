"""The daily health check (pipeline/publish/health.py): a silent failure must never look like a quiet day."""
from datetime import datetime, timezone
from pathlib import Path

import yaml

from pipeline.publish import health

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 11, 23, 6, 0, tzinfo=timezone.utc)


def entry(due="2026-11-22T10:00:00Z", approved=True, **posts):
    return {"id": "2026-W47-en#1", "due": due, "approved": approved, "posts": posts}


# --- the queue -----------------------------------------------------------------------------------------------
def test_queue_clean_when_posted_or_deliberately_held():
    q = [entry(youtube={"status": "posted"}, instagram={"status": "skipped", "note": "held 2026-11-22"})]
    assert health.queue_problems(q, NOW) == []


def test_queue_flags_failed_and_unconfirmed():
    q = [entry(youtube={"status": "failed", "error": "HTTP 500"}, tiktok={"status": "unconfirmed", "error": "no answer"})]
    out = health.queue_problems(q, NOW)
    assert len(out) == 2 and "HTTP 500" in out[0] and "2026-W47-en#1" in out[0] and "by hand" in out[1]


def test_queue_flags_a_post_given_up_after_its_retries():
    q = [entry(facebook={"status": "skipped", "error": "(#200) permission", "attempts": 3})]
    assert "gave up" in health.queue_problems(q, NOW)[0]


def test_queue_flags_an_approved_due_post_nobody_sent():
    q = [entry(due="2026-11-23T01:00:00Z", youtube={"status": "queued"})]
    assert "still waiting" in health.queue_problems(q, NOW)[0]


def test_queue_ignores_not_due_unapproved_and_old():
    q = [entry(due="2026-11-23T05:30:00Z", youtube={"status": "queued"}),          # due 30 min ago: the hourly job has time
         entry(due="2026-11-29T13:00:00Z", youtube={"status": "queued"}),
         entry(approved=False, youtube={"status": "queued"}),
         entry(due="2026-10-01T10:00:00Z", youtube={"status": "failed", "error": "old"})]
    assert health.queue_problems(q, NOW) == []


# --- the news watch ------------------------------------------------------------------------------------------
def test_ingest_fresh_and_finding_items_is_fine():
    runs = [{"at": "2026-11-23T02:41+00:00", "found": 400}, {"at": "2026-11-23T04:41+00:00", "found": 420}]
    assert health.ingest_problems(runs, NOW) == []


def test_ingest_flags_a_stale_watch_and_no_runs():
    assert "2026-11-22T18:42" in health.ingest_problems([{"at": "2026-11-22T18:42+00:00", "found": 400}], NOW)[0]
    assert health.ingest_problems([], NOW)


def test_ingest_flags_runs_that_find_nothing():
    runs = [{"at": f"2026-11-23T0{h}:41+00:00", "found": 0} for h in (1, 3, 5)]
    assert "found nothing" in health.ingest_problems(runs, NOW)[0]


# --- scheduled workflows -------------------------------------------------------------------------------------
def test_workflow_flags_no_recent_success():
    last = {"social": "2026-11-23T05:23:00Z", "news-watch": "2026-11-22T10:00:00Z", "inbox": None}
    out = health.workflow_problems(last, NOW, {"social": 6, "news-watch": 8, "inbox": 50})
    assert len(out) == 2 and "news-watch" in out[0] and "inbox" in out[1] and "never" in out[1]


def test_every_scheduled_workflow_has_a_limit_in_settings():
    limits = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))["health"]["max_age_hours"]
    scheduled = health.scheduled_workflows(ROOT / ".github" / "workflows")
    assert set(scheduled) - {"health"} == set(limits), "a workflow with a schedule needs health.max_age_hours.<name>"


def test_every_workflow_is_watched_one_way_or_the_other():
    """Scheduled workflows: the daily last-success check. The rest: health.yml's workflow_run list, a copy of their
    names that this keeps from drifting."""
    flows = ROOT / ".github" / "workflows"
    names = {yaml.safe_load(f.read_text(encoding="utf-8"))["name"] for f in flows.glob("*.yml")}
    doc = yaml.safe_load((flows / "health.yml").read_text(encoding="utf-8"))
    watched = set(doc[True]["workflow_run"]["workflows"])                       # PyYAML reads the key `on` as True
    # 2026-12-09: the scheduled jobs that spend money also alert the moment a run fails
    spenders = {"news-watch", "weekly-roundup", "inbox"}
    assert watched == (names - set(health.scheduled_workflows(flows))) | spenders


# --- connections ---------------------------------------------------------------------------------------------
REPORT = """**Connected accounts**

- LinkedIn: connected as **Some Name**
- Instagram: not connected (no `INSTAGRAM_TOKEN` secret)
- Composio, Facebook: Page **AI This Week**
- Composio, Instagram: connected as **@aithisweek**
- YouTube: connected to **AI This Week** (@aithisweekme) · analytics allowed
- TikTok: sign-in saved
"""


def test_identities_are_the_bold_names_per_line():
    ids = health.identities(REPORT)
    assert ids["Composio, Instagram"] == ["@aithisweek"] and ids["LinkedIn"] == ["Some Name"]
    assert "Instagram" not in ids and "TikTok" not in ids


def test_connections_clean_against_their_own_baseline():
    assert health.connection_problems(REPORT, health.identities(REPORT)) == []
    assert health.connection_problems(REPORT, {}) == []                         # first run: nothing to compare yet


def test_connections_flag_a_refused_sign_in():
    bad = REPORT.replace("connected as **Some Name**", "the saved token was refused (HTTP 401). Make a new one.")
    out = health.connection_problems(bad, health.identities(REPORT))
    assert len(out) == 1 and "LinkedIn" in out[0] and "401" in out[0]


def test_connections_flag_not_usable_and_wrong_channel():
    bad = REPORT.replace("connected as **@aithisweek**", "not usable (HTTP 403 [812])").replace(
        "· analytics allowed", "⚠️ NOT the show's channel: connect again and pick AI This Week")
    out = health.connection_problems(bad, {})
    assert len(out) == 2 and "Composio, Instagram" in out[0] and "YouTube" in out[1]


def test_connections_flag_a_changed_account():
    out = health.connection_problems(REPORT.replace("@aithisweek**", "@someone_else**"), health.identities(REPORT))
    assert len(out) == 1 and "@aithisweek" in out[0] and "@someone_else" in out[0]


def test_connections_flag_an_account_that_went_missing():
    gone = REPORT.replace("- LinkedIn: connected as **Some Name**", "- LinkedIn: not connected (no `LINKEDIN_TOKEN` secret)")
    out = health.connection_problems(gone, health.identities(REPORT))
    assert len(out) == 1 and "LinkedIn" in out[0] and "was Some Name" in out[0]


# --- the report ----------------------------------------------------------------------------------------------
def test_report_groups_problems_and_says_all_clear():
    assert "All clear" in health.report({})
    body = health.report({"Posting queue": ["a", "b"], "News watch": []})
    assert "### Posting queue" in body and "- a" in body and "News watch" not in body


def test_wallet_flags_a_low_or_unreadable_balance():
    assert health.wallet_problems(12.0, 5) == []
    assert "$1.28" in health.wallet_problems(1.28, 5)[0] and "$5" in health.wallet_problems(1.28, 5)[0]
    assert "could not be read" in health.wallet_problems(None, 5)[0]


# --- ElevenLabs, LinkedIn (founder 2026-12-11) ---------------------------------------------------------------
def test_elevenlabs_warns_under_the_floor_and_gives_the_reset_date():
    reset = int(datetime(2026, 12, 20, tzinfo=timezone.utc).timestamp())
    ok, line = health.elevenlabs_problems({"character_count": 50_000, "character_limit": 100_000,
                                           "next_character_count_reset_unix": reset}, 10_000)
    assert ok == [] and "50,000 of 100,000" in line and "2026-12-20" in line
    low, line = health.elevenlabs_problems({"character_count": 95_500, "character_limit": 100_000,
                                            "next_character_count_reset_unix": reset}, 10_000)
    assert len(low) == 1 and "4,500" in low[0] and "2026-12-20" in low[0] and "4,500" in line
    bad, line = health.elevenlabs_problems({"detail": {"status": "invalid_api_key"}}, 10_000)
    assert "could not be read" in bad[0] and line == ""


def test_linkedin_token_warns_14_days_ahead():
    assert health.linkedin_problems("", NOW, 14) == []                          # no date saved: nothing to say
    assert health.linkedin_problems("2026-12-08", NOW, 14) == []                # 15 days left
    soon = health.linkedin_problems("2026-12-07", NOW, 14)
    assert len(soon) == 1 and "in 14 days" in soon[0] and "connect" in soon[0]
    assert "expired on 2026-11-20" in health.linkedin_problems("2026-11-20", NOW, 14)[0]
    assert "not a date" in health.linkedin_problems("soon", NOW, 14)[0]


def test_health_job_gets_the_elevenlabs_key_and_the_linkedin_date():
    env = yaml.safe_load((ROOT / ".github" / "workflows" / "health.yml").read_text(encoding="utf-8"))["jobs"]["check"]["env"]
    assert env["ELEVENLABS_API_KEY"] == "${{ secrets.ELEVENLABS_API_KEY }}"
    assert env["LINKEDIN_TOKEN_UNTIL"] == "${{ secrets.LINKEDIN_TOKEN_UNTIL }}"


# --- the people-posts noise is folded (2026-12-11) --------------------------------------------------------------
def _quiet(name):
    return (f"People posts: {name} (LinkedIn) has last post 9 days ago; the Mac task may be skipping it "
            f"(check the run report), or set quiet_ok: true")


def test_quiet_accounts_become_one_count_line_with_the_names_folded():
    problems = {"People posts": [_quiet(f"A{i}") for i in range(62)], "Posting queue": ["x failed"]}
    out, folded = health.fold_quiet(problems)
    assert out["Posting queue"] == ["x failed"] and "Posting queue" not in folded
    assert out["People posts"] == ["People posts: 62 followed accounts went quiet (the Mac task may be skipping them; "
                                   "names folded below)"]
    assert len(folded["People posts"]) == 62
    body = health.report(out, folded)
    head, _, rest = body.partition("<details>")
    folded_part, _, tail = rest.partition("</details>")
    visible = head + tail
    assert visible.count("- ") == 2 and "x failed" in visible and "A0 " not in visible   # the real alert stays visible
    assert "62 quiet accounts" in folded_part and "A61 " in folded_part


def test_a_stale_store_is_not_folded():
    stale = "People posts: last read 5 days ago (the Mac task reads LinkedIn and X daily; is the Mac on and Chrome signed in?)"
    out, folded = health.fold_quiet({"People posts": [stale]})
    assert out == {"People posts": [stale]} and folded == {}


def test_quiet_mark_matches_the_people_posts_wording():
    from pipeline.ingestion import people_posts
    store = {"fetched_at": NOW.isoformat(), "posts": []}
    lines = people_posts.quiet_problems(store, [{"name": "A", "platform": "x"}, {"name": "B", "quiet_ok": True}], NOW, 7)
    assert len(lines) == 1 and health.QUIET_MARK in lines[0]


# --- the daily issues that go stale (2026-12-11) ----------------------------------------------------------------
def _gi(n, title, created="2026-11-18T05:20:00Z", login="github-actions[bot]", **kw):
    return {"number": n, "title": title, "created_at": created, "user": {"login": login}, "state": "open", **kw}


def test_only_the_bots_old_inbox_and_whatsapp_kit_issues_are_closed():
    issues = [
        _gi(1, "Inbox: Fri 11 Dec"),                                             # old enough: closed
        _gi(2, "WhatsApp kit: G42 Completes First 200MW Phase"),                 # closed
        _gi(3, "WhatsApp kit: أوبن إيه آي وأنثروبيك مكشوفتان"),                    # Arabic title: closed
        _gi(4, "Inbox: Mon 23 Nov", created="2026-11-21T06:00:00Z"),            # 2 days old: kept
        _gi(5, "Inbox: Fri 11 Dec", login="wisamk-ctrl"),                       # a person's: kept
        _gi(6, "Health: needs a look"), _gi(7, "Review: 2026-W47"), _gi(8, "Run failed: render (assemble)"),
        _gi(9, "Show at risk"), _gi(10, "Inbox: anything else"), _gi(11, "Re: Inbox: Fri 11 Dec"),
        _gi(12, "WhatsApp kit:"), _gi(13, "WhatsApp kits: x"),
        _gi(14, "Inbox: Fri 11 Dec", pull_request={"url": "x"}),                 # a pull request: kept
        _gi(15, "Inbox: Fri 11 Dec", state="closed"),
        _gi(16, "Inbox: Fri 11 Dec", created="not a date"),
    ]
    assert health.stale_daily_issues(issues, NOW, 3) == [1, 2, 3]


def test_the_matcher_follows_the_titles_the_code_writes():
    """scripts/inbox.py and scripts/channel.py status_kit are the only writers of these titles."""
    inbox = (ROOT / "scripts" / "inbox.py").read_text(encoding="utf-8")
    kit = (ROOT / "scripts" / "channel.py").read_text(encoding="utf-8")
    assert 'f"Inbox: {NOW:%a %d %b}"' in inbox and 'f"WhatsApp kit: {title' in kit
    for day in (datetime(2026, 12, d, tzinfo=timezone.utc) for d in range(1, 8)):
        assert health.DAILY_TITLES.match(f"Inbox: {day:%a %d %b}")


def test_health_runs_the_tidy_step_after_the_check():
    steps = yaml.safe_load((ROOT / ".github" / "workflows" / "health.yml").read_text(encoding="utf-8"))["jobs"]["check"]["steps"]
    runs = [s.get("run", "") for s in steps]
    tidy = runs.index("python scripts/health.py tidy")
    assert runs.index("python scripts/health.py check") < tidy
    assert steps[tidy]["if"] == "always()" and steps[tidy]["continue-on-error"] is True
