"""What viewers watched: evidence for the Short writer, computed in code.

The Short writer chose titles and openings from a rule of thumb written on 2026-11-19 ("name first: 'Jensen
Huang Leaves NVIDIA' drew 7x the views"). Since 2026-11-28 the weekly reach read (data/dashboard/reach.csv) holds
real numbers per Short on the platform where the reach is (TikTok: 2,835 views against YouTube's 381). This
module turns them into a short block the writer sees: the Shorts watched most and least, with their counts.

All ranking and arithmetic is here. The writer is told it is a small sample and a hint about titles and
openings only. A Short posted too recently to judge, or one the pipeline cannot date, is left out; with too few
posts there is no evidence at all, which is better than a pattern read from five numbers.
"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REACH = ROOT / "data" / "dashboard" / "reach.csv"
PLATFORM = "TikTok"       # where the Shorts are watched (2026-11-28 read)


def evidence(path: Path | None = None, top: int = 4, min_days: int = 2, min_posts: int = 8) -> str:
    path = path or REACH
    if not path.exists():
        return ""
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("platform") != PLATFORM or not r.get("date") or not r.get("title"):
                continue
            try:
                age = (datetime.strptime(r["read_at"][:10], "%Y-%m-%d") - datetime.strptime(r["date"][:10], "%Y-%m-%d")).days
                rows.append((int(r["value"]), r["title"].strip(), age, r.get("metric") or "views"))
            except ValueError:
                continue
    rows = sorted((r for r in rows if r[2] >= min_days), key=lambda r: -r[0])
    if len(rows) < min_posts:
        return ""
    top = min(top, len(rows) // 2)
    line = lambda r: f"- {r[1]}: {r[0]} {r[3]}"  # noqa: E731
    return "\n".join(
        [f"Our own Shorts on {PLATFORM}, where most of our viewers are ({len(rows)} Shorts at least {min_days} days old).",
         "Watched most:"] + [line(r) for r in rows[:top]]
        + ["Watched least:"] + [line(r) for r in rows[-top:]]
        + ["This is a small sample: a hint for the title and the opening line, never a reason to change a fact, "
           "to exaggerate, or to pick a story."])
