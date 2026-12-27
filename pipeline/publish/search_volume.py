"""Google searches a month in the UAE and Saudi Arabia for the episode's terms (founder 2026-12-27).

YouTube publishes no search volume, so the keyword list only knew whether YouTube suggests a term. This adds Google's
own monthly figure per country (DataForSEO, through Firecrawl): a guide to demand, not YouTube searches. Google groups
close spellings, so two variants can carry the same figure.

A call costs the same for 1 term or 1,000 (38 credits), so a run sends all its unknown terms in one call per country.
Figures are kept in data/search_volume.json for `volume_days` and calls stop at `volume_calls_per_month`."""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from pipeline import firecrawl

STORE = Path(__file__).resolve().parents[2] / "data" / "search_volume.json"
LOCATIONS = {"AE": 2784, "SA": 2682}        # Google Ads location codes
NAMES = {"AE": "UAE", "SA": "Saudi Arabia"}
_OK = re.compile(r"^[\w\s&'.+-]+$")          # one refused character fails the whole call


def askable(term: str) -> bool:
    return bool(_OK.match(term)) and len(term) <= 80 and len(term.split()) <= 10


def load(path: Path = STORE) -> dict[str, Any]:
    store = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {"terms": store.get("terms", {}), "calls": store.get("calls", {})}


def lookup(terms: list[str], regions: list[str], cfg: dict[str, Any], now: datetime | None = None,
           path: Path = STORE, call=None) -> dict[str, dict[str, int | None]]:
    """term → {region: searches a month}. None: Google has no figure. A term or region that was not checked is absent."""
    call = call or firecrawl.tool
    now = now or datetime.now(timezone.utc)
    store, month = load(path), f"{now:%Y-%m}"
    old = f"{now - timedelta(days=int(cfg.get('volume_days', 30))):%Y-%m-%d}"
    cap = int(cfg.get("volume_calls_per_month", 0))
    asked = list(dict.fromkeys(t.lower() for t in terms if askable(t)))
    changed = False
    for g in [r for r in regions if r in LOCATIONS]:
        known = store["terms"].setdefault(g, {})
        todo = [t for t in asked if known.get(t, {}).get("read", "") <= old]
        if not todo or store["calls"].get(month, 0) >= cap or (call is firecrawl.tool and not firecrawl.available()):
            continue
        store["calls"][month] = store["calls"].get(month, 0) + 1     # counted even when it fails: it may be charged
        changed = True
        data = call("dataforseo", "keywords/search-volume", {"keywords": todo, "location_code": LOCATIONS[g]})
        task = ((data or {}).get("tasks") or [{}])[0]
        if task.get("status_code") != 20000:
            continue
        got = {str(r.get("keyword", "")).lower(): r.get("search_volume") for r in task.get("result") or []}
        for t in todo:
            if t in got:
                known[t] = {"volume": got[t], "read": f"{now:%Y-%m-%d}"}
    if changed:
        path.write_text(json.dumps(store, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return {t: per for t in terms
            if (per := {g: k[t.lower()]["volume"] for g, k in store["terms"].items()
                        if g in regions and k.get(t.lower(), {}).get("read", "") > old})}


def _n(v: int | None) -> str:
    return "no figure" if v is None else f"{v:,}"


def lines(terms: list[str], volumes: dict[str, dict[str, int | None]], title: str, regions: list[str]) -> list[str]:
    """The figures for one language's terms, most searched first, and what they say about the title."""
    regions = [g for g in regions if g in LOCATIONS]
    rows = [(t, volumes[t]) for t in terms if t in volumes]
    if not rows:
        return ["", "Google searches a month: not checked this run."]
    top = lambda per: max((v or 0) for v in per.values())  # noqa: E731
    rows.sort(key=lambda r: top(r[1]), reverse=True)
    out = ["", "Google searches a month (a guide to demand, not YouTube searches):", "",
           "| Term | " + " | ".join(NAMES[g] for g in regions) + " |", "|---|" + "---|" * len(regions)]
    out += [f"| {t} | " + " | ".join(_n(per[g]) if g in per else "not checked" for g in regions) + " |"
            for t, per in rows[:10]]
    inside = [(t, per) for t, per in rows if t.lower() in title.lower() and top(per)]
    best = rows[0]
    if title and top(best[1]) and (not inside or top(inside[0][1]) * 5 <= top(best[1])):
        have = f"its most searched term is «{inside[0][0]}» ({_n(top(inside[0][1]))})" if inside else \
            "it carries no term with a figure"
        out += ["", f"Title demand: {have}; «{best[0]}» draws {_n(top(best[1]))}. Use it only if the episode covers it."]
    return out
