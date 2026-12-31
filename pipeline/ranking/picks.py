"""The founder's own story candidates (founder 2026-12-31: "add the G42 deadline story to Sunday's candidates").

The ranking's list holds 20 stories chosen by score, and `/story` only moves a story that is on it. A story carried by
one or two outlets can miss the list, so data/ranking/picks.yaml names the ones the founder asked for:

    2026-W53:
      - title: the story in one line
        items:                      # its articles, best source first; `summary` holds the source's own text
          - {source: Semafor, url: "…", published: "2026-12-28T12:12:00+00:00", title: "…", summary: "…"}

A pick is only a candidate: the judge scores it, the gates apply, and the founder gives it a slot on the Ranking issue."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from pipeline.config import ROOT
from pipeline.models import NewsItem
from pipeline.ranking.cluster import _story, _story_id
from pipeline.ranking.rank import opts

PICKS = ROOT / "data" / "ranking" / "picks.yaml"


def load_picks(week: str, path: Path = PICKS) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get(week) or []


def add_picks(stories: list[dict[str, Any]], week: str, cfg: dict[str, Any], covered: list[str] | None = None,
              path: Path = PICKS) -> list[dict[str, Any]]:
    """The week's stories with the founder's picks on top of them. A pick whose article is already in a story joins
    that story, its own sources first, so nothing is listed twice."""
    o, out = opts(cfg), list(stories)
    for pick in load_picks(week, path):
        items = [NewsItem.from_dict({"source_type": "rss", **i}) for i in pick["items"]]
        ids = {i.id for i in items}
        home = next((s for s in out if ids & {i["id"] for i in s["items"]}), None)
        story = _story(items, set(), covered, o)
        if home:
            rest = [i for i in home["items"] if i["id"] not in ids]
            home["items"] = (story["items"] + rest)[:max(o["items_per_story"], len(story["items"]))]
            home["outlets"] = list(dict.fromkeys(story["outlets"] + home["outlets"]))
            home["outlet_count"] = len(home["outlets"])
            home["tiers"] = sorted({*home["tiers"], *story["tiers"]})
            home["verified"] = home["verified"] or story["verified"]
            story = home
        else:
            story["id"] = _story_id(story.pop("_items"), {s["id"] for s in out})
            out.append(story)
        story["title"], story["founder_pick"] = pick["title"], True
    return out
