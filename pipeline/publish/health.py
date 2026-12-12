"""Daily health check (founder 2026-11-23): a silent failure must never look like a quiet day.

Every run was green while nothing told the founder about a refused sign-in, a post dropped after its retries or a
news watch that had stopped. These checks ask "did the last SUCCESS happen, and for the right account", never "did
it run". Pure functions; scripts/health.py does the reading, the issue and the WhatsApp message.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

_BOLD = re.compile(r"\*\*(.+?)\*\*")
_BROKEN = ("refused", "not usable", "NOT the show's channel", "no Page connected")


def _when(text: str) -> datetime:
    d = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def queue_problems(queue: list[dict[str, Any]], now: datetime, stuck_hours: float = 3, days: int = 14) -> list[str]:
    """Posts that failed, may be live but are unconfirmed, were given up on, or are approved and due yet unsent."""
    out = []
    for e in queue:
        due = _when(e["due"])
        if due < now - timedelta(days=days) or due > now:
            continue
        for p, r in e.get("posts", {}).items():
            s, err, tag = r.get("status"), r.get("error", ""), f"{e['id']} on {p}"
            if s == "failed":
                out.append(f"{tag}: failed, will retry ({err})")
            elif s == "unconfirmed":
                out.append(f"{tag}: may already be live and was not sent again; check it by hand ({err})")
            elif s == "skipped" and err and not r.get("note"):
                out.append(f"{tag}: gave up after {r.get('attempts', '?')} tries ({err})")
            elif s == "queued" and e.get("approved") and due < now - timedelta(hours=stuck_hours):
                out.append(f"{tag}: approved and due since {e['due']}, still waiting")
    return out


def ingest_problems(runs: list[dict[str, Any]], now: datetime, max_age_hours: float = 8, empty_runs: int = 3) -> list[str]:
    """The news watch (data/news_watch.json → runs): its last run is recent and the sources still return items."""
    if not runs:
        return ["The news watch has no recorded run"]
    last = runs[-1]
    if _when(last["at"]) < now - timedelta(hours=max_age_hours):
        return [f"The news watch last ran at {last['at']} (expected every two hours)"]
    tail = runs[-empty_runs:]
    if len(tail) == empty_runs and all(not r.get("found") for r in tail):
        return [f"The news watch found nothing in its last {empty_runs} runs: the sources may be failing"]
    return []


def workflow_problems(last_success: dict[str, str | None], now: datetime, max_age_hours: dict[str, float]) -> list[str]:
    """Each scheduled workflow's last SUCCESSFUL run is recent enough (GitHub also switches schedules off quietly)."""
    out = []
    for name, hours in max_age_hours.items():
        at = last_success.get(name)
        if not at:
            out.append(f"{name}: never succeeded in the runs GitHub keeps")
        elif _when(at) < now - timedelta(hours=hours):
            out.append(f"{name}: last success {at}, more than {hours:g} hours ago")
    return out


def wallet_problems(balance: float | None, min_usd: float) -> list[str]:
    """HeyGen's prepaid API wallet pays for speech and face clips; empty, a breaking Short's render is refused."""
    if balance is None:
        return ["HeyGen's API wallet could not be read"]
    if balance < min_usd:
        return [f"HeyGen's API wallet holds ${balance:.2f}, under the ${min_usd:g} floor: top it up at app.heygen.com (API)"]
    return []


def elevenlabs_problems(sub: dict[str, Any] | None, min_left: int) -> tuple[list[str], str]:
    """ElevenLabs characters left this period (/v1/user/subscription), and a status line with the reset date that is
    printed every day (founder 2026-12-11)."""
    try:
        used, limit = int(sub["character_count"]), int(sub["character_limit"])     # type: ignore[index]
    except (KeyError, TypeError, ValueError):
        return [f"ElevenLabs' character balance could not be read ({str(sub)[:120]})"], ""
    reset = sub.get("next_character_count_reset_unix")                             # type: ignore[union-attr]
    when = datetime.fromtimestamp(int(reset), timezone.utc).strftime("%Y-%m-%d") if reset else "an unknown date"
    left = limit - used
    line = f"ElevenLabs: {left:,} of {limit:,} characters left, resets {when}"
    if left < min_left:
        return [f"{left:,} characters left, under the {min_left:,} floor; the allowance resets {when} "
                f"(a week's voice needs more: top up at elevenlabs.io or wait for the reset)"], line
    return [], line


def linkedin_problems(until: str, now: datetime, warn_days: int) -> list[str]:
    """The LinkedIn token's expiry (the LINKEDIN_TOKEN_UNTIL secret, written by scripts/connect.py): LinkedIn tokens
    last 60 days and cannot be refreshed, so say so `warn_days` ahead. No date saved: nothing to say."""
    if not until:
        return []
    try:
        left = (datetime.strptime(until[:10], "%Y-%m-%d").date() - now.date()).days
    except ValueError:
        return [f"The LINKEDIN_TOKEN_UNTIL secret is not a date ({until[:20]!r})"]
    if left > warn_days:
        return []
    say = f"expired on {until[:10]}" if left < 0 else f"expires {until[:10]} (in {left} days)"
    return [f"The LinkedIn sign-in {say}. Re-connect: Actions → connect → links, click LinkedIn on the Connect "
            f"accounts issue, then connect → linkedin with the address"]


