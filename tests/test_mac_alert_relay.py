"""Mac relay for pipeline alerts (scripts/mac_alert_relay.py). Founder 2026-11-21: reuse the WhatsApp bridge that already
sends the Mac-health, NAS and bill messages. GitHub cannot reach the Mac, so the Mac polls GitHub and sends."""
import importlib.util
import sys
import types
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


def test_only_channel_security_is_relayed():
    """Founder 2026-12-26: everything else stays on GitHub."""
    level, text = relay.classify_issue(issue(60, "Security: channel changed"), OWNER)
    assert level == "urgent" and "Security: channel changed" in text
    level, text = relay.classify_comment(comment(1, 60, "changed again"), {60: "Security: channel changed"}, OWNER)
    assert level == "urgent" and "Security: channel changed" in text
    for title in ("Show at risk", "Run failed: render job (assemble)", "Health: needs a look", "Weekly numbers 2026-11-23"):
        report = {**issue(61, title), "body": "- 4,500 characters left, under the 10,000 floor"}
        assert relay.classify_issue(report, OWNER) is None, title
        assert relay.classify_comment(comment(2, 61, report["body"]), {61: title}, OWNER) is None, title
    for body in ("**Episode ready to check: `2026-W47-en`**\n\nlinks", "**Ready to check: `2026-11-21-brk-x-en`**"):
        assert relay.classify_comment(comment(3, 52, body), {52: "Review: W47"}, OWNER) is None, body


def test_a_security_alert_shows_a_banner_and_never_touches_the_calendar(monkeypatch, tmp_path, capsys):
    calls = []
    fake = types.SimpleNamespace(send_whatsapp_to_self=lambda t: calls.append("whatsapp") or True,
                                 send_notification=lambda *a: calls.append("banner"),
                                 phone_alert=lambda t: calls.append("calendar"))
    monkeypatch.setitem(sys.modules, "whatsapp_monitor", fake)
    monkeypatch.setattr(sys, "argv", ["relay"])
    monkeypatch.setattr(relay, "STATE", started(tmp_path))
    new = issue(60, "Security: channel changed", created="2099-01-01T00:00:00Z")
    monkeypatch.setattr(relay, "_gh", lambda path: [new] if "/issues?" in path else [])
    assert relay.main() == 0
    assert calls == ["whatsapp", "banner"]


def test_strangers_are_never_relayed():
    """The repo is public: anyone can open an issue or comment. Only the founder and the pipeline's bot count."""
    assert relay.classify_issue(issue(70, "Security: channel changed", login="random-user"), OWNER) is None
    assert relay.classify_comment(comment(4, 60, "hello", login="random-user"), {60: "Security: channel changed"}, OWNER) is None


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
    gh = lambda path: [issue(60, "Security: channel changed")] if "/issues?" in path else []
    relay.run(gh, lambda t: True, lambda t: None, state, OWNER, now="2026-11-21T06:00:00Z")   # first run
    tries = []
    relay.run(gh, lambda t: tries.append(t) and False, lambda t: None, state, OWNER, now="2026-11-21T06:10:00Z",
              since_override="2026-11-21T05:00:00Z")
    relay.run(gh, lambda t: tries.append(t) or True, lambda t: None, state, OWNER, now="2026-11-21T06:20:00Z",
              since_override="2026-11-21T05:00:00Z")
    assert len(tries) == 2


# --- No alert is lost, crowded out or written by a stranger (2026-12-26) ------------------------------------------
def started(tmp_path):
    """A state file past its silent first run."""
    state = tmp_path / "state.json"
    relay.run(lambda path: [], lambda t: True, lambda t: None, state, OWNER, now="2026-11-21T06:00:00Z")
    return state


def paged(path, items):
    """What GitHub returns for this path: one page of `items`."""
    q = dict(p.split("=", 1) for p in path.split("?", 1)[1].split("&"))
    size, page = int(q["per_page"]), int(q.get("page", 1))
    return items[(page - 1) * size:page * size]


