"""Reach on the platforms whose APIs refuse view counts to our apps (TikTok, Instagram, Facebook, LinkedIn).

The numbers are read once a week from the founder's own signed-in pages by a local scheduled task and handed
to `scripts/reach.py` as text, exactly as the pages print them. Everything numeric is worked out here, in code:
parsing, matching a reading to its Short, totals and medians. A platform that gave nothing (signed out, page
changed) keeps its last numbers and is named, so a failed read never looks like a week with no views."""

import csv
import re
import statistics
from pathlib import Path
from typing import Any

# key → (name on the dashboard, what the platform counts). LinkedIn counts feed impressions, not video plays.
PLATFORMS = {"tiktok": ("TikTok", "views"), "instagram": ("Instagram", "plays"),
             "facebook": ("Facebook", "plays"), "linkedin": ("LinkedIn", "impressions")}
COLS = ["read_at", "platform", "metric", "value", "title", "date", "url", "id"]
HISTORY_COLS = ["read_at", "platform", "metric", "posts", "total", "median", "best", "at_100_plus"]
_NUM = re.compile(r"^\s*([\d.,]+)\s*([KkMm]?)\s*$")


def number(text: Any) -> int | None:
    """A count as a page prints it ("19", "1,017", "1.2K", "3M") → an integer; None when it is not a count."""
    m = _NUM.match(str(text)) if text is not None else None
    if not m:
        return None
    digits, unit = m.group(1), m.group(2).lower()
    try:
        n = float(digits.replace(",", "")) if not unit else float(digits.replace(",", "."))
    except ValueError:
        return None
    return int(round(n * {"": 1, "k": 1_000, "m": 1_000_000}[unit]))


def parse(key: str, text: Any) -> list[dict]:
    """The browser scripts' compact text → readings. TikTok, Instagram, Facebook: `id|value` pairs separated
    by whitespace, or one `id|value|title` per line (TikTok, whose hand-posted videos are not in the queue). LinkedIn: one `value|text before the count` per line. Anything else on the page's answer
    (a "24 rows:" prefix, blank lines) is dropped; a list is taken as already parsed."""
    if isinstance(text, list):
        return text
    if key == "linkedin":
        pairs = (ln.split("|", 1) for ln in str(text or "").splitlines() if "|" in ln)
        return [{"value": v.strip(), "context": c.strip()} for v, c in pairs]
    out: list[dict] = []
    for line in str(text or "").splitlines():
        parts = line.split("|", 2)
        if len(parts) == 3 and not any(" " in x.strip() for x in parts[:2]):   # id|value|title, one per line
            i, v, t = line.split("|", 2)
            out.append({"id": i.strip(), "value": v.strip(), "title": t.strip()})
        else:
            out += [{"id": i, "value": v} for i, v in (tok.split("|", 1) for tok in line.split() if "|" in tok)]
    return out


def _linkedin_title(context: str) -> str:
    """The video's title as LinkedIn prints it after the post text ("… more <title> <reaction counts>")."""
    tail = context.rsplit("… more", 1)[-1] if "… more" in context else ""
    return re.sub(r"(\s+\d+)+\s*$", "", tail).strip()[:80]


def _entry(key: str, reading: dict, queue: list[dict]) -> dict | None:
    """The queued Short a reading belongs to: by the platform's id, or for LinkedIn (no id on its page) by the
    longest Short title found in the post's text."""
    if key == "linkedin":
        text = str(reading.get("context") or "")
        hits = [e for e in queue if e.get("title") and e["title"] in text]
        return max(hits, key=lambda e: len(e["title"]), default=None)
    rid = str(reading.get("id") or "")
    if not rid:
        return None
    for e in queue:
        post = (e.get("posts") or {}).get(key) or {}
        if rid in (str(post.get("video_id") or ""), str(post.get("media_id") or "")) or (
                rid in str(post.get("url") or "").split("?")[0].rstrip("/").split("/")):
            return e
    return None


def rows(read: dict[str, list[dict]], queue: list[dict], read_at: str) -> list[dict[str, Any]]:
    """One row per post that printed a count."""
    out = []
    for key, readings in read.items():
        if key not in PLATFORMS:
            raise ValueError(f"unknown platform {key!r}: expected one of {', '.join(PLATFORMS)}")
        name, metric = PLATFORMS[key]
        for r in parse(key, readings):
            value = number(r.get("value"))
            if value is None:
                continue
            e = _entry(key, r, queue)
            post = ((e or {}).get("posts") or {}).get(key) or {}
            out.append({"read_at": read_at, "platform": name, "metric": metric, "value": value,
                        "title": (e or {}).get("title") or str(r.get("title") or "")[:80]
                        or (_linkedin_title(str(r.get("context") or "")) if key == "linkedin" else ""),
                        "date": str((e or {}).get("due") or "")[:10],
                        "url": post.get("url") or str(r.get("url") or ""), "id": str(r.get("id") or "")})
    return out


def totals(latest: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for name, metric in PLATFORMS.values():
        vals = [int(r["value"]) for r in latest if r["platform"] == name]
        if not vals:
            continue
        med = statistics.median(vals)
        out.append({"platform": name, "metric": metric, "posts": len(vals), "total": sum(vals),
                    "median": int(med) if med == int(med) else med, "best": max(vals),
                    "at_100_plus": sum(v >= 100 for v in vals)})
    return out


def missing(read: dict[str, list[dict]]) -> list[str]:
    """Platforms whose page gave no count at all: the read failed there (signed out, layout changed)."""
    return [k for k in PLATFORMS if not any(number(r.get("value")) is not None for r in parse(k, read.get(k)))]


def record(store: dict, read: dict[str, list[dict]], queue: list[dict], read_at: str) -> dict:
    """The store after this read: `latest` (rows per post; a platform that gave nothing keeps its old rows)
    and `history` (one entry per read day, with totals only for the platforms actually read that day)."""
    new = rows(read, queue, read_at)
    got = {r["platform"] for r in new}
    latest = [r for r in store.get("latest", []) if r["platform"] not in got] + new
    history = [h for h in store.get("history", []) if h.get("read_at") != read_at]
    history.append({"read_at": read_at, "totals": totals(new)})
    return {"latest": latest, "history": sorted(history, key=lambda h: h["read_at"])}


def write_files(out: Path, store: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    order = {name: i for i, (name, _) in enumerate(PLATFORMS.values())}
    latest = sorted(store.get("latest", []), key=lambda r: (order[r["platform"]], -int(r["value"])))
    with open(out / "reach.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows({c: r.get(c, "") for c in COLS} for r in latest)
    with open(out / "reach_history.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=HISTORY_COLS)
        w.writeheader()
        for h in store.get("history", []):
            w.writerows({"read_at": h["read_at"], **t} for t in h["totals"])