# The per-account "went quiet" lines from pipeline/ingestion/people_posts.quiet_problems: 60+ of them on a day the Mac
# task skipped buried the real alerts (2026-12-11), so the report shows one count line and folds the names.
QUIET_MARK = "the Mac task may be skipping it"
QUIET_COUNT = "People posts: {n} followed accounts went quiet (the Mac task may be skipping them; names folded below)"


def fold_quiet(problems: dict[str, list[str]]) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """(problems with each area's quiet-account lines replaced by one count line, the folded lines per area)."""
    out, folded = {}, {}
    for area, items in problems.items():
        quiet = [p for p in items if QUIET_MARK in p]
        out[area] = [p for p in items if QUIET_MARK not in p] + ([QUIET_COUNT.format(n=len(quiet))] if quiet else [])
        if quiet:
            folded[area] = quiet
    return out, folded


def scheduled_workflows(folder: Path) -> dict[str, str]:
    """Workflow name → file name, for every workflow that runs on a schedule."""
    import yaml
    out = {}
    for f in sorted(folder.glob("*.yml")):
        doc = yaml.safe_load(f.read_text(encoding="utf-8"))
        on = doc.get(True, doc.get("on", {}))                                   # PyYAML reads the key `on` as True
        if isinstance(on, dict) and "schedule" in on:
            out[doc["name"]] = f.name
    return out


def _lines(report: str) -> dict[str, str]:
    out = {}
    for line in report.splitlines():
        if line.startswith("- ") and ":" in line:
            label, _, text = line[2:].partition(":")
            out[label.strip()] = text.strip()
    return out


def identities(report: str) -> dict[str, list[str]]:
    """Who each connection reaches (the bold names in scripts/connect.py's report), per connection."""
    return {label: _BOLD.findall(text) for label, text in _lines(report).items() if _BOLD.search(text)}


def connection_problems(report: str, baseline: dict[str, list[str]]) -> list[str]:
    """A refused or unusable sign-in, a connection reaching a different account than last time, or one now gone."""
    out, lines, now = [], _lines(report), identities(report)
    for label, text in lines.items():
        if any(b in text for b in _BROKEN):
            out.append(f"{label}: {text}")
        elif label in baseline and label in now and now[label] != baseline[label]:
            out.append(f"{label}: now reaches {', '.join(now[label])}, was {', '.join(baseline[label])}")
        elif label in baseline and label not in now:
            out.append(f"{label}: no longer connected (was {', '.join(baseline[label])})")
    out += [f"{label}: missing from the check (was {', '.join(was)})" for label, was in baseline.items() if label not in lines]
    return out


def report(problems: dict[str, list[str]], folded: dict[str, list[str]] | None = None) -> str:
    """The issue body: one section per area with problems; `folded` lines go in a closed <details> under their area."""
    parts = []
    for area, items in problems.items():
        if not items:
            continue
        part = f"### {area}\n" + "\n".join(f"- {p}" for p in items)
        if (folded or {}).get(area):
            part += (f"\n\n<details><summary>{len(folded[area])} quiet accounts</summary>\n\n"   # type: ignore[index]
                     + "\n".join(f"- {p}" for p in folded[area]) + "\n\n</details>")           # type: ignore[index]
        parts.append(part)
    return "\n\n".join(parts) + "\n" if parts else ("All clear: connections, posting queue, news watch, scheduled "
                                                     "jobs, the HeyGen wallet, ElevenLabs and the LinkedIn sign-in.\n")


# The daily issues that go stale on their own (2026-12-11): scripts/inbox.py opens "Inbox: <Fri 11 Dec>" every morning
# and scripts/channel.py status_kit opens "WhatsApp kit: <title>" for each video that goes public. Both are read the
# day they open; only these, opened by the pipeline's bot, are ever closed by health.py tidy.
DAILY_TITLES = re.compile(r"^(Inbox: (Mon|Tue|Wed|Thu|Fri|Sat|Sun) \d{2} (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)"
                          r"|WhatsApp kit: \S.*)$")
BOT = "github-actions[bot]"


def stale_daily_issues(issues: list[dict[str, Any]], now: datetime, days: float = 3) -> list[int]:
    """Numbers of the open Inbox and WhatsApp-kit issues (GitHub REST issue objects) older than `days`, opened by
    the bot. Pull requests, other titles and anything a person opened are never returned."""
    out = []
    for i in issues:
        if "pull_request" in i or i.get("state", "open") != "open":
            continue
        if (i.get("user") or {}).get("login") != BOT or not DAILY_TITLES.match(str(i.get("title") or "")):
            continue
        try:
            if _when(i["created_at"]) < now - timedelta(days=days):
                out.append(int(i["number"]))
        except (KeyError, TypeError, ValueError):
            continue
    return out
