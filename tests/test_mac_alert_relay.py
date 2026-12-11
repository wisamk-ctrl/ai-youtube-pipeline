"""Mac relay for pipeline alerts (scripts/mac_alert_relay.py). Founder 2026-11-21: reuse the WhatsApp bridge that already
sends the Mac-health, NAS and bill messages. GitHub cannot reach the Mac, so the Mac polls GitHub and sends."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("relay", Path(__file__).parents[1] / "scripts" / "mac_alert_relay.py")
relay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(relay)

OWNER = "wisamk-ctrl"


def issue(n, title, login="github-actions[bot]", created="2026-11-21T06:00:00Z"):
    return {"id": 1000 + n, "number": n, "title": title, "user": {"login": login}, "created_at": created,
            "html_url": f"https://github.com/x/y/issues/{n}"}


def comment(cid, n, body, login="github-actions[bot]", created="2026-11-21T06:05:00Z"):
    return {"id": cid, "body": body, "user": {"login": login}, "created_at": created,
            "issue_url": f"https://api.github.com/repos/x/y/issues/{n}", "html_url": f"https://github.com/x/y/issues/{n}#c{cid}"}


def test_urgent_and_info_alerts_are_classified():
    titles = {52: "Review: W47"}
    assert relay.classify_issue(issue(60, "Security: channel changed"), OWNER)[0] == "urgent"
    assert relay.classify_issue(issue(61, "Show at risk"), OWNER)[0] == "urgent"
    assert relay.classify_issue(issue(62, "Run failed: render job (assemble)"), OWNER)[0] == "urgent"
    assert relay.classify_issue(issue(63, "Weekly numbers 2026-11-23"), OWNER) is None
    level, text = relay.classify_comment(comment(1, 52, "**Episode ready to check: `2026-W47-en`**\n\nlinks"), titles, OWNER)
    assert level == "info" and "2026-W47-en" in text and "publish" in text
    level, text = relay.classify_comment(comment(2, 40, "**Ready to check: `2026-11-21-brk-x-en`**"), {}, OWNER)
    assert level == "info" and "2026-11-21-brk-x-en" in text
    assert relay.classify_comment(comment(3, 52, "approve", login=OWNER), titles, OWNER) is None


def test_strangers_are_never_relayed():
    """The repo is public: anyone can open an issue or comment. Only the founder and the pipeline's bot count."""
    assert relay.classify_issue(issue(70, "Security: channel changed", login="random-user"), OWNER) is None
    assert relay.classify_comment(comment(4, 52, "**Episode ready to check: `x`**", login="random-user"), {}, OWNER) is None


def test_first_run_is_silent_then_each_alert_goes_once(tmp_path):
    state = tmp_path / "state.json"
    sent, alarms = [], []
    gh = lambda path: [issue(60, "Security: channel changed")] if "/issues?" in path else []
    relay.run(gh, sent.append, alarms.append, state, OWNER, now="2026-11-21T06:10:00Z")
    assert sent == [] and alarms == []                      # first run: remember now, send nothing old
    relay.run(gh, lambda t: sent.append(t) or True, alarms.append, state, OWNER, now="2026-11-21T06:20:00Z",
              since_override="2026-11-21T05:00:00Z")
    relay.run(gh, lambda t: sent.append(t) or True, alarms.append, state, OWNER, now="2026-11-21T06:30:00Z",
              since_override="2026-11-21T05:00:00Z")
    assert len(sent) == 1 and len(alarms) == 1 and "Security" in sent[0]


def test_a_failed_send_is_retried_next_run(tmp_path):
    state = tmp_path / "state.json"
    gh = lambda path: [comment(9, 40, "**Ready to check: `brk-a`**")] if "/comments?" in path else []
    relay.run(gh, lambda t: True, lambda t: None, state, OWNER, now="2026-11-21T06:00:00Z")   # first run
    tries = []
    relay.run(gh, lambda t: tries.append(t) and False, lambda t: None, state, OWNER, now="2026-11-21T06:10:00Z",
              since_override="2026-11-21T05:00:00Z")
    relay.run(gh, lambda t: tries.append(t) or True, lambda t: None, state, OWNER, now="2026-11-21T06:20:00Z",
              since_override="2026-11-21T05:00:00Z")
    assert len(tries) == 2


# --- Health: alerts, without the people-posts noise (founder 2026-12-11) ----------------------------------------
QUIET = ("- People posts: A (LinkedIn) has last post 9 days ago; the Mac task may be skipping it (check the run "
         "report), or set quiet_ok: true")
COUNT = "- People posts: 62 followed accounts went quiet (the Mac task may be skipping them; names folded below)"


def test_a_health_report_of_only_people_posts_noise_sends_nothing():
    body = f"### People posts\n{COUNT}\n\n<details><summary>62 quiet accounts</summary>\n\n{QUIET}\n\n</details>\n"
    assert relay.classify_issue({**issue(80, "Health: needs a look"), "body": body}, OWNER) is None
    assert relay.classify_comment(comment(5, 80, body), {80: "Health: needs a look"}, OWNER) is None
    assert relay.classify_comment(comment(6, 80, f"### People posts\n{QUIET}\n"), {80: "Health: needs a look"}, OWNER) is None


def test_a_health_report_with_a_real_problem_alerts_with_that_line():
    body = (f"### ElevenLabs\n- 4,500 characters left, under the 10,000 floor\n\n### People posts\n{COUNT}\n"
            f"<details><summary>1</summary>\n\n- Something folded\n\n</details>\n")
    level, text = relay.classify_issue({**issue(81, "Health: needs a look"), "body": body}, OWNER)
    assert level == "urgent" and "4,500 characters" in text and "went quiet" not in text and "folded" not in text
    level, text = relay.classify_comment(comment(7, 81, "### A run failed\n- **preview**: https://x/runs/1\n"),
                                         {81: "Health: needs a look"}, OWNER)
    assert level == "urgent" and "preview" in text


def test_a_stale_people_posts_store_still_alerts():
    body = "### People posts\n- People posts: last read 5 days ago (the Mac task reads LinkedIn and X daily)\n"
    assert relay.classify_issue({**issue(82, "Health: needs a look"), "body": body}, OWNER)[0] == "urgent"


def test_the_relay_noise_matches_the_health_reports_wording():
    from pipeline.publish import health
    out, _ = health.fold_quiet({"People posts": [QUIET[2:]]})
    assert relay.health_lines(health.report(out)) == []
    assert relay.health_lines("- " + QUIET[2:]) == []
