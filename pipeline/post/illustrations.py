"""Brand-coloured vector illustrations from Recraft (founder 2026-12-18: "start using Recraft").

A script line can ask for `[Visual: illustration <what to draw>]`: a flat vector drawing of a concept the line explains
(a model checked by an outside tester, data staying inside a border, a chain of agents passing work along). It fills
the gap between a card and footage when no on-topic clip exists, and stays on-topic by construction (founder
2026-12-01: every visual relates to what is being said).

* Recraft V4.1 Vector (`recraftv4_1_vector`, $0.08 an image, SVG), 16:9, in the theme's own colours (`controls`).
* Never text, logos, real people or real places: Arabic text does not survive image models, and a drawn likeness of a
  real person or brand misleads. The prompt forbids them; the director is told the same.
* Every drawing is cached by its request (media cache, kept across runs), so a re-render or the 4K final pays nothing.
* A per-episode cap (`visuals.illustrations.max_per_episode`) bounds the spend; test runs (NO_SPEND) buy nothing.

API reference: https://www.recraft.ai/docs/api-reference/endpoints (checked 2026-12-18).
"""
from __future__ import annotations

import hashlib
import html
import json
import logging
import os
from pathlib import Path
from typing import Any

import requests

from pipeline.spend import guard

log = logging.getLogger(__name__)

API = "https://external.api.recraft.ai/v1/images/generations/vector"   # the server refuses a raster model here
MODEL = "recraftv4_1_vector"
PRICE_USD = 0.08                                                         # per image, recraft.ai pricing 2026-12-18
TOKEN_ENV = "RECRAFT_API_TOKEN"

RULES = ("Flat vector illustration for a premium technology explainer. Simple geometric shapes, clean lines, "
         "one clear subject, generous empty space, calm and modern. No text, no letters, no numbers, no logos, "
         "no brand marks, no flags, no real people, no faces, no real buildings or landmarks.")


def token() -> str:
    return os.environ.get(TOKEN_ENV, "").strip()


def _rgb(colour: str) -> list[int] | None:
    c = colour.strip().lstrip("#")
    if len(c) == 6 and all(ch in "0123456789abcdefABCDEF" for ch in c):
        return [int(c[i:i + 2], 16) for i in (0, 2, 4)]
    return None


def palette(theme) -> dict[str, Any]:
    """The theme's ground as the background, its accent and two text tones as the preferred colours."""
    colours = [x for x in (_rgb(theme.accent), _rgb(theme.soft), _rgb(theme.quiet), _rgb(theme.panel)) if x]
    out: dict[str, Any] = {"colors": [{"rgb": c} for c in colours]}
    ground = _rgb(theme.ground)
    if ground:
        out["background_color"] = {"rgb": ground}
    return out


def prompt_for(subject: str) -> str:
    return f"{subject.strip().rstrip('.')}. {RULES}"


def request_body(subject: str, theme, size: str = "16:9", model: str = MODEL) -> dict[str, Any]:
    return {"prompt": prompt_for(subject), "model": model, "size": size, "n": 1, "controls": palette(theme)}


def cache_key(body: dict[str, Any]) -> str:
    return hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest()[:20]


def fetch(subject: str, theme, cache: Path, size: str = "16:9", model: str = MODEL, http=requests,
          timeout: float = 120) -> tuple[Path, bool]:
    """The SVG for this subject in this theme: from the cache, else bought from Recraft. Returns (path, bought)."""
    body = request_body(subject, theme, size, model)
    dest = cache / f"{cache_key(body)}.svg"
    if dest.exists() and dest.stat().st_size > 0:
        return dest, False
    key = token()
    if not key:
        raise RuntimeError(f"{TOKEN_ENV} is not set")
    guard("Recraft illustration")
    r = http.post(API, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=timeout)
    if not r.ok:
        raise RuntimeError(f"Recraft {r.status_code}: {r.text[:300]}")
    url = r.json()["data"][0]["url"]            # kept by Recraft for about 24 hours: download now
    svg = http.get(url, timeout=timeout)
    svg.raise_for_status()
    if "<svg" not in svg.text[:2000]:
        raise RuntimeError("Recraft returned something other than an SVG")
    cache.mkdir(parents=True, exist_ok=True)
    dest.write_text(svg.text, encoding="utf-8")
    log.info("Recraft: bought «%s» (%s units)", subject[:60], r.json().get("credits", "?"))
    return dest, True


def page_html(svg_text: str, w: int, h: int, theme) -> str:
    """The drawing full-frame on the theme's ground, scaled to fit (an SVG is sharp at 4K too)."""
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>html,body{{margin:0;width:{w}px;height:{h}px;"
            f"background:{html.escape(theme.ground)};overflow:hidden}}.f{{width:100%;height:100%;display:flex;"
            f"align-items:center;justify-content:center}}.f svg{{width:100%;height:100%}}</style></head><body>"
            f"<div class='f'>{_sized(svg_text)}</div></body></html>")


def _sized(svg_text: str) -> str:
    """Let CSS size the drawing: drop fixed width/height on the root <svg> (its viewBox keeps the proportions)."""
    start = svg_text.find("<svg")
    if start < 0:
        return svg_text
    end = svg_text.find(">", start)
    head = svg_text[start:end]
    for attr in ("width", "height"):
        i = head.find(f' {attr}="')
        if i >= 0:
            j = head.find('"', i + len(attr) + 3)
            head = head[:i] + head[j + 1:]
    # Fill the frame without stretching: Recraft sends preserveAspectRatio="none" on a viewBox that is not quite 16:9
    # (2048x1170), which stretched the drawing; "slice" crops the ~2% overhang instead (first paid test, 2026-12-19).
    i = head.find(' preserveAspectRatio="')
    if i >= 0:
        j = head.find('"', i + len(' preserveAspectRatio="'))
        head = head[:i] + head[j + 1:]
    head += ' preserveAspectRatio="xMidYMid slice"'
    return head + svg_text[end:]