def test_an_alert_that_cannot_be_sent_waits_until_whatsapp_is_back(tmp_path):
    """The bridge is down for hours and the issue is closed meanwhile: GitHub no longer lists it, the alert still goes."""
    state, sent = started(tmp_path), []
    listed = lambda path: [issue(60, "Security: channel changed", created="2026-11-21T06:05:00Z")] if "/issues?" in path else []
    gone = lambda path: []
    relay.run(listed, lambda t: False, lambda t: None, state, OWNER, now="2026-11-21T06:10:00Z")
    relay.run(gone, lambda t: False, lambda t: None, state, OWNER, now="2026-11-21T09:00:00Z")
    relay.run(gone, lambda t: sent.append(t) or True, lambda t: None, state, OWNER, now="2026-11-21T12:00:00Z")
    relay.run(gone, lambda t: sent.append(t) or True, lambda t: None, state, OWNER, now="2026-11-21T12:10:00Z")
    assert len(sent) == 1 and "Security" in sent[0]


def test_the_banner_goes_once_even_when_whatsapp_is_down(tmp_path):
    state, alarms = started(tmp_path), []
    gh = lambda path: [issue(60, "Security: channel changed", created="2026-11-21T06:05:00Z")] if "/issues?" in path else []
    relay.run(gh, lambda t: False, alarms.append, state, OWNER, now="2026-11-21T06:10:00Z")
    assert len(alarms) == 1
    relay.run(gh, lambda t: False, alarms.append, state, OWNER, now="2026-11-21T06:12:00Z")
    relay.run(gh, lambda t: True, alarms.append, state, OWNER, now="2026-11-21T06:14:00Z")
    assert len(alarms) == 1


def test_a_broken_banner_does_not_repeat_the_whatsapp_message(tmp_path):
    state, sent = started(tmp_path), []
    gh = lambda path: [issue(60, "Security: channel changed", created="2026-11-21T06:05:00Z")] if "/issues?" in path else []

    def alarm(text):
        raise RuntimeError("banner refused")
    for now in ("2026-11-21T06:10:00Z", "2026-11-21T06:12:00Z"):
        relay.run(gh, lambda t: sent.append(t) or True, alarm, state, OWNER, now=now)
    assert len(sent) == 1


def test_many_issues_by_strangers_do_not_push_an_alert_off_the_page(tmp_path):
    state, sent = started(tmp_path), []
    noise = [issue(1000 + k, "hello", login="random-user", created="2026-11-21T06:06:00Z") for k in range(250)]
    items = noise + [issue(60, "Security: channel changed", created="2026-11-21T06:05:00Z")]
    gh = lambda path: paged(path, items) if "/issues?" in path else []
    relay.run(gh, lambda t: sent.append(t) or True, lambda t: None, state, OWNER, now="2026-11-21T06:10:00Z")
    assert len(sent) == 1 and "Security" in sent[0]


def test_many_comments_by_strangers_do_not_push_an_alert_off_the_page(tmp_path):
    state, sent = started(tmp_path), []
    noise = [comment(5000 + k, 40, "hello", login="random-user") for k in range(250)]
    items = noise + [comment(9, 60, "changed again")]
    opened = issue(60, "Security: channel changed", created="2026-11-20T06:00:00Z")
    gh = lambda path: paged(path, items) if "/comments?" in path else [opened]
    relay.run(gh, lambda t: sent.append(t) or True, lambda t: None, state, OWNER, now="2026-11-21T06:10:00Z")
    assert len(sent) == 1 and "Security" in sent[0]


def test_a_strangers_issue_title_is_not_relayed_when_the_bot_comments_on_it(tmp_path):
    for login, expected in (("random-user", 0), (relay.BOT, 1)):
        sent = []
        (tmp_path / login).mkdir()
        state = started(tmp_path / login)
        opened = issue(70, "Security: call this number", login=login, created="2026-11-20T06:00:00Z")
        gh = lambda path: [opened] if "/issues?" in path else [comment(11, 70, "Thanks, noted.")]
        relay.run(gh, lambda t: sent.append(t) or True, lambda t: None, state, OWNER, now="2026-11-21T06:10:00Z")
        assert len(sent) == expected, login
