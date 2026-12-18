"""The channel's visible subscribers, kept in a PRIVATE repo (founder 2026-12-18): who is new and who is probably gone.

YouTube lists only the subscribers who keep their subscriptions public, and never says who left. So this keeps a
snapshot and compares: a new name subscribed; a name missing for a full day is "probably left" (it may also have
switched to private or closed the account). The counts on the public dashboard stay the truth for totals.

Names never go into this (public) repo. Usage: python scripts/subscribers.py <folder of the private repo>
Writes subscribers.json (the record), subscribers.csv (everyone ever seen) and changes.csv (one line per change)."""
from __future__ import annotations

import csv
import json
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))

API = "https://www.googleapis.com/youtube/v3/subscriptions"


def fetch(tok: str) -> dict[str, str]:
    """{channel id: name} of the visible subscribers. Raises on any failed page, so a bad answer never reads as
    'everyone left'."""
    out: dict[str, str] = {}
    page = ""
    for _ in range(200):   # 50 a page: far above this channel's size
        params: dict[str, Any] = {"part": "subscriberSnippet", "mySubscribers": "true", "maxResults": 50}
        if page:
            params["pageToken"] = page
        r = requests.get(API, params=params, headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        r.raise_for_status()
        j = r.json()
        for it in j.get("items", []):
            s = it.get("subscriberSnippet") or {}
            if s.get("channelId"):
                out[s["channelId"]] = str(s.get("title") or "")
        page = j.get("nextPageToken") or ""
        if not page:
            break
    return out


def update(record: dict[str, dict[str, str]], seen: dict[str, str], today: str) -> list[dict[str, str]]:
    """Bring the record up to date with today's list and return the changes. The first snapshot is a baseline:
    its names are 'already subscribed', not new."""
    first = not record
    gone_before = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
    changes: list[dict[str, str]] = []
    for cid, name in seen.items():
        r = record.get(cid)
        if r is None:
            record[cid] = {"name": name, "first_seen": today, "last_seen": today, "status": "subscribed",
                           "note": "in the first snapshot" if first else ""}
            if not first:
                changes.append({"date": today, "change": "subscribed", "name": name, "channel": cid})
            continue
        if r.get("status") != "subscribed":
            changes.append({"date": today, "change": "came back", "name": name, "channel": cid})
        r.update(name=name or r.get("name", ""), last_seen=today, status="subscribed")
        r.pop("gone_since", None)
    for cid, r in record.items():
        if cid not in seen and r.get("status") == "subscribed" and r.get("last_seen", "") < gone_before:
            r.update(status="probably left", gone_since=today)
            changes.append({"date": today, "change": "probably left", "name": r.get("name", ""), "channel": cid})
    return changes


def write(folder: Path, record: dict[str, dict[str, str]], changes: list[dict[str, str]]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "subscribers.json").write_text(json.dumps(record, indent=1, ensure_ascii=False, sort_keys=True),
                                             encoding="utf-8")
    with open(folder / "subscribers.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["name", "channel", "status", "first_seen", "last_seen", "gone_since", "note"])
        for cid, r in sorted(record.items(), key=lambda x: (x[1].get("status") != "probably left",
                                                            x[1].get("first_seen", ""), x[1].get("name", "")),
                             reverse=True):
            w.writerow([r.get("name", ""), f"https://www.youtube.com/channel/{cid}", r.get("status", ""),
                        r.get("first_seen", ""), r.get("last_seen", ""), r.get("gone_since", ""), r.get("note", "")])
    log = folder / "changes.csv"
    new = not log.exists()
    with open(log, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["date", "change", "name", "channel"])
        for c in changes:
            w.writerow([c["date"], c["change"], c["name"], f"https://www.youtube.com/channel/{c['channel']}"])


def main() -> None:
    import channel   # the same YouTube sign-in as the channel report
    folder = Path(sys.argv[1])
    f = folder / "subscribers.json"
    record = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    seen = fetch(channel.token())
    changes = update(record, seen, channel.NOW.strftime("%Y-%m-%d"))
    write(folder, record, changes)
    print(f"visible subscribers: {len(seen)}; changes: {len(changes)}")   # counts only: no names in a public log


if __name__ == "__main__":
    main()
