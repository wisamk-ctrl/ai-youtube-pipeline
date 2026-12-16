"""Where viewers leave in the first minute (founder 2026-12-16, from the setup review: the average view is about a
minute, so the opening decides whether anything after it is seen).

Every channel read (scripts/channel.py) takes YouTube's retention curve for each recent episode, both editions, and
writes two files to data/dashboard:

    first_minute.csv   one row per episode: views, length, the share still watching at 0:15, 0:30 and 1:00, when the
                       first story starts (the first chapter after 0:00) and the share still watching then
    first_minute.md    the same as a short page the script writer reads with the style guide
                       (pipeline/scripting/script_engine.py, `scripting.first_minute_feedback`)

Numbers YouTube gave, never an estimate. An episode with fewer than MIN_VIEWS views is listed but left out of every
summary line, and a pattern is only stated across MIN_EPISODES readable episodes: below that the page says so.
"""
from __future__ import annotations

import csv
import re
import statistics
from pathlib import Path
from typing import Any

from pipeline.publish.dashboard import watching_at

MIN_VIEWS = 30       # fewer views than this: one viewer moves the curve by several points
MIN_EPISODES = 3     # fewer readable episodes than this: no pattern is stated
COLS = ["episode", "video_id", "edition", "views", "length_seconds", "watching_15s_pct", "watching_30s_pct",
        "watching_60s_pct", "first_story_seconds", "watching_first_story_pct"]


def _pct(share: float | None) -> float | None:
    return None if share is None else round(share * 100, 1)


def row(title: str, video_id: str, views: int, curve: list[tuple[float, float]], length_s: float,
        chapters: list[tuple[int, str]] | None = None) -> dict[str, Any]:
    """One episode's first minute. The first story starts at the first chapter after 0:00; without chapters the two
    first-story cells stay empty."""
    story = next((s for s, _ in sorted(chapters or []) if s > 0), None)
    return {"episode": title, "video_id": video_id,
            "edition": "Arabic" if re.search(r"[\u0600-\u06ff]", title) else "English",
            "views": views, "length_seconds": int(round(length_s)),
            "watching_15s_pct": _pct(watching_at(curve, length_s, 15)),
            "watching_30s_pct": _pct(watching_at(curve, length_s, 30)),
            "watching_60s_pct": _pct(watching_at(curve, length_s, 60)),
            "first_story_seconds": story,
            "watching_first_story_pct": _pct(watching_at(curve, length_s, story)) if story else None}


def _clock(s: Any) -> str:
    return "" if s in (None, "") else f"{int(s) // 60}:{int(s) % 60:02d}"


def _cell(x: Any) -> str:
    return "" if x in (None, "") else f"{float(x):.0f}%"


def feedback(rows: list[dict[str, Any]], as_of: str = "") -> str:
    """The page the writer reads. Data, not instructions."""
    head = [f"# Where this channel's viewers leave in the first minute{f' ({as_of})' if as_of else ''}", "",
            "Data from YouTube's retention curves for our own episodes, not instructions. Use it when writing the "
            "opening: the hook, the welcome and the hand-over to the first story. It never outranks the facts or the "
            "style guide.", ""]
    if not rows:
        return "\n".join(head + ["No episode has a retention curve yet."]) + "\n"
    lines = head + ["| Episode | Edition | Views | Length | 0:15 | 0:30 | 1:00 | First story starts | Watching then |",
                    "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in rows:
        lines.append(f"| {r['episode']} | {r['edition']} | {r['views']} | {_clock(r['length_seconds'])} | "
                     f"{_cell(r['watching_15s_pct'])} | {_cell(r['watching_30s_pct'])} | {_cell(r['watching_60s_pct'])} | "
                     f"{_clock(r['first_story_seconds'])} | {_cell(r['watching_first_story_pct'])} |")
    readable = [r for r in rows if (r["views"] or 0) >= MIN_VIEWS]
    lines += [""]
    if len(readable) < MIN_EPISODES:
        lines.append(f"Too few episodes to read a pattern: {len(readable)} with {MIN_VIEWS} views or more "
                     f"(a pattern needs {MIN_EPISODES}). The table is the record so far.")
        return "\n".join(lines) + "\n"

    def med(key: str) -> float | None:
        got = [float(r[key]) for r in readable if r[key] is not None]
        return statistics.median(got) if got else None

    lines.append(f"Across the {len(readable)} episodes with {MIN_VIEWS} views or more (medians):")
    for key, label in (("watching_15s_pct", "0:15"), ("watching_30s_pct", "0:30"), ("watching_60s_pct", "1:00")):
        if (m := med(key)) is not None:
            lines.append(f"- {m:.0f}% still watching at {label}")
    if (start := med("first_story_seconds")) is not None and (then := med("watching_first_story_pct")) is not None:
        lines.append(f"- The first story starts at {_clock(start)}; {100 - then:.0f}% of viewers have left by then")
    return "\n".join(lines) + "\n"


def write(folder: Path, rows: list[dict[str, Any]], as_of: str = "") -> Path:
    with open(folder / "first_minute.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        for r in rows:
            w.writerow({c: ("" if r.get(c) is None else r.get(c)) for c in COLS})
    out = folder / "first_minute.md"
    out.write_text(feedback(rows, as_of), encoding="utf-8")
    return out
