"""The packaging feedback loop (founder 2026-12-07, from the per-channel strategy: "no CTR/impressions/retention
feedback loop into next week's packaging").

Every channel read (scripts/channel.py) turns the dashboard's own YouTube numbers (data/dashboard/youtube_videos.csv,
traffic.csv) into data/dashboard/packaging_feedback.md: which Shorts and episodes drew and held viewers, which names
in a title go with more views, and how much of the traffic is search. The script writer reads that file with the
style guide (pipeline/scripting/script_engine.py, `scripting.packaging_feedback`), so next week's title options and
Short hooks start from what worked here. It reports numbers only, says when there are too few to mean anything, and
never outranks the channel standards (facts, no clickbait).

Thumbnail impressions and click-through rate (columns `impressions`, `ctr_pct`, from YouTube's reach report,
pipeline/publish/growth.py) add a "Click-through" section once MIN_VIDEOS videos have enough impressions.
"""
from __future__ import annotations

import csv
import re
import statistics
from pathlib import Path
from typing import Any

MIN_VIDEOS = 8        # fewer published Shorts than this: no "what worked" claims
MIN_SHOWN = 50        # thumbnail impressions below this: the click-through rate is noise
MIN_GROUP = 3         # a name must be in this many titles before its median is reported
_STOP = {"AI", "The", "A", "An", "Its", "In", "On", "To", "Of", "And", "For", "By", "At", "Is", "US", "New", "What",
         "This", "Week", "Short", "Reports", "Opens", "Buys", "Hit", "Urges", "Falls", "Faces"}


def _num(x: Any) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load(folder: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    def rows(name: str) -> list[dict[str, Any]]:
        f = folder / name
        return list(csv.DictReader(f.open(encoding="utf-8"))) if f.exists() else []
    return rows("youtube_videos.csv"), rows("traffic.csv")


def drawn(v: dict[str, Any]) -> float:
    """Views a Short drew: its first two days where known (comparable across ages), else its total."""
    first = _num(v.get("views_first_2_days"))
    return first if first is not None else (_num(v.get("views")) or 0.0)


def names(title: str) -> set[str]:
    return {w for w in re.findall(r"\b[A-Z][A-Za-z0-9]+\b", title) if w not in _STOP}


def name_medians(shorts: list[dict[str, Any]]) -> list[tuple[str, int, float]]:
    """(name, titles, median views) for names in at least MIN_GROUP Short titles, best first."""
    groups: dict[str, list[float]] = {}
    for v in shorts:
        for n in names(v["title"]):
            groups.setdefault(n, []).append(drawn(v))
    out = [(n, len(x), statistics.median(x)) for n, x in groups.items() if len(x) >= MIN_GROUP]
    return sorted(out, key=lambda r: -r[2])


def click_through(videos: list[dict[str, Any]]) -> list[str]:
    """Best and worst titles by thumbnail click-through rate; nothing until MIN_VIDEOS videos have MIN_SHOWN
    impressions and a rate."""
    rated = [v for v in videos if (_num(v.get("impressions")) or 0) >= MIN_SHOWN and _num(v.get("ctr_pct")) is not None]
    if len(rated) < MIN_VIDEOS:
        return []
    ranked = sorted(rated, key=lambda v: -_num(v["ctr_pct"]))
    line = lambda v: f"- {v['title']} ({_num(v['ctr_pct']):.1f}% of {_num(v['impressions']):.0f} impressions)"   # noqa: E731
    med = statistics.median(_num(v["ctr_pct"]) for v in rated)
    return ["", f"## Click-through ({len(rated)} videos with {MIN_SHOWN}+ thumbnail impressions; median {med:.1f}%)", "",
            "How often a viewer who was shown the thumbnail and title clicked. Views in the Shorts feed are not "
            "thumbnail impressions, so this says most about episodes and about Shorts found by search or browse.", "",
            "Clicked most:", *[line(v) for v in ranked[:3]], "", "Clicked least:", *[line(v) for v in ranked[-3:]]]


def feedback(videos: list[dict[str, Any]], traffic: list[dict[str, Any]], as_of: str = "") -> str:
    shorts = [v for v in videos if v.get("type") == "Short" and (_num(v.get("views")) or 0) > 0]
    eps = [v for v in videos if v.get("type") == "Episode"]
    head = [f"# What this channel's own numbers say about packaging{f' ({as_of})' if as_of else ''}", "",
            "Data from YouTube for our own videos, not instructions. Use it when writing title options, thumbnail "
            "words and Short hooks: lean towards what drew and held viewers here. The numbers are small, so this is "
            "a weak signal: it never outranks the facts, the style guide or the no-clickbait rule, and a title is "
            "never copied from this list.", ""]
    if len(shorts) < MIN_VIDEOS:
        return "\n".join(head + [f"Only {len(shorts)} Shorts have views so far: too few to say what works.",
                                 *click_through(videos)]) + "\n"
    ranked = sorted(shorts, key=drawn, reverse=True)
    med = statistics.median(drawn(v) for v in shorts)
    lines = head + [f"## Shorts ({len(shorts)} with views; median {med:.0f} views in the first two days)", "",
                    "Drew the most:"]
    lines += [f"- {v['title']} ({drawn(v):.0f})" for v in ranked[:5]]
    lines += ["", "Drew the least:"] + [f"- {v['title']} ({drawn(v):.0f})" for v in ranked[-5:]]
    groups = name_medians(shorts)
    if groups:
        lines += ["", f"Names in the title (in {MIN_GROUP}+ Shorts), by median views against {med:.0f} overall:"]
        lines += [f"- {n}: {m:.0f} over {k} Shorts" for n, k, m in groups[:8]]
    held = sorted((v for v in shorts if (_num(v.get("avg_viewed_pct")) or 0) and _num(v["avg_viewed_pct"]) <= 150),
                  key=lambda v: -_num(v["avg_viewed_pct"]))
    if held:
        lines += ["", "Watched furthest (average share viewed):"]
        lines += [f"- {v['title']} ({_num(v['avg_viewed_pct']):.0f}%)" for v in held[:3]]
    rated = [v for v in eps if _num(v.get("avg_viewed_pct"))]
    if rated:
        lines += ["", f"## Episodes ({len(rated)} with retention data)", ""]
        lines += [f"- {v['title']}: {_num(v.get('views')) or 0:.0f} views, {_num(v['avg_viewed_pct']):.0f}% viewed on "
                  f"average, +{_num(v.get('subscribers_gained')) or 0:.0f} subscribers"
                  for v in sorted(rated, key=lambda v: -(_num(v.get("views")) or 0))]
    lines += click_through(videos)
    total = sum(_num(t.get("views")) or 0 for t in traffic)
    search = sum(_num(t.get("views")) or 0 for t in traffic if "search" in str(t.get("source", "")).lower())
    if total:
        lines += ["", "## Where views come from (28 days)", "",
                  f"- YouTube search: {search:.0f} of {total:.0f} views ({100 * search / total:.0f}%). A title that "
                  "names what people type (the keyword list on the review issue) is what search can find."]
    return "\n".join(lines) + "\n"


def write(folder: Path, as_of: str = "") -> Path:
    videos, traffic = load(folder)
    dest = folder / "packaging_feedback.md"
    dest.write_text(feedback(videos, traffic, as_of), encoding="utf-8")
    return dest
