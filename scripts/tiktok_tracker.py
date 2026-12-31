"""The TikTok test tracker (TikTok review 2026-12-14, founder 2026-12-15): data/tiktok_tests.csv, one row per TikTok post
from the tests' start. This script adds a row for every clip the queue shows posted on TikTok and lists the rows due
their 72-hour read. TikTok's API cannot read view counts, so the numbers are read in TikTok Studio (Chrome) and
written into the row by hand or by the read task; nothing here computes or guesses a figure.

    python scripts/tiktok_tracker.py                     # sync, then print the rows due a read
    python scripts/tiktok_tracker.py --record reading.json   # {video_id: Studio analytics page text}: fill those rows

The reading holds each video's TikTok Studio analytics page text exactly as read (document.body.innerText); the
numbers are taken from it here, in code, never by the reader.
"""
from __future__ import annotations

import csv
import re
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CSV = ROOT / "data" / "tiktok_tests.csv"
QUEUE = ROOT / "data" / "social_queue.json"
START = "2026-12-16"
COLUMNS = ["posted_at", "id", "video_id", "lang", "variant", "topic", "title", "read_at", "views", "avg_watch_s",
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
                    "video_id": str(tt.get("url") or "").rstrip("/").split("/")[-1].split("?")[0],
                    "variant": e.get("tiktok_variant") or e.get("variant", "A"), "topic": topic_of(e, social_cfg), "title": e.get("title", "")})
    return sorted(out, key=lambda r: r["posted_at"])


def due_for_read(rows: list[dict], now: datetime) -> list[dict]:
    """Rows posted at least 72 hours ago with no read yet."""
    return [r for r in rows if not r.get("read_at")
            and now - datetime.fromisoformat(r["posted_at"].replace("Z", "+00:00")) >= READ_AFTER]


LABELS = {"views": r"Video views\s+([\d,.]+[KM]?)", "avg_watch_s": r"Average watch time\s+([\d.]+)s",
          "watched_to_end_pct": r"Watched full video\s+([\d.]+)%", "follows": r"New followers\s+([\d,]+)"}


def _n(x: str) -> str:
    """'1,085' -> '1085', '1.2K' -> '1200': the page's own figure, without separators."""
    x = x.replace(",", "")
    mult = {"K": 1000, "M": 1000000}.get(x[-1:], 1)
    return str(round(float(x.rstrip("KM")) * mult)) if mult > 1 else x


def parse_studio(text: str) -> dict[str, str]:
    """A TikTok Studio analytics page (Overview tab) as text -> its figures. The row after "Posted on <date>" is
    views, likes, comments, shares, saves (the page's icon row). Empty when the page is not an analytics page."""
    text = re.sub(r"\s+", " ", text)
    out = {}
    for k, pat in LABELS.items():
        m = re.search(pat, text)
        if m:
            out[k] = _n(m.group(1))
    m = re.search(r"Posted on \d{1,2}/\d{1,2}/\d{4} ([\d,.]+[KM]?) ([\d,.]+[KM]?) ([\d,.]+[KM]?) ([\d,.]+[KM]?)", text)
    if m and "views" in out:
        out.update(likes=_n(m.group(2)), comments=_n(m.group(3)), shares=_n(m.group(4)))
    # the overview's own labelled figures, when the icon row is not in the text (TinyFish read, 2026-12-22)
    for k, label in (("likes", "Likes"), ("comments", "Comments"), ("shares", "Shares")):
        lm = re.search(rf"\b{label} ([\d,.]+[KM]?)\b", text)
        if lm and k not in out:
            out[k] = _n(lm.group(1))
    return out if "views" in out else {}


def record(rows: list[dict], reading: dict[str, str], now: datetime) -> list[dict]:
    """Fill each unread row whose video_id has a page in `reading`; a page that does not parse leaves the row."""
    for r in rows:
        got = parse_studio(reading.get(r.get("video_id", ""), "")) if not r.get("read_at") else {}
        if got:
            r.update(got, read_at=f"{now:%Y-%m-%dT%H:%M:%SZ}")
    return rows


def main() -> None:
    import yaml
    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    queue = json.loads(QUEUE.read_text(encoding="utf-8")) if QUEUE.exists() else []
    rows = list(csv.DictReader(CSV.open(encoding="utf-8"))) if CSV.exists() else []
    rows = sync(queue, rows, START, cfg.get("social", {}))
    if len(sys.argv) == 3 and sys.argv[1] == "--record":
        reading = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        before = sum(1 for r in rows if r.get("read_at"))
        rows = record(rows, reading, datetime.now(timezone.utc))
        print(f"recorded {sum(1 for r in rows if r.get('read_at')) - before} of {len(reading)} pages")
    with CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    for r in due_for_read(rows, datetime.now(timezone.utc)):
        print(f"read due: {r['video_id']} {r['id']} ({r['variant']}, posted {r['posted_at']})")


if __name__ == "__main__":
    main()
