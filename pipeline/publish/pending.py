"""Which queue records still need a look, without importing anything outside the standard library: the hourly
posting job (scripts/social_due.py) asks this before it installs anything.

A post handed to Buffer that Buffer had not finished sending when the run stopped waiting (2026-12-11: TikTok,
post 6b1baaaa04d05f6a73799beb, still "sending" after 900 s) is recorded as `unconfirmed` with Buffer's post id in
`ref`. It is never sent again on a guess: each posting run reads that id's state (social.confirm_pending) and
writes the link, or the failure, into the record."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

FMT = "%Y-%m-%dT%H:%M:%SZ"
LOOKUP_HOURS = 168     # a week; after this a post Buffer never finished is left for a person: health.queue_problems says so


def via(r: dict[str, Any]) -> str:
    """The service that holds an unconfirmed post. Records written before 2026-12-11 carry no `via`; their error
    text starts with the service's name."""
    return str(r.get("via") or ("buffer" if str(r.get("error", "")).startswith("Buffer ") else ""))


def lookup_due(r: dict[str, Any], now: datetime) -> bool:
    """An unconfirmed post whose state can still be read: it has the service's post id and is recent."""
    if r.get("status") != "unconfirmed" or not r.get("ref") or via(r) != "buffer":
        return False
    try:
        at = datetime.strptime(str(r.get("at", "")), FMT).replace(tzinfo=timezone.utc)
    except ValueError:
        return True
    return now - at <= timedelta(hours=LOOKUP_HOURS)


def anything_to_do(queue: list[dict[str, Any]], now: datetime) -> bool:
    """The hourly posting run has work: an approved entry whose time has come with a platform still to send, or a
    post whose state at Buffer is still to be read."""
    stamp = now.strftime(FMT)
    for e in queue:
        posts = e.get("posts", {}).values()
        if e.get("approved") and e["due"] <= stamp and any(
                r.get("status") not in ("posted", "skipped", "unconfirmed") for r in posts):
            return True
        if any(lookup_due(r, now) for r in posts):
            return True
    return False
