"""TikTok's public view counts, once a day (founder 2026-12-27): the show's own profile, through Firecrawl.

    python scripts/tiktok_views.py [--handle aithisweek] [--pages 3]

TikTok's API gives our app no view counts, so they were read from signed-in pages. This reads what anyone sees on the
public profile: 10 posts a page, 1 free credit a page. It refreshes the TikTok rows of data/reach.json and
data/dashboard/reach.csv and appends the day to data/dashboard/tiktok_daily.csv. Average watch time is not public:
that still comes from TikTok Studio (scripts/tiktok_tracker.py). The weekly browser read (scripts/reach.py) stays as
the backup and alone writes the weekly history. Exits 1 when nothing was read; the last numbers are kept."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import firecrawl  # noqa: E402
from pipeline.publish import reach  # noqa: E402

COLS = ["read_at", "id", "views", "likes", "comments", "shares", "title"]
GULF = timezone(timedelta(hours=4))


def read(handle: str, pages: int, call=firecrawl.tool) -> list[dict]:
    """The profile's newest posts with their counts; stops at a failed or last page."""
    out, cursor = {}, ""
    for _ in range(pages):
        data = call("scrapecreators", "tiktok/user-videos",
                    {"handle": handle, "sort_by": "latest", **({"max_cursor": cursor} if cursor else {})})
        for v in (data or {}).get("aweme_list") or []:
            s = v.get("statistics") or {}
            if v.get("aweme_id") and isinstance(s.get("play_count"), int):
                out[str(v["aweme_id"])] = {"id": str(v["aweme_id"]), "views": s["play_count"],
                                           "likes": s.get("digg_count", ""), "comments": s.get("comment_count", ""),
                                           "shares": s.get("share_count", ""),
                                           "title": " ".join(str(v.get("desc") or "").split())[:80]}
        cursor = str((data or {}).get("max_cursor") or "")
        if not data or not data.get("has_more") or not cursor:
            break
    return list(out.values())


def merge(store: dict, posts: list[dict], queue: list[dict], day: str, handle: str) -> dict:
    """`latest` with these posts' new counts; posts not read today keep their row, `history` is untouched."""
    new = reach.rows({"tiktok": [{"id": p["id"], "value": p["views"], "title": p["title"],
                                  "url": f"https://www.tiktok.com/@{handle}/video/{p['id']}"} for p in posts]}, queue, day)
    old = {r["id"]: r for r in store.get("latest", []) if r["platform"] == "TikTok"}
    for r in new:
        was = old.get(r["id"]) or {}
        r.update(title=was.get("title") or r["title"], date=r["date"] or was.get("date", ""))
    ids = {r["id"] for r in new}
    kept = [r for r in store.get("latest", []) if not (r["platform"] == "TikTok" and r["id"] in ids)]
    return {**store, "latest": kept + new, "history": store.get("history", [])}


def append_day(path: Path, posts: list[dict], day: str) -> None:
    """One row per post per day; a second run the same day replaces that day's rows."""
    rows = []
    if path.exists():
        with path.open(encoding="utf-8", newline="") as f:
            rows = [r for r in csv.DictReader(f) if r["read_at"] != day]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows + [{"read_at": day, **p} for p in posts])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--handle", default="aithisweek")
    ap.add_argument("--pages", type=int, default=3)
    a = ap.parse_args()
    posts = read(a.handle, a.pages)
    if not posts:
        print("NO NUMBERS from TikTok (no key, no credits left or the source changed); last numbers kept", file=sys.stderr)
        return 1
    day = datetime.now(GULF).strftime("%Y-%m-%d")
    store_path, queue_path = ROOT / "data" / "reach.json", ROOT / "data" / "social_queue.json"
    store = json.loads(store_path.read_text(encoding="utf-8")) if store_path.exists() else {}
    queue = json.loads(queue_path.read_text(encoding="utf-8")) if queue_path.exists() else []
    store = merge(store, posts, queue, day, a.handle)
    store_path.write_text(json.dumps(store, indent=1, ensure_ascii=False), encoding="utf-8")
    reach.write_files(ROOT / "data" / "dashboard", store)
    append_day(ROOT / "data" / "dashboard" / "tiktok_daily.csv", posts, day)
    print(f"TikTok: {len(posts)} posts read, {sum(p['views'] for p in posts):,} views")
    for p in posts:
        print(f"  {p['id']} {p['views']:>6} {p['title'][:60]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
