"""The news watch: a light collection every few hours, so a story that breaks on a Wednesday is kept
and the founder hears about the big ones the same day (W46-en: the Microsoft 365 outage of 12 November
was never collected; until then news was read once a week, on Saturday morning).

State lives in data/news_watch.json: every item seen in the last `keep_days`, with when it was first
seen and whether it was flagged. The weekly collection adds these items to its own, so a story that has
left the search results by Saturday still reaches the planner."""
from __future__ import annotations

import copy
import json
import logging
import math
import re
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from pipeline.models import NewsItem

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "data" / "news_watch.json"


def load(path: Path = STATE) -> dict[str, Any]:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"items": {}, "runs": []}


def save(state: dict[str, Any], path: Path = STATE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


def _norm(title: str) -> str:
    # Letters of any script (2026-12-03): with a-z only, every Arabic or Korean headline became an empty string, and
    # empty strings all read as the same story.
    return re.sub(r"[^\w ]+", " ", title.lower()).replace("_", " ").strip()


# Words that say nothing about which story a headline tells (2026-12-03).
_STOP = frozenset("""the and for with from into over after amid about than just its this that their your our will can how
why what who new first time says said now more out make makes making launch launches launched unveils announces announced
introduces introducing releases release offer bring brings help use using via through watch report news update partnership
partner partners expand expands extend extends deal deals invent reinvent week today years year stock stocks shares
market""".split())


def _words(title: str) -> frozenset[str]:
    return frozenset(w for w in _norm(title).split() if len(w) > 2 and w not in _STOP and not w.isdigit())


def _lcs(a: str, masks: dict[str, int], full: int) -> int:
    """Length of the longest common subsequence of `a` and the headline `masks` was built from (bit-parallel)."""
    s = full
    get = masks.get
    for c in a:
        u = s & get(c, 0)
        s = (s + u) | (s - u)               # carries only climb past the top bit, never back: masked once at the end
    return full.bit_length() - (s & full).bit_count()


class _Head:
    """A story's first headline, prepared once for every comparison against it (2026-12-11): difflib keeps its
    analysis of the second string between calls, and the character masks give the longest common subsequence."""
    __slots__ = ("text", "matcher", "masks", "full")

    def __init__(self, text: str):
        self.text = text
        self.matcher = SequenceMatcher(None, "", text)
        self.masks: dict[str, int] = {}
        for p, c in enumerate(text):
            self.masks[c] = self.masks.get(c, 0) | (1 << p)
        self.full = (1 << len(text)) - 1

    def alike(self, a: str, similarity: float) -> bool:
        """SequenceMatcher(None, a, head).ratio() >= similarity, exactly, but cheaper for headlines that are not.

        difflib's matching blocks run forward in both strings, so together they are a common subsequence and never
        longer than the longest one: 2*lcs/total bounds ratio() from above, and a pair under it is ruled out before
        the slow ratio(). Every pair over it still goes through ratio(), so the verdict is the same."""
        total = len(a) + len(self.text)
        if not total:
            return 1.0 >= similarity
        if 2.0 * min(len(a), len(self.text)) / total < similarity:     # real_quick_ratio, without building anything
            return False
        if 2.0 * _lcs(a, self.masks, self.full) / total < similarity:
            return False
        m = self.matcher
        m.set_seq1(a)
        return m.quick_ratio() >= similarity and m.ratio() >= similarity


def clusters(items: list[NewsItem], similarity: float = 0.6, word_score: float = 2.3) -> list[list[NewsItem]]:
    """Items that tell the same story, by headline: near-identical wording, or (2026-12-03) the same uncommon words.

    The AWS and Anthropic on-premises announcement of 2 December 2026 ran in more than ten outlets, each under its
    own wording, so no four headlines were alike and the story was never flagged. A headline now also joins a story
    when it shares at least three telling words with at least half of that story's headlines, published within 48
    hours, and those words are rare enough: each shared word counts log(n/df)/log(n), from 0 for a word every
    headline has to 1 for a word only one has, and the sum must reach `word_score` (0 switches this off). Measured
    on 29 Nov to 2 Dec 2026: 23 more stories flagged, the AWS one among them, against 97."""
    out: list[list[NewsItem]] = []
    ids = [i.id for i in items]                              # a hash each time it is read: read once
    norm = {k: _norm(i.title) for k, i in zip(ids, items)}
    words = {k: _words(i.title) for k, i in zip(ids, items)}
    n = len(items)
    df: dict[str, int] = {}
    for ws in words.values():
        for w in ws:
            df[w] = df.get(w, 0) + 1
    weight = {w: math.log(n / c) / math.log(n) for w, c in df.items()} if n > 1 else {}
    heads: dict[str, list[int]] = {}                         # word -> stories whose first headline has it
    seen: dict[str, list[tuple[NewsItem, str, int]]] = {}  # word -> (headline, its id, its story) for those placed so far
    first: list[_Head] = []                                  # each story's first headline, ready to compare
    for i, iid in zip(items, ids):
        home = None
        text = norm[iid]
        # Only stories whose first headline shares two words with this one are compared (one word for a headline of
        # three words or fewer): headlines that read 60 per cent alike share words, and comparing every pair took
        # minutes on a ten-day store.
        toks = set(text.split())
        share: dict[int, int] = {}
        for t in toks:
            for k in heads.get(t, ()):
                share[k] = share.get(k, 0) + 1
        need = 1 if len(toks) <= 3 else 2
        for k in sorted(k for k, c in share.items() if c >= need) if similarity > 0.5 else range(len(out)):
            if first[k].alike(text, similarity):
                home = k
                break
        mine = words[iid]
        if home is None and word_score and weight and len(mine) >= 3:
            near: dict[str, tuple[NewsItem, str, int]] = {}
            for w in mine:
                if weight[w] >= 0.35:                   # a common word alone never brings a candidate
                    for j, jid, k in seen.get(w, ()):
                        near[jid] = (j, jid, k)
            hits: dict[int, int] = {}
            for j, jid, k in near.values():
                shared = mine & words[jid]
                if (len(shared) >= 3 and abs((i.published - j.published).total_seconds()) < 48 * 3600
                        and sum(weight[w] for w in shared) >= word_score):
                    hits[k] = hits.get(k, 0) + 1
            home = next((k for k in sorted(hits) if hits[k] * 2 >= len(out[k])), None)
        if home is None:
            home = len(out)
            out.append([])
            first.append(_Head(text))
            for t in toks:
                heads.setdefault(t, []).append(home)
        out[home].append(i)
        for w in mine:
            seen.setdefault(w, []).append((i, iid, home))
    return out


def collect(cfg: dict[str, Any]) -> tuple[list[NewsItem], set[str]]:
    """(everything found, ids that came from the always-flag searches)."""
    from pipeline.ingestion import watch_sources
    from pipeline.ingestion.rss_ingest import fetch_all_feeds
    from pipeline.ingestion.watchlist import load_watchlist
    nw = cfg.get("news_watch", {})
    c = copy.deepcopy(cfg)
    c["ingestion"]["lookback_days"] = int(nw.get("lookback_days", 2))
    c["ingestion"].setdefault("watchlist", {}).setdefault("fetch_articles", {})["max_items"] = int(nw.get("article_fetches", 25))
    c["ingestion"]["watchlist"]["pause_seconds"] = float(nw.get("pause_seconds", 1.5))
    sites = c["ingestion"].get("google_news_sites") or []
    urgent_cfg = copy.deepcopy(c)
    # A `raw` search is flagged on sight (outages) unless it says `always_flag: false` (big deals: collected, then
    # flagged like any story, when several outlets carry it).
    on_sight = lambda s: bool(s.get("raw")) and s.get("always_flag", True)
    urgent_cfg["ingestion"]["google_news_sites"] = [s for s in sites if on_sight(s)]
    rest_cfg = copy.deepcopy(c)
    rest_cfg["ingestion"]["google_news_sites"] = [s for s in sites if not on_sight(s)]
    watch = load_watchlist()
    urgent = watch_sources.fetch_site_queries(urgent_cfg)
    found = list(urgent)
    for name, fetch in (("regional sites", lambda: watch_sources.fetch_site_queries(rest_cfg)),
                        ("watched names", lambda: watch_sources.fetch_google_news(watch, c)),
                        ("feeds", lambda: fetch_all_feeds(c)),
                        ("people", lambda: __import__("pipeline.ingestion.people_posts", fromlist=["x"]).fetch_people_posts(c))):
        try:
            found += fetch()
        except Exception as exc:  # noqa: BLE001 — one source failing must not lose the others
            log.warning("News watch: %s failed: %s", name, exc)
    for i in found:
        watch.tag(i)
    return found, {i.id for i in urgent}


def update(state: dict[str, Any], found: list[NewsItem], urgent: set[str], cfg: dict[str, Any],
           now: datetime) -> list[dict[str, Any]]:
    """Record what is new; return the stories to tell the founder about now: anything from an always-flag
    search, and any story at least `min_publishers` different outlets are carrying."""
    nw = cfg.get("news_watch", {})
    known = state.setdefault("items", {})
    new = [i for i in found if i.id not in known]
    fresh = {i.id for i in new}
    for i in new:
        known[i.id] = {**i.to_dict(), "first_seen": now.isoformat(timespec="minutes"), "flagged": False}
    cutoff = now - timedelta(days=int(nw.get("keep_days", 10)))
    for k in [k for k, v in known.items() if datetime.fromisoformat(v["first_seen"]) < cutoff]:
        del known[k]
    recent = [NewsItem.from_dict({k: v for k, v in d.items() if k not in ("first_seen", "flagged")}) for d in known.values()]
    flagged: list[dict[str, Any]] = []
    need = int(nw.get("min_publishers", 4))
    for group in clusters(recent, word_score=float(nw.get("word_score", 2.3))):
        outlets = sorted({i.source for i in group})
        if any(known[i.id]["flagged"] for i in group):      # already told once: a story is announced one time
            for i in group:
                known[i.id]["flagged"] = True
            continue
        if not (len(outlets) >= need or any(i.id in urgent for i in group)):
            continue
        if not any(i.id in fresh for i in group):           # nothing new in it this run: a story the grouping rule
            for i in group:                                 # joined afterwards (2026-12-03) is old news, not announced
                known[i.id]["flagged"] = True
            continue
        lead = max(group, key=lambda i: len(i.summary))
        flagged.append({"title": lead.title, "url": lead.url, "outlets": outlets,
                        "region": next((i.region for i in group if i.region), ""),
                        "why": "outage search" if any(i.id in urgent for i in group) else f"{len(outlets)} outlets"})
        for i in group:
            known[i.id]["flagged"] = True
    state.setdefault("runs", []).append({"at": now.isoformat(timespec="minutes"), "found": len(found), "new": len(new),
                                         "flagged": len(flagged)})
    state["runs"] = state["runs"][-60:]
    return flagged


def digest(flagged: list[dict[str, Any]], now: datetime) -> str:
    lines = [f"**News watch, {now:%a %d %b %H:%M} UTC**", ""]
    for f in flagged:
        where = f" · {f['region']}" if f["region"] else ""
        lines.append(f"- [{f['title']}]({f['url']}) ({f['why']}{where}): {', '.join(f['outlets'][:6])}")
    lines += ["", "These are kept for this week's episode. Reply here if one should lead it or go out as a Short sooner."]
    return "\n".join(lines)


def flagged_ids(since: datetime, path: Path = STATE) -> set[str]:
    """Ids of the items in stories the watch flagged as big since `since`: each such story gets a seat in the weekly."""
    return {k for k, d in load(path).get("items", {}).items()
            if d.get("flagged") and NewsItem.from_dict({k2: v for k2, v in d.items()
                                                        if k2 not in ("first_seen", "flagged")}).published >= since}


def kept_items(since: datetime, path: Path = STATE) -> list[NewsItem]:
    """What the watch has kept since `since`, for the weekly collection."""
    out = []
    for d in load(path).get("items", {}).values():
        item = NewsItem.from_dict({k: v for k, v in d.items() if k not in ("first_seen", "flagged")})
        if item.published >= since:
            out.append(item)
    return out
