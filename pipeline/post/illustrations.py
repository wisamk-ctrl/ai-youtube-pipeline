"""Illustrations from Recraft (founder 2026-12-18: "start using Recraft"; look chosen 2026-12-20).

A script line can ask for `[Visual: illustration <what to draw>]`: a flat vector drawing of a concept the line explains
(a model checked by an outside tester, data staying inside a border, a chain of agents passing work along). It fills
the gap between a card and footage when no on-topic clip exists, and stays on-topic by construction (founder
2026-12-01: every visual relates to what is being said).

* Recipes (`RECIPES`, chosen by `visuals.illustrations.recipe`):
  - "miniature" (default, founder 2026-12-20): a precise miniature architectural model in carved limestone, brushed
    brass and dark walnut, photographed in soft daylight. Recraft V4.1 Pro raster, 2K PNG, $0.21 an image. Chosen
    after three paid rounds and two free days of tests, because violet-and-gold drawings read as generic AI art.
  - "flat": the first version, a flat vector in the theme's colours (V4.1 Vector, SVG, $0.08). The founder found it
    primitive (2026-12-19); kept so its cached drawings and tests stay valid.
* Never text, logos, real people or real places: Arabic text does not survive image models, and a drawn likeness of a
  real person or brand misleads. The prompt forbids them; the director is told the same.
* Every drawing is cached by its request (media cache, kept across runs), so a re-render or the 4K final pays nothing.
* A per-episode cap (`visuals.illustrations.max_per_episode`) bounds the spend; test runs (NO_SPEND) buy nothing.

API reference: https://www.recraft.ai/docs/api-reference/endpoints (checked 2026-12-18).
"""
from __future__ import annotations

import base64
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
RASTER_API = "https://external.api.recraft.ai/v1/images/generations/raster"
MODEL = "recraftv4_1_vector"
PRICE_USD = 0.08                                                         # per image, recraft.ai pricing 2026-12-18
TOKEN_ENV = "RECRAFT_API_TOKEN"

MINIATURE = ("A precise miniature physical model on a table showing {subject}. Made of carved limestone, brushed brass "
             "and dark walnut, crafted and finely detailed; any buildings are simple and generic, never a real landmark. "
             "Photographed with a shallow depth of field in soft morning daylight from a high window, calm and premium. "
             "Clear, uncluttered composition with generous negative space, for an editorial news explainer. "
             "Clean image without any text, letters, logos, flags or people.")

RECIPES: dict[str, dict[str, Any]] = {
    "miniature": {"model": "recraftv4_1_pro_raster", "template": MINIATURE, "colors": False, "price_usd": 0.21},
    "flat": {"model": MODEL, "template": None, "colors": True, "price_usd": PRICE_USD},
}
DEFAULT_RECIPE = "miniature"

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


def recipe(name: str | None) -> dict[str, Any]:
    return RECIPES.get(str(name or DEFAULT_RECIPE), RECIPES[DEFAULT_RECIPE])


def prompt_for(subject: str, recipe_name: str = "flat") -> str:
    subject = subject.strip().rstrip(".")
    template = recipe(recipe_name)["template"]
    return template.format(subject=subject) if template else f"{subject}. {RULES}"


def request_body(subject: str, theme, size: str = "16:9", model: str | None = None,
                 recipe_name: str = DEFAULT_RECIPE) -> dict[str, Any]:
    r = recipe(recipe_name)
    model = model or r["model"]
    body: dict[str, Any] = {"prompt": prompt_for(subject, recipe_name), "model": model, "size": size, "n": 1}
    if r["colors"]:
        body["controls"] = palette(theme)
    if not model.endswith("_vector"):
        body["image_format"] = "png"
    return body


def cache_key(body: dict[str, Any]) -> str:
    return hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest()[:20]


def fetch(subject: str, theme, cache: Path, size: str = "16:9", model: str | None = None, http=requests,
          timeout: float = 120, recipe_name: str = DEFAULT_RECIPE) -> tuple[Path, bool]:
    """The drawing for this subject (SVG for a vector recipe, else PNG): from the cache, else bought from Recraft.
    Returns (path, bought)."""
    body = request_body(subject, theme, size, model, recipe_name)
    vector = body["model"].endswith("_vector")
    dest = cache / f"{cache_key(body)}.{'svg' if vector else 'png'}"
    if dest.exists() and dest.stat().st_size > 0:
        return dest, False
    key = token()
    if not key:
        raise RuntimeError(f"{TOKEN_ENV} is not set")
    guard("Recraft illustration")
    r = http.post(API if vector else RASTER_API, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=timeout)
    if not r.ok:
        raise RuntimeError(f"Recraft {r.status_code}: {r.text[:300]}")
    url = r.json()["data"][0]["url"]            # kept by Recraft for about 24 hours: download now
    got = http.get(url, timeout=timeout)
    got.raise_for_status()
    cache.mkdir(parents=True, exist_ok=True)
    if vector:
        if "<svg" not in got.text[:2000]:
            raise RuntimeError("Recraft returned something other than an SVG")
        dest.write_text(got.text, encoding="utf-8")
    else:
        if not got.content.startswith(b"\x89PNG"):
            raise RuntimeError("Recraft returned something other than a PNG")
        dest.write_bytes(got.content)
    log.info("Recraft: bought «%s» (%s units)", subject[:60], r.json().get("credits", "?"))
    return dest, True


def frame_html(path: Path, w: int, h: int, theme) -> str:
    """The page that shows a drawing full-frame, whether an SVG or a PNG."""
    if path.suffix == ".svg":
        return page_html(path.read_text(encoding="utf-8"), w, h, theme)
    return image_page(path.read_bytes(), w, h, theme)


def image_page(png: bytes, w: int, h: int, theme) -> str:
    """A raster drawing filling the frame; its slightly wider 2688x1536 frame is cropped, never stretched."""
    b64 = base64.b64encode(png).decode()
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>html,body{{margin:0;width:{w}px;height:{h}px;"
            f"background:{html.escape(theme.ground)};overflow:hidden}}img{{width:100%;height:100%;object-fit:cover;"
            f"display:block}}</style></head><body><img src='data:image/png;base64,{b64}' alt=''></body></html>")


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
