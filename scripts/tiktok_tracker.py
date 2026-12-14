"""The TikTok test tracker (TikTok review 2026-12-14, founder 2026-12-15): data/tiktok_tests.csv, one row per TikTok post
from the tests' start. This script adds a row for every clip the queue shows posted on TikTok and lists the rows due
their 72-hour read. TikTok's API cannot read view counts, so the numbers are read in TikTok Studio (Chrome) and
written into the row by hand or by the read task; nothing here computes or guesses a figure.

    python scripts/tiktok_tracker.py            # sync, then print the rows due a read
"""
from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CSV = ROOT / "data" / "tiktok_tests.csv"
QUEUE = ROOT / "data" / "social_queue.json"
START = "2026-12-16"
COLUMNS = ["posted_at", "id", "lang", "variant", "topic", "title", "read_at", "views", "avg_watch_s",
           "watched_to_end_pct", "likes", "comments", "shares", "follows", "note"]
READ_AFTER = timedelta(hours=72)


def sync(queue: list[dict], rows: list[dict], start: str, social_cfg: dict) -> list[dict]:
    """`rows` plus one new row for each TikTok post on or after `start` that has none."""
    from pipeline.publish.social import topic_of
    have = {r["id"] for r in rows}
    out = list(rows)
    for e in queue:
        tt = (e.get("posts") or {}).get("tiktok") or {}
        at = str(tt.get("at") or "")
        if tt.get("status") != "posted" or at[:10] < start or e["id"] in have:
            continue
        out.append({**{c: "" for c in COLUMNS}, "posted_at": at, "id": e["id"], "lang": e.get("lang", ""),
                    "variant": e.get("variant", "A"), "topic": topic_of(e, social_cfg), "title": e.get("title", "")})
    return sorted(out, key=lambda r: r["posted_at"])


def due_for_read(rows: list[dict], now: datetime) -> list[dict]:
    """Rows posted at least 72 hours ago with no read yet."""
    return [r for r in rows if not r.get("read_at")
            and now - datetime.fromisoformat(r["posted_at"].replace("Z", "+00:00")) >= READ_AFTER]


def main() -> None:
    import yaml
    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    queue = json.loads(QUEUE.read_text(encoding="utf-8")) if QUEUE.exists() else []
    rows = list(csv.DictReader(CSV.open(encoding="utf-8"))) if CSV.exists() else []
    rows = sync(queue, rows, START, cfg.get("social", {}))
    with CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    for r in due_for_read(rows, datetime.now(timezone.utc)):
        print(f"read due: {r['id']} ({r['variant']}, posted {r['posted_at']}): {r['title']}")


if __name__ == "__main__":
    main()
