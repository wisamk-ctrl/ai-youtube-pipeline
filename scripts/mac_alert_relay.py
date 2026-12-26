#!/usr/bin/python3
"""Pipeline alerts to the founder's WhatsApp, through the bridge already on their Mac (founder 2026-11-21: "can we use
the same? It's already configured").

GitHub's runners cannot reach the WhatsApp bridge on localhost:8080, so the Mac fetches instead. Every 10 minutes
(launchd com.wissam.pipeline-alerts) this reads the repo's new issues and comments with the founder's own `gh`
login and sends, once each, to their WhatsApp self-chat:
  Security: channel changed  → WhatsApp + a Mac banner
Nothing else is sent, and nothing goes on the calendar (founder 2026-12-26): failed runs, shows at risk, health
reports, episodes and breaking Shorts stay on GitHub.
Only issues and comments written by the repo owner or the pipeline's bot are read: the repo is public, and a
stranger's comment must never reach the founder's phone.

Sending and the banner are the founder's existing `~/bin/whatsapp_monitor.py` functions (one implementation, so
the two never drift). Runs on macOS's /usr/bin/python3 (3.9), standard library only.
Installed to ~/bin by scripts/install_mac_alert_relay.sh.   `--test` sends one test message.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = "wisamk-ctrl/ai-youtube-pipeline"
GH = "/opt/homebrew/bin/gh"
STATE = Path.home() / "bin" / "state" / "pipeline_alerts.json"
BOT = "github-actions[bot]"
URGENT_TITLES = ("Security:",)


def _trusted(login: str, owner: str) -> bool:
    return login in (owner, BOT)


def classify_issue(issue: dict, owner: str):
    """(level, text) for a newly opened issue, or None."""
    if "pull_request" in issue or not _trusted((issue.get("user") or {}).get("login", ""), owner):
        return None
    title = issue.get("title", "")
    if title.startswith(URGENT_TITLES):
        return "urgent", f"🔴 AI This Week: {title}\n{issue.get('html_url', '')}"
    return None


def classify_comment(c: dict, titles: dict, owner: str):
    """(level, text) for a new comment, or None. `titles` maps issue number → title (open issues)."""
    if not _trusted((c.get("user") or {}).get("login", ""), owner):
        return None
    n = int(re.sub(r"\D", "", (c.get("issue_url") or "").rsplit("/", 1)[-1]) or 0)
    url = c.get("html_url", "")
    title = titles.get(n, "")
    if title.startswith(URGENT_TITLES) and c.get("user", {}).get("login") == BOT:
        return "urgent", f"🔴 AI This Week — update on «{title}»\n{url}"
    return None


def _load(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _save(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    state["sent"] = state.get("sent", [])[-500:]
    path.write_text(json.dumps(state, indent=1), encoding="utf-8")


def _all(gh, path: str) -> list:
    """Every page of a GitHub list. The repo is public: one page alone can be filled by strangers' posts."""
    out, page = [], 1
    while True:
        got = gh(f"{path}&per_page=100&page={page}") or []
        out += got
        if len(got) < 100:
            return out
        page += 1


def run(gh, send, alarm, state_path: Path, owner: str, now: str | None = None, since_override: str | None = None) -> int:
    """One pass. gh(path) → parsed JSON; send(text) → True when delivered; alarm(text) for urgent ones.
    Returns the number of alerts sent. The first run only records the time: nothing old is sent.
    An alert that cannot be sent is kept in the state ("pending") and tried again on every run until it goes."""
    now = now or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    state = _load(state_path)
    if state is None:
        _save(state_path, {"since": now, "sent": []})
        return 0
    since = since_override or (datetime.strptime(state["since"], "%Y-%m-%dT%H:%M:%SZ")
                               - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
    issues = _all(gh, f"repos/{REPO}/issues?state=open&since={since}")
    titles = {i["number"]: i.get("title", "") for i in issues            # a stranger's title is never relayed
              if "number" in i and "pull_request" not in i and _trusted((i.get("user") or {}).get("login", ""), owner)}
    alerts = []
    for i in issues:
        if i.get("created_at", "") >= since:
            alerts.append((f"i{i['id']}", classify_issue(i, owner)))
    for c in _all(gh, f"repos/{REPO}/issues/comments?since={since}"):
        alerts.append((f"c{c['id']}", classify_comment(c, titles, owner)))
    queue = state.get("pending", [])
    known = set(state.get("sent", [])) | {a["key"] for a in queue}
    for key, found in alerts:
        if found and key not in known:
            known.add(key)
            queue.append({"key": key, "level": found[0], "text": found[1]})
    count, pending = 0, []
    for a in queue:
        if send(a["text"]):
            state.setdefault("sent", []).append(a["key"])
            count += 1
        else:
            pending.append(a)
        if a["level"] == "urgent" and not a.get("alarmed"):              # also when WhatsApp is down, once
            a["alarmed"] = True
            try:
                alarm(a["text"])
            except Exception as e:                                       # the WhatsApp message must not repeat
                print(f"banner failed: {e}", file=sys.stderr)
    state.update(since=now, pending=pending)
    _save(state_path, state)
    return count


def _gh(path: str):
    out = subprocess.run([GH, "api", path], capture_output=True, text=True, timeout=60)
    if out.returncode != 0:
        raise RuntimeError(f"gh api {path.split('?')[0]}: {out.stderr.strip()[:200]}")
    return json.loads(out.stdout or "null")


def main() -> int:
    sys.path.insert(0, str(Path.home() / "bin"))
    import whatsapp_monitor as wm                    # the founder's bridge sender and Mac banner

    def alarm(text: str) -> None:
        wm.send_notification("AI This Week", text.splitlines()[0])

    if "--test" in sys.argv:
        ok = wm.send_whatsapp_to_self("✅ AI This Week alerts are connected. You'll get "
                                      "channel-security messages here.")
        print("test message sent" if ok else "test message FAILED (is the bridge running?)")
        return 0 if ok else 1
    n = run(_gh, wm.send_whatsapp_to_self, alarm, STATE, REPO.split("/")[0])
    waiting = len((_load(STATE) or {}).get("pending", []))
    print(f"{datetime.now():%Y-%m-%d %H:%M} pipeline alerts: {n} sent" + (f", {waiting} waiting" if waiting else ""))
    return 1 if waiting else 0


if __name__ == "__main__":
    sys.exit(main())
