"""
Visual assets for the shot timeline: every non-face shot becomes an MP4 clip of exactly the
output size and frame rate, a little longer than the shot.

- source  → a news-clipping card (publisher, headline, date): a ~1 s intro (the card lifts in, the
              headline's highlight sweeps, the source line appears), then a drifting push-in
- number  → the figure counting up with an Arabic label, then the same drifting hold
- title   → a short Arabic phrase, large, with the same intro and hold
- timeline, map → an explainer chart from reviewed/<week>/charts.yaml (pipeline/post/charts.py): it builds in
              over a few seconds (axis then events; nodes then edges), then holds with a gentler drift
- list    → several things named in one line, numbered, building in one by one
- gulfmap → an outline of the Gulf where each place named lights up in order (pipeline/post/gulfmap.py)
- stock   → Pixabay (PIXABAY_API_KEY) or Pexels (PEXELS_API_KEY) footage for English search terms,
              animations first, muted and cropped to fill, then Wikimedia Commons video (no key: real, freely
              licensed footage of Gulf places, credited like a Commons photo); with no key or no result, a generated
              tech animation (a moving network in the brand colours)

Cards are HTML rendered by Chromium with the brand fonts embedded, so they look the same on
every machine. Any asset that cannot be made returns None and the shot falls back to the
presenter's face (config/visual_standard.md, "Fallbacks").
"""

from __future__ import annotations

import base64
import hashlib
import html
import json
import logging
import os
import queue
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

import requests

from pipeline.language import ui

ARABIC = re.compile(r"[\u0600-\u06FF]")
from pipeline.models import NewsItem

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
# The brand (config/brand.md, founder 2026-11-16): royal violet, white and gold; a clean modern sans
# (Sora) for names and headlines, Inter for text, a monospace for sources and dates. Gold marks the
# show's name and the key figure; everything else is white. No glows, gradients on backgrounds,
# particles or circuit lines.
# The tokens themselves live in pipeline/post/theme.py (one place, so another palette can be dropped in).
from pipeline.post.theme import HOUSE, Theme, arabic_label

INK, PAPER, RED, STONE = HOUSE.ground, HOUSE.text, HOUSE.accent, HOUSE.quiet   # ground, text, gold, quiet text
DEEP = HOUSE.deep                                                       # a darker violet for label plates
NAVY, GOLD, SAND = INK, RED, PAPER          # the names the older templates import
# Gold as foil: a soft metal gradient for the one gold element on a page, flat gold for thin rules.
FOIL = HOUSE.foil
FOIL_TEXT = HOUSE.foil_text
DISPLAY, TEXT, MONO = HOUSE.display, HOUSE.body, HOUSE.mono


def _font_face(name: str, rel: str) -> str:
    p = ROOT / rel
    if not p.exists():
        return ""
    b64 = base64.b64encode(p.read_bytes()).decode()
    kind, fmt = ("font/woff2", "woff2") if rel.endswith(".woff2") else ("font/ttf", "truetype")
    return f'@font-face{{font-family:{name};src:url(data:{kind};base64,{b64}) format("{fmt}");font-weight:100 900}}'


FONTS = None


def _fonts() -> str:
    global FONTS
    if FONTS is None:
        FONTS = (_font_face("Kufi", "lowerthird/fonts/display.ttf") + _font_face("Naskh", "lowerthird/fonts/ui.ttf")
                 + _font_face("Display", "assets/fonts/sora.woff2") + _font_face("Sans", "assets/fonts/inter.woff2")
                 + _font_face("Mono", "assets/fonts/jetbrainsmono.woff2"))
    return FONTS


def wordmark(t: Theme) -> tuple[str, str]:
    """The name in the corner as (html, css with {size} for the font size): the show's name with an accent dot
    (house), or the theme's own name, e.g. "AI This Week · **Explained**" (paper, founder 2026-11-30)."""
    if not t.wordmark:
        return f"{ui('show')}<b>.</b>", ""
    from pipeline import language
    if t.arabic_mark(language._current):      # an Arabic explainer: the Arabic name, Arabic face, no tracking
        quiet, bold = t.mark("ar")
        return (f"{arabic_label(quiet)} <b>{html.escape(bold)}</b>",
                (f".tag{{font:500 {{size}}px/1 Kufi,{t.body};letter-spacing:0;text-transform:none;direction:rtl;"
                 f"color:{t.quiet};z-index:2}}.tag b{{font-weight:700;color:{t.text}}}"))
    return (f"{html.escape(t.wordmark)} <b>{html.escape(t.wordmark_bold)}</b>",
            (f".tag{{font:500 {{size}}px/1 {t.body};letter-spacing:0;color:{t.quiet};z-index:2}}"
             f".tag b{{font-weight:700;color:{t.text}}}"))


def _page(body: str, w: int, h: int, extra_css: str = "", bg: str | None = None, fg: str | None = None,
          accent: str | None = None, theme: Theme | None = None) -> str:
    """A flat page in the theme's colours (the house by default) with the show's wordmark in the top corner."""
    t = theme or HOUSE
    bg, fg, gold = bg or t.ground, fg or t.text, accent or t.accent
    dot = t.ground if bg == gold else gold
    mark, mark_css = wordmark(t)
    if mark_css:
        mark_css = mark_css.replace("{size}", f"{h * 0.03:.0f}") + "\n"
    if t.highlight != HOUSE.highlight:      # the key line's sweep (INTRO_CSS) in the theme's tint
        mark_css += f"body .hi{{background-image:linear-gradient({t.highlight},{t.highlight})}}\n"
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{_fonts()}
html,body{{margin:0;width:{w}px;height:{h}px;overflow:hidden}}
body{{background:{bg};color:{fg};font-family:{t.body}}}
.grid{{display:none}}
.tag{{position:absolute;top:{h * 0.055:.0f}px;right:{w * 0.045:.0f}px;font:800 {h * 0.034:.0f}px/1 {t.display};letter-spacing:-.02em}}
.tag b{{color:{dot}}}
.tag{{color:{gold}}}
{mark_css}{extra_css}</style></head><body><div class="grid"></div><div class="tag">{mark}</div>{body}</body></html>"""


_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u200D\uFE0F\U0001F3FB-\U0001F3FF]+")


def card_title(title: str) -> str:
    """A headline as the card shows it: no emoji (W47-en: a newsletter's astronaut on the Cassava card)."""
    return re.sub(r"\s{2,}", " ", _EMOJI.sub("", title)).strip()


_FILLER = {"a", "an", "the", "of", "in", "on", "with", "and", "at", "to", "for", "from", "by", "into", "over",
           "animation", "animated", "close-up", "macro", "glowing", "blue", "light", "dark", "slow", "aerial"}


def broader_queries(query: str) -> list[str]:
    """Shorter searches to try when a stock search has no unused clip left (W47-en: 26 of 95 stock shots became a
    bare animation): the main nouns, then the first pair, then the second."""
    words = [w for w in re.split(r"[\s,]+", query.lower()) if w and w not in _FILLER]
    out = []
    for cand in (" ".join(words[:4]), " ".join(words[:2]), " ".join(words[2:4])):
        if len(cand.split()) >= 2 and cand != query.lower() and cand not in out:
            out.append(cand)
    return out


# A press headline that frames a war or attack, or asks a verdict question, never goes on screen (founder 2026-11-29:
# official sources only on conflict and security; 2026-11-30 drafts: "…data centers hit by Iran strikes",
# "…Will it pay off?"). The card keeps the outlet and the date; the spoken line carries the attributed fact.
OFF_HEADLINE = re.compile(r"\b(iran\w*|israel\w*|war|wars|wartime|missiles?|bomb\w*|military|militar\w*|terror\w*|"
                          r"airstrikes?|will it|is it|should you|can it)\b|\?\s*$", re.IGNORECASE)


def outlet(item: NewsItem, lang: str = "en") -> str:
    """The outlet's name as a card shows it: a feed's Arabic name is written in English in the English edition
    (W53-en, 2027-01-01: "وكالة الأنباء السعودية" on an English card), from config/publishers.yaml."""
    if lang == "ar" or not re.search(r"[\u0600-\u06ff]", item.source or ""):
        return item.source
    from pipeline.ingestion.publishers import load_publishers
    p = load_publishers().lookup(item)
    return max((p.name, *p.aliases), key=len) if p else item.source


def card_headline(item: NewsItem, translated: str = "", lang: str = "en") -> str:
    """The headline a source card shows: the item's own (or its checked Arabic translation in the Arabic edition),
    unless it breaks the rule above."""
    if not OFF_HEADLINE.search(item.title or ""):
        return card_title(translated or item.title)
    if lang == "ar":
        return f"تقرير من {item.source}"
    when = item.published.strftime("%B %Y") if item.published else ""
    return ", ".join(x for x in (f"Report by {outlet(item, lang)}", when) if x)


def headlines_ar(out_dir: Path) -> dict[str, str]:
    """reviewed/<week>/headlines_ar.yaml: item id -> the outlet's headline translated into Arabic (founder
    2026-12-12: the Arabic edition showed English headlines on its source cards). A missing id keeps the original."""
    import yaml
    f = ROOT / "reviewed" / out_dir.name / "headlines_ar.yaml"
    try:
        data = yaml.safe_load(f.read_text(encoding="utf-8")) if f.exists() else {}
    except (OSError, yaml.YAMLError):
        return {}
    return {str(k): str(v).strip() for k, v in (data or {}).items() if str(v).strip()}


def source_html(item: NewsItem, w: int, h: int, theme: Theme | None = None, translated: str = "",
                lang: str = "en") -> str:
    """A press clipping. With `translated` (the Arabic edition), the headline is shown in Arabic and the outlet line
    says it is a translation, so the card never passes our words off as the outlet's own."""
    t = theme or HOUSE
    domain = re.sub(r"^www\.", "", re.sub(r"^https?://([^/]+).*$", r"\1", item.url or ""))
    if "news.google.com" in domain:
        domain = ""
    date = item.published.strftime("%Y-%m-%d") if item.published else ""
    # the line under the corner name: faded text on a dark ground, the quiet colour on a light one (4.5:1 there)
    credit = f"color:{t.quiet}" if t.light else f"color:{t.text};opacity:.7"
    # white paper on a light ground: a hairline edge so the clipping reads as a sheet
    edge = f"\n.clip{{outline:{max(1, h * 0.0015):.1f}px solid {t.line}}}" if t.light else ""
    css = f""".clip{{position:absolute;left:50%;top:52%;transform:translate(-50%,-50%) rotate(-1.2deg);
width:{w * 0.64:.0f}px;background:{t.card};color:{t.card_text};padding:{h * 0.055:.0f}px {w * 0.04:.0f}px;
box-shadow:{h * 0.02:.0f}px {h * 0.02:.0f}px 0 {t.card_shadow}}}
.pub{{display:inline-block;font:700 {h * 0.024:.0f}px {t.mono};letter-spacing:.14em;text-transform:uppercase;color:{t.card_kicker}}}
.hl{{font:700 {h * 0.062:.0f}px/1.14 {t.display};letter-spacing:-.02em;margin:.5em 0 .5em;hyphens:none;-webkit-hyphens:none;word-break:normal;overflow-wrap:normal}}
.meta{{font:500 {h * 0.022:.0f}px {t.mono};letter-spacing:.08em;color:{t.card_meta}}}
.credit{{position:absolute;top:{h * 0.115:.0f}px;right:{w * 0.045:.0f}px;font:500 {h * 0.022:.0f}px {t.mono};letter-spacing:.1em;text-transform:uppercase;{credit}}}"""
    pub = html.escape(outlet(item, lang)) + (" · ترجمة" if translated and not OFF_HEADLINE.search(item.title or "") else "")
    body = f"""<div class="clip"><div class="pub" dir="auto">{pub}</div>
<div class="hl" dir="{text_dir(card_headline(item, translated, lang))}">{html.escape(card_headline(item, translated, lang))}</div>
<div class="meta" dir="ltr">{html.escape(" · ".join(x for x in (domain, date) if x))}</div></div>
<div class="credit" dir="{ui("dir")}">{ui("source")}: {html.escape(outlet(item, lang))}</div>"""
    return _page(body, w, h, css + edge, theme=t)


def short_title(text: str, limit: int = 60) -> str:
    """A headline cut to `limit` characters at a word boundary, with an ellipsis (W47-en: "co-leadi")."""
    text = card_title(text)
    if len(text) <= limit:
        return text
    cut = text[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:-–—")
    return cut + "…"


def keep_quotes_whole(text: str, limit: int = 20) -> str:
    """A short «quoted phrase» never breaks across two lines (W51 draft: «غير / مؤكد»)."""
    return re.sub(r"«[^«»]+»", lambda m: m[0].replace(" ", "\u00a0") if len(m[0]) <= limit else m[0], text)


def text_dir(text: str) -> str:
    """The `dir` of a card's text. "auto" goes by the first letter alone, so an Arabic line opening with a Latin name
    («GovIQ: مهارة جديدة») was laid out left to right (GITEX Arabic Short 3)."""
    return "rtl" if ARABIC.search(text) and re.match(r"[^\u0600-\u06FF]*[A-Za-z]", text) else "auto"


def leading(text: str, latin: float) -> float:
    """The line height of a card's text. Arabic has dots above and below its letters: at a Latin headline's 1.05 the
    dots of one line touched the next and could be misread (founder 2026-12-29, «…جيميناي من / كسر التشفير»)."""
    return max(1.4, latin) if ARABIC.search(text) else latin


def uncredited_title(item: NewsItem, translated: str = "") -> str:
    """The words of the plain card shown for a source that may not be credited on screen: the radar tool's name, else
    the headline, in Arabic when the week has its translation (W52: an English headline in the Arabic episode)."""
    if item.track == "radar" and item.entities:
        return item.entities[0]
    return short_title(translated or item.title)


def title_html(text: str, w: int, h: int, theme: Theme | None = None) -> str:
    """A story opener: the headline set left like a front page, one accent rule under it. Type shrinks for long
    text so a headline fits in about three lines (founder 2026-11-21: the 6:47 card was cluttered)."""
    t = theme or HOUSE
    n = len(text)
    scale = 0.135 if n <= 24 else 0.105 if n <= 36 else 0.08 if n <= 60 else 0.065
    css = f""".t{{position:absolute;inset:0;padding:0 {w * 0.08:.0f}px;display:flex;flex-direction:column;align-items:flex-start;justify-content:center;gap:{h * 0.04:.0f}px}}
.p{{font:800 {round(h * scale)}px/{leading(text, 1.05)} {t.display};letter-spacing:-.035em;text-align:start;max-width:{w * 0.8:.0f}px}}
.bar{{width:{w * 0.09:.0f}px;height:{h * 0.01:.0f}px;background:{t.bar};transform-origin:left}}"""
    return _page(f'<div class="t"><div class="p" dir="{text_dir(text)}">{html.escape(keep_quotes_whole(text))}</div><div class="bar"></div></div>', w, h, css,
                 theme=t)


LIST_MAX = 6


def list_items(payload: str) -> tuple[str, list[str]]:
    """`[Visual: list <title> | item | item …]` → (title, items): the several things a line names, on one card
    (founder 2026-12-15: "when we say there are six layers, show the six layers in one shot"). At most LIST_MAX."""
    parts = [p.strip() for p in payload.split("|")]
    return parts[0], [p for p in parts[1:] if p][:LIST_MAX]


def list_intro(items: int) -> float:
    """Seconds the build-in takes: the title, then one item every 0.45 s."""
    return 0.6 + 0.45 * max(1, items)


def list_html(title: str, items: list[str], w: int, h: int, theme: Theme | None = None) -> str:
    """The title, then the items numbered in order, each rising in after the one before it. Two columns past four
    items so six still read on a phone; text aligns to the start of its own language (Arabic right, English left)."""
    t = theme or HOUSE
    n = len(items)
    cols = 2 if n > 4 else 1
    size = h * (0.06 if cols == 1 else 0.055)
    rtl = bool(ARABIC.search(title + " ".join(items)))
    rows = "".join(
        f'<li style="animation-delay:{0.6 + 0.45 * k:.2f}s"><b>{k + 1}</b><span>{html.escape(it)}</span></li>'
        for k, it in enumerate(items))
    css = f""".t{{position:absolute;inset:0;padding:{h * 0.16:.0f}px {w * 0.08:.0f}px {h * 0.2:.0f}px;display:flex;flex-direction:column;justify-content:center;gap:{h * 0.045:.0f}px}}
.p{{font:800 {h * 0.08:.0f}px/{leading(title, 1.1)} {t.display};letter-spacing:-.02em;text-align:start;max-width:{w * 0.84:.0f}px}}
ol{{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat({cols},1fr);grid-template-rows:repeat({-(-n // cols)},auto);grid-auto-flow:column;gap:{h * 0.03:.0f}px {w * 0.05:.0f}px}}
li{{display:flex;align-items:baseline;gap:{w * 0.015:.0f}px;font:600 {size:.0f}px/1.2 {t.body};animation:rise .4s cubic-bezier(.2,.7,.2,1) both}}
li b{{font:800 {size:.0f}px/1 {t.display};color:{t.accent};min-width:1.1em}}"""
    d = "rtl" if rtl else "ltr"
    return _page(f'<div class="t" dir="{d}"><div class="p">{html.escape(title)}</div><ol dir="{d}">{rows}</ol></div>',
                 w, h, css, theme=t)


NUM_RE = re.compile(r"^(?P<pre>[^\d]*)(?P<num>\d[\d,]*(?:\.\d+)?)(?P<post>.*)$")


def split_figure(fig: str) -> tuple[str, float, str, int, bool] | None:
    """'$1.25T' → ('$', 1.25, 'T', 2 decimals, no commas). None if there is no leading number."""
    m = NUM_RE.match(fig.strip().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")))
    if not m:
        return None
    raw = m.group("num")
    decimals = len(raw.split(".")[1]) if "." in raw else 0
    return m.group("pre"), float(raw.replace(",", "")), m.group("post"), decimals, "," in raw


def fmt_figure(parts: tuple[str, float, str, int, bool], value: float) -> str:
    pre, _, post, dec, commas = parts
    s = f"{value:,.{dec}f}" if commas else f"{value:.{dec}f}"
    return f"{pre}{s}{post}"


def number_size(figure: str, w: int, h: int) -> float:
    """The figure's font size: as big as the design allows, but always on one line inside the frame (W48-en:
    "more than $30 billion" wrapped to three lines and ran off the top)."""
    return min(h * 0.3, (w * 0.84) / (max(1, len(figure)) * 0.58))


def number_html(figure: str, label: str, w: int, h: int, theme: Theme | None = None) -> str:
    t = theme or HOUSE
    # Arabic letters reach below the line (the tail of ي and ن): at line-height 1 the gold fill, clipped to the text
    # box, cut them off (founder 2026-12-06: «سنتين» cut at the bottom)
    arabic = bool(re.search(r"[\u0600-\u06FF]", figure))
    lh = "1.35" if arabic else "1.0"
    # An Arabic figure reads right to left: laid out left to right, a leading digit went to the far left
    # (\u00AB5 \u062A\u0631\u064A\u0644\u064A\u0648\u0646 \u062F\u0648\u0644\u0627\u0631\u00BB read \u00AB\u062A\u0631\u064A\u0644\u064A\u0648\u0646 \u062F\u0648\u0644\u0627\u0631 5\u00BB, W51 draft 2026-12-14). A figure with no Arabic stays left to right.
    css = f""".n{{position:absolute;inset:0;padding:0 {w * 0.08:.0f}px;display:flex;flex-direction:column;align-items:flex-start;justify-content:center;gap:{h * 0.03:.0f}px}}
#fig{{font:800 {number_size(figure, w, h):.0f}px/{lh} {t.display};white-space:nowrap;letter-spacing:-.04em;{t.foil_text};direction:{'rtl' if arabic else 'ltr'};font-variant-numeric:tabular-nums;padding-right:.06em}}
.l{{font:500 {h * 0.05:.0f}px/1.3 {t.body};max-width:{w * 0.72:.0f}px;text-align:start;color:{t.soft};
border-top:{h * 0.006:.0f}px solid {t.rule};padding-top:{h * 0.03:.0f}px}}"""
    lab = f'<div class="l" dir="{text_dir(label)}">{html.escape(label)}</div>' if label.strip() else ""
    return _page(f'<div class="n"><div id="fig">{html.escape(figure)}</div>{lab}</div>', w, h, css, theme=t)


# The cards' ~1 s intro, as CSS animations that end on the still design. Renderer.animate seeks
# them frame by frame (paused, so every frame is deterministic). The highlight sweeps from the
# right, the way the Arabic reads.
INTRO_SECONDS = 1.0
INTRO_CSS = f"""@keyframes fade{{from{{opacity:0}}}}
@keyframes rise{{from{{opacity:0;translate:0 .5em}}}}
@keyframes lift{{from{{opacity:0;translate:0 7%}}}}
@keyframes slide{{from{{opacity:0;translate:1.2em 0}}}}
@keyframes sweep{{from{{background-size:0% .34em}}}}
@keyframes grow{{from{{scale:0 1}}}}
.grid{{animation:fade .5s ease-out both}} .tag{{animation:fade .4s ease-out .1s both}}
.clip{{animation:lift .55s cubic-bezier(.2,.7,.2,1) both}}
.pub{{animation:slide .35s ease-out .25s both}}
.hl,.p{{animation:rise .45s cubic-bezier(.2,.7,.2,1) .12s both}}
.hi{{background:linear-gradient(rgba(217,177,59,.38),rgba(217,177,59,.38)) no-repeat left 0 bottom .06em/100% .3em;
-webkit-box-decoration-break:clone;box-decoration-break:clone;animation:sweep .45s ease-in-out .5s both}}
.meta{{animation:fade .3s ease-out .6s both}} .credit{{animation:rise .35s ease-out .65s both}}
.bar{{animation:grow .5s cubic-bezier(.2,.7,.2,1) .35s both}}
#fig{{animation:fade .3s ease-out both}} .l{{animation:rise .4s ease-out .3s both}}
*,*::before,*::after{{animation-play-state:paused!important}}"""
# The last rule: no build-in ever plays on the clock. Left running from page load, a number card's first frame was
# caught part-way through its fade in some runs and not in others (2026-12-01: three versions in eight runs).
_SEEK_JS = """ms => { document.querySelectorAll('.hl,.p').forEach(e => { if (!e.querySelector('.hi'))
  e.innerHTML = '<span class="hi">' + e.innerHTML + '</span>'; });
  document.getAnimations().forEach(a => { a.pause(); a.currentTime = ms; }); }"""


def animated(page_html: str) -> str:
    return page_html.replace("</style>", INTRO_CSS + "</style>", 1)


class Renderer:
    """One Chromium for all cards of an episode."""

    def __init__(self, w: int, h: int, theme: Theme | None = None):
        self.w, self.h = w, h
        self.theme = theme or HOUSE        # for the cards it draws itself (the house animation, the count-up)
        self._cdp = None                   # Chromium's own protocol, for the fast frame capture (_frame)

    def __enter__(self):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        try:
            self.browser = self._pw.chromium.launch()
        except Exception:
            path = os.environ.get("CHROMIUM_PATH") or "/opt/pw-browsers/chromium"
            self.browser = self._pw.chromium.launch(executable_path=path)
        self.page = self.browser.new_page(viewport={"width": self.w, "height": self.h})
        try:
            self._cdp = self.page.context.new_cdp_session(self.page)
        except Exception:
            self._cdp = None
        return self

    def __exit__(self, *exc):
        self.browser.close()
        self._pw.stop()

    def _frame(self, dest: Path) -> None:
        """One frame of an animation, as a PNG. Chromium's fast PNG capture: the same pixels as a screenshot, in
        about half the time, because the file is packed less tightly (2026-11-30: at 4K a card's 30 frames took
        2.9 s as screenshots and 1.5 s this way, and the frames were three-fifths of a card's cost). A Chromium
        that does not know the option falls back to the screenshot."""
        if self._cdp is not None:
            try:
                data = self._cdp.send("Page.captureScreenshot", {"format": "png", "optimizeForSpeed": True})["data"]
                dest.write_bytes(base64.b64decode(data))
                return
            except Exception:
                self._cdp = None
        self.page.screenshot(path=str(dest))

    def still(self, page_html: str, dest: Path, transparent: bool = False) -> Path:
        dest.parent.mkdir(parents=True, exist_ok=True)
        self.page.set_content(page_html, wait_until="load")
        self.page.evaluate("document.fonts.ready")
        self.page.screenshot(path=str(dest), omit_background=transparent)
        return dest

    def animate(self, page_html: str, frames_dir: Path, frames: int, fps: int = 30, intro: float | None = None) -> int:
        """A card's intro (INTRO_CSS) as numbered PNG frames, seeked frame by frame; returns the count.
        `intro` is the length of the build-in in seconds (a chart's is longer than a card's 1 s)."""
        frames_dir.mkdir(parents=True, exist_ok=True)
        self.page.set_content(animated(page_html), wait_until="load")
        self.page.evaluate("document.fonts.ready")
        n = max(1, min(frames, round((intro or INTRO_SECONDS) * fps)))
        for k in range(n):
            self.page.evaluate(_SEEK_JS, k * 1000 / fps)
            self._frame(frames_dir / f"f{k:04d}.png")
        return n

    def tech_motion(self, seed: str, frames_dir: Path, seconds: float, fps: int = 30) -> int:
        """A moving network of nodes and travelling pulses, rendered frame by frame (deterministic)."""
        frames_dir.mkdir(parents=True, exist_ok=True)
        t = self.theme
        self.page.set_content(_page(TECH_MOTION_HTML.format(w=self.w, h=self.h, seed=_seed(seed), line=t.motion_line,
                                                            dot=t.motion_dot, pulse=t.motion_pulse,
                                                            k=MOTION_ALPHA[t.light]),
                                    self.w, self.h, theme=t), wait_until="load")
        n = max(1, round(seconds * fps))
        for k in range(n):
            self.page.evaluate(f"draw({k / fps:.4f})")
            self._frame(frames_dir / f"f{k:04d}.png")
        return n

    def count_up(self, figure: str, label: str, frames_dir: Path, frames: int, fps: int = 30) -> int:
        """Render the count-up (with the card's intro) as numbered PNG frames; returns how many were written."""
        frames_dir.mkdir(parents=True, exist_ok=True)
        # "61% → 84%": the left figure stays, the right one climbs from it. Otherwise from zero.
        left, arrow, right = figure.partition("→") if "→" in figure else ("", "", figure)
        parts = split_figure(right)
        start = (split_figure(left) or (None, 0.0))[1] if arrow else 0.0
        prefix = f"{left.strip()} → " if arrow else ""
        if not parts:
            return self.animate(number_html(figure, label, self.w, self.h, self.theme), frames_dir, frames, fps)
        self.page.set_content(animated(number_html(figure, label, self.w, self.h, self.theme)), wait_until="load")
        self.page.evaluate("document.fonts.ready")
        for k in range(frames):
            x = (k + 1) / frames
            ease = 1 - (1 - x) ** 3
            value = start + (parts[1] - start) * ease
            self.page.evaluate("t => document.getElementById('fig').textContent = t", prefix + fmt_figure(parts, value))
            self.page.evaluate(_SEEK_JS, k * 1000 / fps)
            self._frame(frames_dir / f"f{k:04d}.png")
        return frames


class CardJob:
    """One clip to make on the card pool: `error` holds what went wrong, once `done` is set."""

    def __init__(self, fn, after: "CardJob | None" = None):
        self.fn, self.after = fn, after
        self.done = threading.Event()
        self.error: Exception | None = None
        self.seconds = 0.0


class CardPool:
    """Cards made side by side (2026-12-01). They were made strictly one after another, and on GitHub's four
    processors that was the largest part of a 4K render (850 s of W48-en's 71 minutes). Each worker thread has its
    own Chromium, opened on first use and closed on that same thread: Playwright's browser belongs to the thread
    that started it. A job is `fn(renderer)`; one that replaces another's file (`after`) waits for it."""

    def __init__(self, workers: int, make_renderer):
        self.workers, self.make_renderer = max(1, int(workers)), make_renderer
        self.queue: queue.Queue = queue.Queue()
        self.jobs: list[CardJob] = []
        self.threads: list[threading.Thread] = []

    def submit(self, fn, after: CardJob | None = None) -> CardJob:
        job = CardJob(fn, after)
        self.jobs.append(job)
        self.queue.put(job)
        if len(self.threads) < min(self.workers, len(self.jobs)):
            t = threading.Thread(target=self._work, name=f"cards-{len(self.threads)}", daemon=True)
            self.threads.append(t)
            t.start()
        return job

    def _work(self) -> None:
        renderer = None
        try:
            while True:
                job = self.queue.get()
                if job is None:
                    return
                t0 = time.monotonic()
                try:
                    if job.after is not None:
                        job.after.done.wait()
                    if renderer is None and self.make_renderer:
                        renderer = self.make_renderer()
                        renderer.__enter__()
                    job.fn(renderer)
                except Exception as exc:  # noqa: BLE001 — kept on the job: the caller gives that shot a house shot
                    job.error = exc
                finally:
                    job.seconds = time.monotonic() - t0
                    job.done.set()
        finally:
            if renderer is not None:
                try:
                    renderer.__exit__(None, None, None)
                except Exception:  # noqa: BLE001
                    pass

    def drain(self) -> None:
        """Wait for every job handed in so far."""
        for job in list(self.jobs):
            job.done.wait()

    def close(self) -> None:
        for _ in self.threads:
            self.queue.put(None)
        for t in self.threads:
            t.join()
        self.threads = []


def _ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def _enc(fps: int) -> list[str]:
    # No B-frames: the edit cuts a finished clip to its shot's frame count by copy (edit.copyable), and that is
    # exact only when the frames are stored in the order they are shown (2026-12-01: with B-frames, cuts at 98,
    # 101 and 103 frames showed the wrong frames). The clip is about a fifth larger and a little quicker to make.
    return ["-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-bf", "0", "-pix_fmt", "yuv420p",
            "-color_range", "tv", "-r", str(fps)]


def oversize(w: int, h: int) -> tuple[int, int]:
    """The size a slow push-in is worked at before it is cut back to the picture. The push moves in whole
    pixels, so at 1080p it is worked at twice the size to look smooth. That working size (3840x2160) is as fine
    as it needs to be: a 4K picture is worked at its own size, not at 7680x4320 (2026-11-30: the cards took 10.8
    minutes of a 4K render, most of it scaling every held frame to 8K and back)."""
    f = max(1.0, min(2.0, 2160 / h))
    return int(round(w * f / 2) * 2), int(round(h * f / 2) * 2)


def still_clip(png: Path, seconds: float, dest: Path, w: int, h: int, fps: int, push: float = 0.05) -> Path:
    ow, oh = oversize(w, h)
    n = max(1, round(seconds * fps))
    vf = (f"scale={ow}:{oh},zoompan=z='1+{push}*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
          f":d={n}:s={w}x{h}:fps={fps}")
    _ff("-i", str(png), "-vf", vf, "-frames:v", str(n), *_enc(fps), str(dest))
    return dest


def frames_clip(frames_dir: Path, count: int, seconds: float, dest: Path, w: int, h: int, fps: int) -> Path:
    n = max(1, round(seconds * fps))
    hold = max(0.0, (n - count) / fps)
    _ff("-framerate", str(fps), "-i", str(frames_dir / "f%04d.png"),
        "-vf", f"scale={w}:{h},tpad=stop_mode=clone:stop_duration={hold:.3f}",
        "-frames:v", str(n), *_enc(fps), str(dest))
    return dest


CARD_DRIFT = 0.0   # founder 2026-12-06: the slow push-in and sideways drift read as the card wobbling; cards hold still


def card_clip(frames_dir: Path, count: int, seconds: float, dest: Path, w: int, h: int, fps: int,
              drift: float | None = None) -> Path:
    """A card: its intro frames, then the last one held (still, CARD_DRIFT 0; a positive drift gives a slow
    push-in that also drifts sideways)."""
    drift = CARD_DRIFT if drift is None else drift
    ow, oh = oversize(w, h)
    n = max(1, round(seconds * fps))
    m = max(1, n - count)
    p = f"max(0,on-{count})/{m}"
    # scaled once, before the hold: after it, the same held frame was converted again for every frame of the shot
    vf = (f"scale={ow}:{oh},tpad=stop_mode=clone:stop_duration={m / fps + 1:.3f},"
          f"zoompan=z='1+{drift}*{p}':x='iw/2-(iw/zoom/2)+iw*{drift / 3:.4f}*{p}':y='ih/2-(ih/zoom/2)'"
          f":d=1:s={w}x{h}:fps={fps}")
    _ff("-framerate", str(fps), "-i", str(frames_dir / "f%04d.png"), "-vf", vf, "-frames:v", str(n), *_enc(fps), str(dest))
    return dest


def source_rate(src: Path) -> float:
    """Frames a second of a clip's picture; 0.0 when it cannot be read."""
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate",
                              "-of", "csv=p=0", str(src)], capture_output=True, text=True, check=True).stdout.strip().strip(",")
        num, _, den = out.partition("/")
        return float(num) / float(den or 1)
    except (OSError, ValueError, ZeroDivisionError, subprocess.SubprocessError):
        return 0.0


def stock_clip(src: Path, seconds: float, dest: Path, w: int, h: int, fps: int, offset: float = 0.0) -> Path:
    """`offset`: start this many seconds into the (looped) source, so the second part of a split shot continues the
    first part's clip instead of starting it again."""
    n = max(1, round(seconds * fps))
    # A source faster than the episode (50 or 60 a second) has its extra frames dropped before the scale, not after
    # it: the same frames are kept either way, and the dropped ones are no longer scaled to the picture's size first
    # (2026-12-02, tests/test_stock_rate.py). A slower source is scaled first: it has fewer frames than the episode.
    first, later = (f"fps={fps},", "") if source_rate(src) > fps + 0.5 else ("", f"fps={fps},")
    skip = (f"trim=start={offset:.3f},setpts=PTS-STARTPTS,",) if offset > 0 else ("",)
    _ff("-stream_loop", "-1", "-i", str(src),
        "-vf", f"{skip[0]}{first}scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},{later}eq=brightness=-0.03:saturation=0.95,scale=out_range=tv,setsar=1",
        "-frames:v", str(n), *_enc(fps), str(dest))
    return dest


def photo_parts(payload: str) -> tuple[str, str, str]:
    """`<subject or File:…> | Name, role` → (subject, name, role). The label is what the viewer reads under
    a person's photo (founder 2026-11-21: the audience is the general public, not everyone knows the figures)."""
    subject, _, label = payload.partition("|")
    name, _, role = label.partition(",")
    return subject.strip(), name.strip(), role.strip()


def photo_card_text(payload: str, lang: str, arabic_names: dict[str, str] | None = None) -> tuple[str, str]:
    """(what to write, "name card" or "title card") for a photo shot whose photo cannot be shown, so the line about
    a named person or company never runs over an empty backdrop (2026-12-11: the Amodei Short showed 20 s of
    backdrop; founder 2026-12-01: a card, never a filler). A person: the label's name and role. A building
    ("OpenAI headquarters"): the company's name alone, in an Arabic episode as the script spells it
    (`arabic_names`, Latin name → Arabic) and otherwise in Latin. ("", "") when the shot names nobody."""
    from pipeline.post.photos import _GENERIC, is_place
    subject, who, role = photo_parts(payload)
    if lang == "en":                                   # an English episode never shows Arabic (W48-en)
        who, role = ("" if ARABIC.search(who) else who), ("" if ARABIC.search(role) else role)
    named = "" if subject.startswith("File:") else subject
    if named and is_place(named):
        words, small = [], {"the", "of", "and"}   # part of a name: «State Bank of India» (founder 2026-12-29)
        for x in named.split():
            if x.strip(",.").lower() in _GENERIC - small:
                break
            words.append(x)
        if all(x.lower() in small for x in words):   # "the headquarters of OpenAI" names nobody before its place word
            words = []
        company = " ".join(words).strip(" ,")
        if lang != "en":
            company = next((ar for latin, ar in (arabic_names or {}).items() if latin.lower() == company.lower()), company)
        return who or company, "title card"
    name = who or named
    if not name:
        return "", ""
    return ("، " if ARABIC.search(name + role) else ", ").join(x for x in (name, role) if x), "name card"


def name_html(name: str, role: str, w: int, h: int, theme: Theme | None = None) -> str:
    """A lower-third name label on a transparent page, overlaid on a photo."""
    t = theme or HOUSE
    plate = t.panel if t.light else t.ground        # house: the violet ground; paper: a white plate
    css = f""".nm{{position:absolute;left:{w * 0.06:.0f}px;bottom:{h * 0.2:.0f}px;padding:{h * 0.018:.0f}px {w * 0.018:.0f}px;
background:{plate};border-left:{h * 0.008:.0f}px solid {t.rule if t.light else t.accent};box-shadow:0 {h * 0.01:.0f}px {h * 0.03:.0f}px rgba(0,0,0,.35)}}
.n{{font:800 {h * 0.042:.0f}px/1.1 {t.display};color:{t.text};letter-spacing:-.01em}}
.r{{font:500 {h * 0.026:.0f}px/1.3 {t.body};color:{t.soft};margin-top:{h * 0.006:.0f}px}}"""
    role_div = f'<div class="r">{html.escape(role)}</div>' if role else ""
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{_fonts()}
html,body{{margin:0;width:{w}px;height:{h}px;overflow:hidden;background:transparent}}
{css}</style></head><body><div class="nm" dir="{text_dir(f"{name} {role}")}"><div class="n">{html.escape(name)}</div>{role_div}</div></body></html>"""


def photo_clip(img: Path, seconds: float, dest: Path, w: int, h: int, fps: int, push: float = 0.06,
               label: Path | None = None) -> Path:
    """A real photo on screen: fitted whole over a blurred, darkened copy of itself (a portrait is never
    stretched or cropped to a face), with a slow push-in; `label` (a transparent full-frame PNG, name_html)
    is laid over it still, fading in."""
    ow, oh = oversize(w, h)
    n = max(1, round(seconds * fps))
    vf = (f"[0:v]split[a][b];[a]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=30:2,"
          f"eq=brightness=-0.25[bg];[b]scale={w}:{h}:force_original_aspect_ratio=decrease[fg];"
          f"[bg][fg]overlay=(W-w)/2:(H-h)/2,scale={ow}:{oh},"
          f"zoompan=z='1+{push}*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={w}x{h}:fps={fps},setsar=1")
    inputs = ["-loop", "1", "-i", str(img)]
    if label:
        inputs += ["-loop", "1", "-i", str(label)]
        vf += (f"[ph];[1:v]scale={w}:{h},format=rgba,fade=t=in:st=0.3:d=0.4:alpha=1[lb];"
               f"[ph][lb]overlay=0:0:shortest=1,format=yuv420p")
    _ff(*inputs, "-filter_complex", vf, "-frames:v", str(n), *_enc(fps), str(dest))
    return dest


# ── Stock footage (Pixabay, or Pexels) ───────────────────────────────────────
# Both providers are normalised to one shape: {"id", "duration", "width", "url",
# "user": {"name", "url"}, "video_files": [{"file_type", "width", "height", "link"}]}, with ids
# prefixed by the provider so a cache or a "used" set never mixes them up.
def pick_file(video: dict[str, Any], min_width: int) -> dict[str, Any] | None:
    # MP4 from Pixabay and Pexels; Commons serves WebM (VP9) transcodes, which ffmpeg reads as well
    files = [f for f in video.get("video_files", []) if f.get("file_type") in ("video/mp4", "video/webm")
             and f.get("width") and f.get("link")]
    files = [f for f in files if (f.get("width") or 0) >= (f.get("height") or 0)]  # landscape only
    # The smallest file that still fills the frame: a 4K original only costs download time (W47-en: 85 MB).
    big = sorted((f for f in files if f["width"] >= min_width), key=lambda f: (f["width"], f.get("size") or 0))
    return big[0] if big else (max(files, key=lambda f: f["width"]) if files else None)


def pixabay_search(query: str, key: str, per_page: int = 20) -> list[dict[str, Any]]:
    """Animations (the house look: config/visual_standard.md) and live footage, both asked every time; the
    ranking prefers an animation among equally relevant hits. Asking for film only when fewer than three
    animations came back (until 2026-12-01) let any three loosely tagged animations shut out the footage a
    line asked for (people at work, a city), and those shots became plain backdrop or a DNA helix."""
    out: list[dict[str, Any]] = []
    for video_type in ("animation", "film"):
        out += _pixabay(query, key, per_page, video_type)
    return out


def _pixabay(query: str, key: str, per_page: int, video_type: str, ident: str = "") -> list[dict[str, Any]]:
    params = {"key": key, "id": ident} if ident else {
        "key": key, "q": query[:100], "per_page": max(3, per_page), "safesearch": "true", "video_type": video_type}
    # Pixabay allows 100 requests a minute per key. Eleven drafts rendered at once (2026-12-01) got 429 on most
    # searches and left long stretches of plain backdrop, so a 429 waits for the window to reset and asks again.
    for n in range(6):
        r = requests.get("https://pixabay.com/api/videos/", timeout=30, params=params)
        if getattr(r, "status_code", 200) != 429 or n == 5:
            break
        time.sleep(float(r.headers.get("X-RateLimit-Reset") or r.headers.get("Retry-After") or 10) + 1 + n * 5)
    r.raise_for_status()
    out = []
    for h in r.json().get("hits") or []:
        files = [{"file_type": "video/mp4", "width": v.get("width") or 0, "height": v.get("height") or 0, "link": v.get("url"),
                  "size": v.get("size") or 0}
                 for v in (h.get("videos") or {}).values() if v.get("url")]
        out.append({"id": f"pixabay_{h['id']}", "duration": h.get("duration", 0), "animation": video_type == "animation",
                    "tags": h.get("tags") or "",
                    "width": max((f["width"] for f in files), default=0), "url": h.get("pageURL"),
                    "user": {"name": h.get("user"), "url": f"https://pixabay.com/users/{h.get('user')}-{h.get('user_id')}/"},
                    "video_files": files})
    return out


def pexels_search(query: str, key: str, per_page: int = 8) -> list[dict[str, Any]]:
    r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": key}, timeout=30,
                     params={"query": query, "orientation": "landscape", "per_page": per_page, "size": "medium"})
    r.raise_for_status()
    return [dict(v, id=f"pexels_{v['id']}", tags=" ".join(re.findall(r"[a-z]+", (v.get("url") or "").split("/video/")[-1])))
            for v in r.json().get("videos") or []]


# ── Wikimedia Commons video (founder 2026-12-15) ───────────────────────────────────────────────────────────────────
# Real, freely licensed footage, above all of Gulf places (Dubai, Abu Dhabi, Riyadh, Kuwait City, Doha) where Pixabay
# has nothing. Only reusable licences (photos.reusable, the same test as the Commons photos), and the clip's author
# and licence go into the episode's credits exactly as a Commons photo's do (provider "Wikimedia Commons").
COMMONS_PROVIDER = "Wikimedia Commons"
COMMONS_MIN_WIDTH = 1280       # the original must be at least 720p wide: a smaller clip looks soft under the cards
COMMONS_MIN_SECONDS = 4.0      # a shorter clip cannot hold a shot (min_shot_seconds 3 + the dissolve)
# Commons' own maintenance categories say nothing about the picture ("CC-BY-SA-4.0", "Self-published work").
_COMMONS_META_CAT = re.compile(r"\b(cc[- ]|licen[cs]e|self-published|uploaded|files? with|pages? with|media (needing|without)|"
                               r"videos? with|webm|ogv|quality|commons|wikidata|pd[- ]|gfdl|attribution)", re.I)
# The transcodes ffmpeg reads well, best first: an MP4 (H.264) where Commons offers one, then VP9 WebM, then VP8.
_CODEC_RANK = (("mp4", 0), ("vp9", 1), ("webm", 2))


def _commons_tags(title: str, meta: dict[str, Any]) -> str:
    """What a Commons clip shows, in words: its file name, its subject categories and the start of its description
    (only the start: a long description names everything near the place and trips the off-topic words)."""
    from pipeline.post.photos import _text
    name = re.sub(r"\.(webm|ogv|ogg|mp4|mpg|mpeg|mov)$", "", title.removeprefix("File:"), flags=re.I)
    cats = [c for c in _text((meta.get("Categories") or {}).get("value", "")).split("|")
            if c.strip() and not _COMMONS_META_CAT.search(c)]
    desc = _text((meta.get("ImageDescription") or {}).get("value", ""))[:200]
    obj = _text((meta.get("ObjectName") or {}).get("value", ""))
    return " ".join(re.sub(r"[_\-–,.;:()]+", " ", x) for x in (name, obj, " ".join(cats), desc) if x).strip()


def _commons_files(info: dict[str, Any]) -> list[dict[str, Any]]:
    """The clip's playable files in pick_file's shape: one per height (the transcode ffmpeg reads best), plus the
    original when it is itself a WebM or MP4 of a size no transcode has."""
    best: dict[int, tuple[int, dict]] = {}
    for d in info.get("derivatives") or []:
        typ, key, src = str(d.get("type") or ""), str(d.get("transcodekey") or ""), d.get("src")
        wd, ht = int(d.get("width") or 0), int(d.get("height") or 0)
        if not src or not wd or "mjpeg" in key or "theora" in typ or "ogg" in typ or not key:
            continue
        rank = next((r for k, r in _CODEC_RANK if k in key.lower() or k in typ.lower()), None)
        if rank is None:
            continue
        f = {"file_type": "video/mp4" if "mp4" in typ else "video/webm", "width": wd, "height": ht, "link": src,
             "size": int(d.get("bandwidth") or 0)}
        if ht not in best or rank < best[ht][0]:
            best[ht] = (rank, f)
    files = [f for _, f in best.values()]
    orig, mime = info.get("url"), str(info.get("mime") or "")
    if orig and mime in ("video/webm", "video/mp4") and int(info.get("height") or 0) not in best:
        files.append({"file_type": mime, "width": int(info.get("width") or 0), "height": int(info.get("height") or 0),
                      "link": orig, "size": int(info.get("size") or 0)})
    return files


def commons_video_search(query: str, key_unused: str = "", http=requests, per_page: int = 30,
                         min_width: int = COMMONS_MIN_WIDTH, min_seconds: float = COMMONS_MIN_SECONDS) -> list[dict[str, Any]]:
    """Wikimedia Commons videos for a search, in the stock hit shape (see pick_file) with the credit fields a Commons
    photo carries (provider, title, licence, author, page url). Needs no key. Kept only: a reusable licence, a
    landscape original at least `min_width` wide and `min_seconds` long, every Gulf place the search names in the
    file's title or categories, and as many of the search's words in its title, categories or description as
    relevance() asks of any hit's tags. A 429 or a timeout
    gives no hits for this search, never an error that could stop a render."""
    from pipeline.post.photos import _get, _text, reusable
    params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": per_page,
              "gsrsearch": f"{query[:200]} filetype:video", "prop": "videoinfo",
              "viprop": "url|size|mime|mediatype|extmetadata|derivatives"}
    try:
        data = _get(http, params, tries=2) or {}
    except Exception as exc:  # noqa: BLE001 — Commons busy or unreachable: Pixabay's hits still stand
        log.info("Commons video search «%s» skipped: %s", query, str(exc)[:160])
        return []
    q = _words(query)
    qs, places = {_stem(w) for w in q}, q & GULF_PLACES
    out = []
    for p in sorted((data.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0)):
        info = (p.get("videoinfo") or p.get("imageinfo") or [{}])[0]
        if str(info.get("mediatype") or "VIDEO").upper() != "VIDEO":
            continue
        meta = info.get("extmetadata") or {}
        lic = _text((meta.get("LicenseShortName") or {}).get("value", ""))
        wd, ht = int(info.get("width") or 0), int(info.get("height") or 0)
        secs = float(info.get("duration") or 0)
        if not reusable(lic) or wd < min_width or wd < ht or (secs and secs < min_seconds):
            continue
        title = str(p.get("title") or "")
        tags = _commons_tags(title, meta)
        words = _words(tags)
        # the place must be the file's subject: named in its title or categories, not only in passing in the
        # description (a Kuwait Towers clip "on the way back from Dubai" is not Dubai); the rest of the search may
        # match anywhere, as relevance() asks of any stock hit's tags
        named = _words(_commons_tags(title, {k: meta[k] for k in ("Categories", "ObjectName") if k in meta}))
        if places - named or len(qs & {_stem(w) for w in words}) < min(2, len(qs)):
            continue
        files = _commons_files(info)
        if not files:
            continue
        page = str(info.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{title.replace(' ', '_')}")
        author = _text((meta.get("Artist") or {}).get("value", "")) or "unknown"
        out.append({"id": f"commons_{p.get('pageid')}", "duration": secs, "animation": False, "tags": tags,
                    "width": max(f["width"] for f in files), "url": page,
                    "user": {"name": author, "url": page}, "video_files": files,
                    "provider": COMMONS_PROVIDER, "title": title, "license": lic})
    return out


def commons_video_by_id(pid: str, key_unused: str = "", http=requests) -> list[dict[str, Any]]:
    """One Commons clip by its id ("commons_<pageid>"), for a pinned or kept clip; [] when it is gone or unreachable.
    Its licence and size are checked again (a file's licence can change)."""
    from pipeline.post.photos import _get, _text, reusable
    params = {"action": "query", "format": "json", "pageids": pid.removeprefix("commons_"), "prop": "videoinfo",
              "viprop": "url|size|mime|mediatype|extmetadata|derivatives"}
    try:
        data = _get(http, params, tries=2) or {}
    except Exception as exc:  # noqa: BLE001
        log.info("Commons clip %s not fetched: %s", pid, str(exc)[:160])
        return []
    out = []
    for p in (data.get("query") or {}).get("pages", {}).values():
        info = (p.get("videoinfo") or p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        lic = _text((meta.get("LicenseShortName") or {}).get("value", ""))
        files = _commons_files(info)
        if not reusable(lic) or not files:
            continue
        title = str(p.get("title") or "")
        page = str(info.get("descriptionurl") or "")
        out.append({"id": f"commons_{p.get('pageid')}", "duration": float(info.get("duration") or 0), "animation": False,
                    "tags": _commons_tags(title, meta), "width": max(f["width"] for f in files), "url": page,
                    "user": {"name": _text((meta.get("Artist") or {}).get("value", "")) or "unknown", "url": page},
                    "video_files": files, "provider": COMMONS_PROVIDER, "title": title, "license": lic})
    return out


# (environment variable with the key, search). None: the provider needs no key (Commons). A keyless provider joins
# the providers that have a key and never stands alone: with no stock key at all (the Mac, a keyless draft) a render
# keeps its old behaviour (GitHub's recorded answers, or the house shot), so nothing new reaches the network there.
PROVIDERS = {"pixabay": ("PIXABAY_API_KEY", pixabay_search), "pexels": ("PEXELS_API_KEY", pexels_search),
             "commons": (None, commons_video_search)}


def clip_by_id(pid: str):
    """The by-id lookup for a pinned or kept clip of any provider that has one (Pixabay with its key, Commons)."""
    if pid.startswith("commons_"):
        return commons_video_by_id(pid)
    if pid.startswith("pixabay_") and os.environ.get("PIXABAY_API_KEY"):
        return pixabay_by_id(pid, os.environ["PIXABAY_API_KEY"])
    return []


def clip_provider(meta: dict[str, Any], fallback: str) -> str:
    """The library one clip came from, for its credit: a Commons clip is credited as a Commons photo is; with several
    providers asked at once, each clip names its own ("pixabay", never "pixabay+commons")."""
    if meta.get("provider"):
        return str(meta["provider"])
    cid = str(meta.get("id") or "")
    if "+" in fallback:
        for name in fallback.split("+"):
            if cid.startswith(name + "_"):
                return name
    return fallback


def stock_search(cfg: dict[str, Any]):
    """(provider name, search(query)) over every configured provider with a key, in order, else None. Each
    provider's hits follow the one before it, so the first stays preferred and the next one fills in where it
    has nothing usable (founder 2026-12-15: "increase real videos"; Pixabay alone ran out once clips used by
    earlier episodes are never repeated). A provider that errors is skipped for that search. A provider that needs
    no key (Commons) is asked only alongside one that has a key."""
    order = cfg.get("visuals", {}).get("stock", {}).get("providers", ["pixabay", "pexels"])
    live = [(name, fn, os.environ.get(env, "") if env else "") for name in order
            for env, fn in [PROVIDERS.get(name, ("", None))] if fn and (env is None or os.environ.get(env or "", ""))]
    if not any(PROVIDERS[name][0] for name, _, _ in live):
        return None
    if len(live) == 1:
        name, fn, key = live[0]
        return name, (lambda q, fn=fn, key=key: fn(q, key))

    def search(q: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for name, fn, key in live:
            try:
                out += fn(q, key)
            except Exception as exc:  # noqa: BLE001 — the other provider still answers
                log.warning("Stock search %s failed for %r: %s", name, q, exc)
        return out
    return "+".join(n for n, _, _ in live), search


# Off-brand subjects the W45 preview showed (a mermaid, strawberries, a bicycle wheel): a hit tagged
# with any of these is dropped unless the query itself asks for it.
# Founder rule 2026-11-15: every number on screen is ours and vetted. Stock that shows figures (charts,
# dashboards, tickers) carries numbers nobody checked, so it is never used, even when the shot asks for it.
NO_FIGURES = {
    "chart", "charts", "graph", "graphs", "statistics", "stats", "infographic", "dashboard", "diagram",
    "ticker", "numbers", "percent", "percentage", "report", "analytics", "counter", "countdown", "trading",
    # W46-en: a bar chart with made-up totals reached the edit under the tags "hud, data, interface"
    "bar", "bars", "histogram", "hud", "interface", "finance", "financial", "economy", "growth", "spreadsheet",
}

OFF_TOPIC = {
    # green-screen and social-media "subscribe / share" overlays (a chroma-key ninja reached W45's Shorts)
    # W46-en: a German flag, a spaceship cockpit, cartoon clouds, a barcode, a walking stick figure
    "flag", "flags", "germany", "spaceship", "cockpit", "spacecraft", "clouds", "sky", "barcode", "stickman", "figure",
    "skyline", "cityscape", "manhattan", "newyork", "icons", "icon", "apps", "logo", "logos", "social",
    "candle", "candles", "spa", "bedroom", "interior", "relax", "relaxation", "cozy",
    # "green" left this list on 2026-12-12 (founder): as a tag it is mostly a colour (132 clips dropped across 30
    # W50 searches, measured with scripts/stock_diag.py); a real key plate is caught by keyed(), which looks at
    # the downloaded clip's pixels.
    "greenscreen", "chroma", "chromakey", "keying", "subscribe", "share", "like", "button", "youtube",
    "youtuber", "instagram", "tiktok", "notification", "bell", "ninja", "cartoon",
    "mermaid", "fantasy", "fairy", "angel", "unicorn", "dragon", "witch", "magic", "princess",
    "strawberry", "strawberries", "fruit", "fruits", "food", "cake", "coffee", "drink", "cooking", "vegetable",
    "flower", "flowers", "rose", "tree", "trees", "forest", "nature", "garden", "beach", "sea", "ocean",
    "sunset", "landscape", "mountain", "waterfall", "snow", "rain", "grass", "leaf", "leaves",
    "woman", "women", "man", "men", "girl", "boy", "child", "children", "baby", "people", "person", "face",
    "portrait", "couple", "family", "model", "wedding", "love", "heart", "christmas",
    "cat", "dog", "animal", "animals", "bird", "fish", "horse", "butterfly", "insect",
    "bicycle", "bike", "car", "wheel", "sport", "football", "dance", "fashion",
}
# Rejected even when the shot's own search asks for them (W48-en: an alien, the moon, a rocket, a lantern, a
# kaleidoscope and an "on air" desk reached a news episode; founder 2026-11-28: "it has nothing to do with the video").
# Bump when the footage rules change (NEVER words, relevance), so cached stock picks are chosen again.
STOCK_RULES = "2026-12-01b"

NEVER = {
    "alien", "aliens", "ufo", "extraterrestrial", "humanoid", "moon", "lunar", "planet", "planets", "galaxy",
    "nebula", "universe", "cosmos", "cosmic", "astronaut", "astronomy", "rocket", "rockets", "spaceship", "shuttle",
    "launch", "orbit", "satellite", "space", "lantern", "lamp", "kaleidoscope", "mandala", "ornament", "pattern",
    "microphone", "mic", "podcast", "radio", "air", "broadcast", "horror", "zombie", "monster", "skull", "ghost",
    "halloween", "smoke", "fire", "explosion", "religion", "religious", "mosque", "church", "temple",
    # 2026-11-30 explainer drafts: Arabic religious calligraphy behind "language" lines (twice), cartoon students,
    # a chalkboard moon, a green "matrix" rain, a "LOADING" game screen
    "calligraphy", "islam", "islamic", "quran", "koran", "bismillah", "allah", "ramadan", "eid", "prayer", "muslim",
    "arabesque", "anime", "cartoon", "manga", "chalkboard", "blackboard", "chalk", "matrix", "loading", "game",
    # 2026-11-30 second drafts: a national flag (Yemen) behind an energy line, a grey 3D mannequin, retro synthwave
    "flag", "flags", "mannequin", "synthwave", "retro", "cassette",
    # UAE Paper draft 2026-11-30: a "Happy Birthday" title, a cartoon hen, weekday text, a suitcase, a statue, a
    # silhouette, a neon "time for video" sign, a gold star, a fuel-gauge HUD with numbers
    "birthday", "celebration", "party", "chicken", "hen", "rooster", "calendar", "weekday", "suitcase", "luggage",
    "statue", "sculpture", "silhouette", "neon", "clapperboard", "movie", "cinema", "star", "stars", "fuel", "gauge",
    "speedometer", "hud",
    # UAE draft 2026-12-01: a "Page Rank" SEO title under a line about the AI council
    "seo", "rank", "ranking", "pagerank", "website", "webpage", "browser",
}
_STOP = {"a", "an", "the", "of", "in", "on", "and", "with", "to", "for", "at", "by", "from", "light", "view", "close", "up"}


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]+", text.lower()) if w not in _STOP and len(w) > 1}


_SPELLING = {"centre": "center", "centres": "centers", "colour": "color", "colours": "colors"}   # tags are US-spelled


def _stem(w: str) -> str:
    w = _SPELLING.get(w, w)
    return w[:-1] if len(w) > 3 and w.endswith("s") else w


# A clip that shows a named country (a map, a flag, a skyline) only goes where the line asks for that country
# (2026-11-30, Sovereign AI draft: a map of India behind the US export rules). Gulf places are what the series
# asks for, so they are not on this list.
COUNTRIES = {
    "india", "indian", "china", "chinese", "russia", "russian", "japan", "japanese", "korea", "korean", "pakistan",
    "bangladesh", "brazil", "mexico", "canada", "australia", "germany", "german", "france", "french", "italy",
    "spain", "britain", "british", "england", "london", "europe", "european",
    "indonesia", "thailand", "vietnam", "philippines", "nigeria", "kenya", "ukraine", "israel", "iran", "flag", "flags",
}


# A search that names a Gulf place only takes a clip tagged with that place (2026-12-01: "Dubai financial district
# towers", "Kuwait City towers at sunset" and "Dubai government office building" brought European towns, a Kyiv
# square and a lakeside TV tower, tagged only "city, towers, dusk").
GULF_PLACES = {
    "dubai", "abu", "dhabi", "uae", "emirates", "sharjah", "riyadh", "jeddah", "dammam", "neom", "saudi", "doha",
    "qatar", "kuwait", "bahrain", "manama", "muscat", "oman", "gulf",
}


# A search that asks for a city view, or for people at work, is asking for the tags such clips always carry
# (2026-12-12, measured on the W50 draft with scripts/stock_diag.py: "Dubai skyline" returned 31 Dubai clips and
# kept 2, the rest dropped for "cityscape", "sky" or "sea"; "retail staff using a tablet" kept 1 of 40, the staff
# clips dropped for "woman". 15 of 59 stock shots became a plain backdrop). Only OFF_TOPIC gives way, and only for
# that search: NEVER, NO_FIGURES, COUNTRIES and the Gulf-place rule stand as they were.
CITY_ASK = {"skyline", "cityscape", "city", "tower", "towers"}
CITY_TAGS = {"cityscape", "skyline", "sky", "clouds", "sunset", "landscape", "sea", "ocean"}
PEOPLE_ASK = {"staff", "team", "teams", "people", "person", "worker", "workers", "employee", "employees",
              "researcher", "researchers", "engineer", "engineers", "customer", "customers", "hand", "hands"}
PEOPLE_TAGS = {"woman", "women", "man", "men", "people", "person"}


def asked_for(query_words: set[str]) -> set[str]:
    """The off-topic tags this search itself asks for (a skyline search wants "cityscape")."""
    return (CITY_TAGS if query_words & CITY_ASK else set()) | (PEOPLE_TAGS if query_words & PEOPLE_ASK else set())


def relevance(query: str, tags: str) -> int | None:
    """How many of the query's words a hit's tags share; None when the hit must be rejected
    (no shared word, or an off-topic subject the query did not ask for)."""
    q, t = _words(query), _words(tags)
    if (t & OFF_TOPIC) - q - asked_for(q) or t & NO_FIGURES or t & NEVER or (t & COUNTRIES) - q:
        return None
    if q & GULF_PLACES and not (q & GULF_PLACES) & t:
        return None
    qs, ts = {_stem(w) for w in q}, {_stem(w) for w in t}
    score = len(qs & ts)
    # A search of three or more words needs two of them in the tags: one shared word put a DNA helix under a
    # research institute, grass and a login screen under Arabic AI lines (2026-12-01 drafts). A two-word search
    # needs both (2026-12-12, W50-en: "retail tablet" took pills, "shop staff" a musical staff, "graphics card" a
    # "thank you" card, "cell tower" blood cells: the one shared word was the other meaning).
    return score if score >= min(2, len(qs)) else None


def keyed(clip: Path, share: float = 0.2) -> bool:
    """True when a clip is a chroma-key plate: in any of three sampled frames, more than `share` of the
    pixels are saturated key green. Tags do not say so reliably. (Blue is not tested: blue glows are the
    house look and would be rejected with it.)"""
    import numpy as np
    for at in ("0.5", "2", "4"):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", at, "-i", str(clip), "-frames:v", "1",
                            "-vf", "scale=64:36", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
        if r.returncode != 0 or len(r.stdout) < 64 * 36 * 3:
            continue
        px = np.frombuffer(r.stdout[: 64 * 36 * 3], dtype=np.uint8).reshape(-1, 3).astype(int)
        red, green, blue = px[:, 0], px[:, 1], px[:, 2]
        g = (green > 150) & (green > red * 1.6) & (green > blue * 1.6)
        if g.mean() > share:
            return True
        # a white or pale plate (W46-en: white network, flat illustration, pale dashboard) breaks the
        # dark house look as badly as a key plate does
        if (px.min(axis=1) > 170).mean() > 0.45:
            return True
        # ...and so does a bright one of any colour (W46-en: pale teal squares, a flat desk illustration)
        if (0.299 * red + 0.587 * green + 0.114 * blue).mean() > 135:
            return True
    return False


def media_cache(kind: str) -> Path:
    """Downloaded stock clips and photos, kept across runs (the render job restores it with actions/cache).
    Files are named by provider clip id, so any week can reuse them. MEDIA_CACHE, else ~/.cache/ai-youtube."""
    root = Path(os.environ.get("MEDIA_CACHE") or Path.home() / ".cache" / "ai-youtube")
    d = root / kind
    d.mkdir(parents=True, exist_ok=True)
    return d


def stock_pins(out_dir: Path) -> dict[str, list[str]]:
    """reviewed/<week>/stock_pins.json — the approved render's stock_used.json: each shot keeps the clip the founder
    approved (2026-11-22: a re-render re-searched Pixabay and swapped 9 of 59 clips). Search text → ids in order."""
    import json
    f = ROOT / "reviewed" / out_dir.name / "stock_pins.json"
    pins: dict[str, list[str]] = {}
    for row in (json.loads(f.read_text(encoding="utf-8")) if f.exists() else []):
        pins.setdefault(" ".join(str(row["search"]).lower().split()), []).append(str(row["id"]))
    return pins


def last_picks(out_dir: Path) -> dict[str, list[str]]:
    """The last render's stock_used.json (it comes with the week's artifact): search text → ids in order. A re-render
    keeps those clips (2026-12-08: Pixabay answered one search differently 20 minutes later, so a shot changed clip
    and the segment render re-encoded two sections it could have kept)."""
    import json
    f = out_dir / "stock_used.json"
    picks: dict[str, list[str]] = {}
    for row in (json.loads(f.read_text(encoding="utf-8")) if f.exists() else []):
        if row.get("id") and row.get("search"):
            picks.setdefault(" ".join(str(row["search"]).lower().split()), []).append(str(row["id"]))
    return picks


def next_pin(query: str, pins: dict[str, list[str]], last: dict[str, list[str]], used: set[str]) -> tuple[str | None, str]:
    """The clip a stock shot should take before any search: the approved pin first, then the clip the last render
    gave this search, unless that one has since been blocked or shown by another episode (`used`)."""
    key = " ".join(query.lower().split())
    if pins.get(key):
        return pins[key].pop(0), "pinned"
    while last.get(key):
        pid = last[key].pop(0)
        if pid not in used:
            return pid, "kept from the last render"
    return None, ""


def pixabay_by_id(pid: str, key: str) -> list[dict[str, Any]]:
    return _pixabay("", key, 3, "all", ident=pid.removeprefix("pixabay_"))


# ── Recorded stock answers, for the render on the founder's Mac (2026-12-11) ──────────────────────────────────────
# The Mac has no stock key (no API keys on the laptop). Phase prepare, on GitHub, asks Pixabay every search the
# week's shots can make and every pinned or last-picked clip id, and keeps the answers (with each clip's file links)
# in output/<week>/stock_index.json. The Mac's render reads those answers instead of asking, so it chooses the clips
# exactly as a render asking at that moment would, and downloads them from the links. A search it has no answer for
# stops the render: it never quietly becomes a house shot.
def stock_queries(script: str, cfg: dict[str, Any]) -> list[str]:
    """Every search a render of this directed script can make: the stock and generated shots' terms, the house
    stock the shot plan may add (visuals._less_face, _cap_cards) and, when allowed, the broader searches."""
    from pipeline.post.visuals import HOUSE_EXTRA
    from pipeline.script_format import extract_shots
    from pipeline.scripting.director import HOUSE_STOCK
    qs = [m.payload for m in extract_shots(script) if m.kind in ("stock", "generated") and m.payload]
    qs += list(HOUSE_STOCK) + list(HOUSE_EXTRA)
    if cfg.get("visuals", {}).get("stock", {}).get("broader_search", False):
        qs += [b for q in list(qs) for b in broader_queries(q)]
    return list(dict.fromkeys(qs))


def _norm(q: str) -> str:
    return " ".join(str(q).lower().split())


def write_stock_index(script: str, cfg: dict[str, Any], out_dir: Path, search=None, by_id=None) -> Path:
    """Phase prepare: the answers to every search and clip id this week's render can ask, in stock_index.json.
    A search that fails fails the phase (an empty answer would quietly turn a shot into a house shot on the Mac)."""
    if search is None:
        found = stock_search(cfg)
        if not found:
            raise RuntimeError("no stock key (PIXABAY_API_KEY or PEXELS_API_KEY): the stock answers cannot be recorded")
        provider, search = found
    else:
        provider = "test"
    by_commons = by_id or commons_video_by_id      # a kept Commons clip needs no key
    if by_id is None and os.environ.get("PIXABAY_API_KEY"):
        by_id = lambda pid: pixabay_by_id(pid, os.environ["PIXABAY_API_KEY"])  # noqa: E731
    searches = {q: search(q) for q in stock_queries(script, cfg)}
    ids: dict[str, list] = {}
    wanted = [i for row in (*stock_pins(out_dir).values(), *last_picks(out_dir).values()) for i in row]
    for pid in dict.fromkeys(wanted):
        if pid.startswith("pixabay_") and by_id is not None:
            ids[pid] = by_id(pid)
        elif pid.startswith("commons_") and "commons" in cfg.get("visuals", {}).get("stock", {}).get("providers", []):
            ids[pid] = by_commons(pid)
    f = out_dir / "stock_index.json"
    f.write_text(json.dumps({"version": 1, "rules": STOCK_RULES, "provider": provider, "searches": searches,
                             "ids": ids}, ensure_ascii=False), encoding="utf-8")
    log.info("Stock answers recorded for the local render: %d searches, %d clip ids → %s", len(searches), len(ids), f.name)
    return f


def offline_stock(out_dir: Path):
    """(provider, search(query), by_id(pid)) from the week's stock_index.json; a query or id it does not hold stops
    the local render (pipeline/local.py)."""
    from pipeline import local
    f = out_dir / "stock_index.json"
    if not f.exists():
        local.stop(f"no recorded stock answers ({f.name}) for {out_dir.name}", out_dir.name)
    idx = json.loads(f.read_text(encoding="utf-8"))
    if idx.get("rules") != STOCK_RULES:
        local.stop(f"the recorded stock answers were made under other footage rules ({idx.get('rules')}, now "
                   f"{STOCK_RULES})", out_dir.name)
    searches = {_norm(k): v for k, v in (idx.get("searches") or {}).items()}
    ids = idx.get("ids") or {}

    def search(q: str) -> list:
        if _norm(q) not in searches:
            local.stop(f"no recorded stock answer for the search «{q}» (the shots changed after GitHub's prepare run)",
                       out_dir.name)
        return [dict(v) for v in searches[_norm(q)]]

    def by_id(pid: str) -> list:
        if pid not in ids:
            local.stop(f"no recorded answer for the stock clip {pid}", out_dir.name)
        return [dict(v) for v in ids[pid]]
    return str(idx.get("provider") or "pixabay"), search, by_id


def clip_meta(v: dict[str, Any], query: str) -> dict[str, Any]:
    """The record of a picked clip (stock_used.json, the shot cache, the credit). A Commons clip also carries what a
    Commons photo's credit does: provider, file title and licence (CC BY / BY-SA require the attribution)."""
    user = v.get("user") or {}
    meta = {"query": query, "id": v["id"], "url": v.get("url"), "author": user.get("name"), "author_url": user.get("url")}
    meta.update({k: v[k] for k in ("provider", "title", "license") if v.get(k)})
    return meta


def fetch_pinned(pid: str, query: str, cache: Path, used: set[str], by_id, min_width: int) -> tuple[Path, dict] | None:
    """The pinned clip itself, whatever its tags say; None when it can't be fetched (the search then takes over)."""
    if not pid.startswith(("pixabay_", "commons_")):
        return None
    for v in by_id(pid):
        f = pick_file(v, min_width)
        if not f:
            continue
        dest = cache / f"{v['id']}.mp4"
        if not dest.exists():
            cache.mkdir(parents=True, exist_ok=True)
            from pipeline.video.common import download
            download(f["link"], dest)
        used.add(v["id"])
        return dest, clip_meta(v, query)
    return None




def prune_cache(folder: Path, max_bytes: int) -> int:
    """Delete the least recently used files until the folder fits `max_bytes`; the number removed."""
    files = sorted((f for f in Path(folder).rglob("*") if f.is_file()), key=lambda f: f.stat().st_mtime, reverse=True)
    kept, removed = 0, 0
    for f in files:
        kept += f.stat().st_size
        if kept > max_bytes:
            f.unlink(missing_ok=True)
            removed += 1
    return removed


def _ranked(query: str, used: set[str], search, min_seconds: float) -> list[dict[str, Any]]:
    """Unused, relevant hits for the query, best first (see fetch_stock)."""
    scored = []
    for v in search(query):
        if v.get("id") in used:
            continue
        r = relevance(query, v["tags"]) if v.get("tags") else 0
        if r is not None:
            scored.append((r, v))
    # A Commons clip fills in where the keyed libraries have nothing relevant: its long titles and categories share
    # more words with a search than Pixabay's tags do, and would otherwise outrank Pixabay (founder 2026-12-15:
    # Pixabay stays first).
    scored.sort(key=lambda rv: (str(rv[1].get("id", "")).startswith("commons_"), -rv[0],
                                not rv[1].get("animation", False), rv[1].get("duration", 0) < min_seconds,
                                -(rv[1].get("width") or 0)))
    return [v for _, v in scored]


def prefetch_stock(shots: list[tuple[str, float]], cache: Path, used: set[str], search, min_width: int,
                   workers: int = 8, spare: int = 1) -> int:
    """Download, side by side, the clip each (search, seconds) shot will most likely take, plus `spare` more
    per search in case one is a green-screen plate. fetch_stock then finds them on disk. It mirrors
    fetch_stock's order (a repeated search takes the next unused clip) without deciding anything itself:
    a miss or a failure here only means fetch_stock downloads that clip the old way. W47-en: 70 clips one
    after another, about ten minutes of the render. Returns the number downloaded."""
    from concurrent.futures import ThreadPoolExecutor
    from pipeline.video import common

    def ask(q: str):
        try:
            return q, search(q)
        except Exception as exc:  # noqa: BLE001 — fetch_stock asks again and handles it
            log.info("Stock prefetch: search «%s» failed: %s", q, exc)
            return q, None
    queries = list(dict.fromkeys(q for q, _ in shots))
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        found = dict(pool.map(ask, queries))
    sim, todo = set(used), {}
    for q, secs in shots:
        if found.get(q) is None:
            continue
        ranked = [v for v in _ranked(q, sim, lambda _q, r=found[q]: r, secs) if pick_file(v, min_width)]
        for k, v in enumerate(ranked[:1 + spare]):
            if k == 0:
                sim.add(v["id"])
            dest = cache / f"{v['id']}.mp4"
            if not dest.exists():
                todo[dest] = pick_file(v, min_width)["link"]

    def get(item) -> bool:
        dest, link = item
        try:
            common.download(link, dest)
            return True
        except Exception as exc:  # noqa: BLE001
            log.info("Stock prefetch: %s failed: %s", dest.name, exc)
            return False
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        n = sum(pool.map(get, todo.items()))
    log.info("Stock prefetch: %d of %d clips downloaded (%d searches)", n, len(todo), len(queries))
    return n


def fetch_stock(query: str, cache: Path, used: set[str], search, min_width: int, min_seconds: float) -> tuple[Path, dict] | None:
    """Best unused, relevant clip for the query that is long enough; cached on disk by provider id.

    Relevance (tags shared with the query) ranks first, then animation (the house look), then length.
    A hit without tags (a provider that sends none) is kept with the lowest relevance."""
    vids = _ranked(query, used, search, min_seconds)
    for v in vids:
        f = pick_file(v, min_width)
        if not f:
            continue
        dest = cache / f"{v['id']}.mp4"
        if not dest.exists():
            from pipeline.video.common import download
            try:
                download(f["link"], dest)
            except Exception as exc:  # noqa: BLE001
                if not str(v["id"]).startswith("commons_"):
                    raise
                # Wikimedia answers 429 when it is busy: that clip is skipped, the next hit is tried
                log.info("Commons clip %s not downloaded (%s); next hit", v["id"], str(exc)[:160])
                continue
        else:
            os.utime(dest)    # recently used: kept when the shared cache is pruned
        used.add(v["id"])
        if keyed(dest):   # a green-screen or white plate (W45: a ninja, then a pirate flag; W46: white plates)
            log.info("Stock %s rejected: chroma-key green screen", v["id"])
            continue
        return dest, clip_meta(v, query)
    return None


TECH_MOTION_HTML = """<canvas id="c" width="{w}" height="{h}" style="position:absolute;inset:0"></canvas>
<script>
(()=>{{   // own scope: the page is reused, and a second top-level `const` would not run (blank shots, W46-en)
const W={w}, H={h}; let seed={seed};
const rnd=()=>((seed=(seed*1664525+1013904223)>>>0)/4294967296);
const N=120, nodes=[...Array(N)].map(()=>({{x:rnd()*W,y:rnd()*H,vx:(rnd()-.5)*W*.02,vy:(rnd()-.5)*H*.02,p:rnd()*6.28}}));
const pulses=[...Array(24)].map(()=>({{a:Math.floor(rnd()*N),b:Math.floor(rnd()*N),o:rnd()}}));
const ctx=document.getElementById('c').getContext('2d');
window.draw=(t)=>{{
  ctx.clearRect(0,0,W,H);
  const P=nodes.map(n=>({{x:(n.x+n.vx*t+W*2)%W, y:(n.y+n.vy*t+H*2)%H, p:n.p}}));
  const R=Math.min(W,H)*0.24;
  for(let i=0;i<N;i++) for(let j=i+1;j<N;j++){{
    const dx=P[i].x-P[j].x, dy=P[i].y-P[j].y, d=Math.hypot(dx,dy);
    if(d<R){{ctx.strokeStyle=`rgba({line},${{{k}*(1-d/R)}})`;ctx.lineWidth=W/1100;ctx.beginPath();ctx.moveTo(P[i].x,P[i].y);ctx.lineTo(P[j].x,P[j].y);ctx.stroke();}}
  }}
  for(const q of P){{const a=.45+.35*Math.sin(t*2+q.p);ctx.fillStyle=`rgba({dot},${{a}})`;ctx.beginPath();ctx.arc(q.x,q.y,W/620,0,6.29);ctx.fill();}}
  for(const u of pulses){{const A=P[u.a],B=P[u.b],k=((t*.35+u.o)%1);
    ctx.fillStyle='rgba({pulse},.9)';ctx.beginPath();ctx.arc(A.x+(B.x-A.x)*k,A.y+(B.y-A.y)*k,W/480,0,6.29);ctx.fill();}}
}};
draw(0);
}})();
</script>"""


# the network's line strength: 0.5 on the dark house ground; a light ground shows lines darker, so they are fainter
MOTION_ALPHA = {False: "0.5", True: "0.35"}


def _seed(text: str) -> int:
    import zlib
    return zlib.crc32(text.encode("utf-8")) or 1


def backdrop_html(seed: str, w: int, h: int, theme: Theme | None = None) -> str:
    """The no-footage fallback: a branded motion backdrop, varied by the shot's search terms so two
    fallbacks in one episode do not look identical. No text: it never claims to show anything."""
    import random
    t = theme or HOUSE
    line, dot = (t.accent, t.quiet) if t.light else (GOLD, SAND)
    rnd = random.Random(seed)
    paths = []
    for _ in range(5):
        y0, y1, y2 = (rnd.uniform(0.15, 0.85) * h for _ in range(3))
        paths.append(f'<path d="M -50 {y0:.0f} C {w * 0.35:.0f} {y1:.0f}, {w * 0.65:.0f} {y2:.0f}, {w + 50} {rnd.uniform(0.2, 0.8) * h:.0f}" '
                     f'stroke="{line}" stroke-opacity="{rnd.uniform(0.12, 0.35):.2f}" stroke-width="{rnd.uniform(1.5, 4):.1f}" fill="none"/>')
    dots = "".join(f'<circle cx="{rnd.uniform(0, w):.0f}" cy="{rnd.uniform(0, h):.0f}" r="{rnd.uniform(1, 3.5):.1f}" '
                   f'fill="{dot}" fill-opacity="{rnd.uniform(0.15, 0.5):.2f}"/>' for _ in range(70))
    glow = f"radial-gradient(60% 50% at {rnd.uniform(20, 80):.0f}% {rnd.uniform(25, 75):.0f}%,rgba({t.motion_pulse},{'0' if t.light else '.16'}) 0%,transparent 70%)"
    body = f'<div style="position:absolute;inset:0;background:{glow}"></div><svg width="{w}" height="{h}" style="position:absolute;inset:0">{"".join(paths)}{dots}</svg>'
    return _page(body, w, h, theme=t)


# ── Episode assets ───────────────────────────────────────────────────────────
def own_clips(out_dir: Path) -> dict[str, list[str]]:
    """Clips we generated ourselves for this week (HeyGen video models), by the shot's search text:
    reviewed/<week>/visuals.yaml, `"<the words after 'stock' in the [Visual] line>": [url, ...]`.
    They are used before any stock search, one per shot in order; when a shot's list runs out the
    search takes over."""
    import yaml
    f = ROOT / "reviewed" / out_dir.name / "visuals.yaml"
    if not f.exists():
        return {}
    data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    return {" ".join(str(k).lower().split()): [v] if isinstance(v, str) else list(v or []) for k, v in data.items()}


def library_clips(path: Path | None = None) -> list[tuple[str, str]]:
    """Our own generated clips (config/clip_library.yaml), as (description, url) in file order."""
    import yaml
    path = path or ROOT / "config" / "clip_library.yaml"
    if not path.exists():
        return []
    data = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("clips") or {}
    return [(str(k), str(u)) for k, u in data.items() if str(u).startswith("http")]


def library_catalog(path: Path | None = None) -> dict[str, dict]:
    """The library catalogue (broll/catalog.yaml) by link: each clip's entry under its `url` and its `source_url`
    (a HeyGen clip's original link, which older weeks' visuals.yaml still use)."""
    import yaml
    path = path or ROOT / "broll" / "catalog.yaml"
    if not path.exists():
        return {}
    out: dict[str, dict] = {}
    for e in (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("clips") or []:
        for f in ("source_url", "url_1080", "url"):
            if e.get(f):
                out[str(e[f])] = e
    return out


def library_violet(key: str, url: str, info: dict[str, dict]) -> bool:
    """A clip made in the house violet: its key says so, or the catalogue gives it the violet ground (every clip made
    in code, 2026-12-12). Every theme takes these (founder 2026-12-13, paper option C): on a light theme they play
    only as a full-screen shot (stock_clip fills the frame), never framed or inset on the paper."""
    return "violet" in key.lower() or (info.get(url) or {}).get("ground") == "violet"


# A clip whose measured mean brightness (catalogue `luma`, 0-255, scripts/broll_catalog.py --measure-luma) is under this
# is dark: night scenes, studios, server halls. On the paper theme it plays only as a full-screen shot (founder
# 2026-12-16), like the clips made on the house violet ground (2026-12-13).
DARK_LUMA = 70.0


def library_dark(key: str, url: str, info: dict[str, dict]) -> bool:
    """A dark clip: made on the house violet ground (library_violet), or measured darker than DARK_LUMA. On a light
    theme it plays only full-screen (stock_clip fills the frame), never framed or inset on the paper. The 17 clips made
    in code were the only ones marked until 2026-12-16; the Blender and HeyGen night scenes are now marked by
    measurement (the agent training room 14, the Qatar bay 25 of 255)."""
    if library_violet(key, url, info):
        return True
    luma = (info.get(url) or {}).get("luma")
    return isinstance(luma, (int, float)) and luma < DARK_LUMA


# Words of a library key that describe its look, or name no subject on their own ("data" in "data center", "AI"): a
# stock search and a clip share a subject only through the other words (2026-12-12, library-first stock shots).
LIBRARY_LOOK = {"data", "blue", "violet", "gold", "golden", "cyan", "magenta", "orange", "amber", "pink", "white", "dark",
                "glowing", "glow", "bright", "lit", "lights", "animation", "animated", "digital", "background", "abstract",
                "ai", "technology", "tech", "concept", "night", "motion", "over", "under", "into", "inside", "through",
                "across", "around", "beside", "large", "long", "small", "one"}


def _key_words(t: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", t.lower()))


def library_wins(payload: str, why: str, served: set[str], named: set[str]) -> bool:
    """Does our library clip beat the stock clip `next_pin` offered (`why`)? Yes for a search that names a library clip
    by its key, or that already showed one (the second part of a long shot), unless the founder pinned the stock clip
    by hand. A clip the last render merely kept for that search never wins: it brought the Golden Gate back under a
    Saudi line twice (W51 drafts, 2026-12-14)."""
    return why != "pinned" and (payload in served or payload in named)


def named_clips(payloads: list[str], lib: list[tuple[str, str]]) -> set[tuple[str, str]]:
    """The library clips that some stock shot asks for by their exact key."""
    asked = {_key_words(p) for p in payloads}
    return {c for c in lib if _key_words(c[0]) in asked}


def unreserved(payload: str, lib: list[tuple[str, str]], reserved: set[tuple[str, str]]) -> list[tuple[str, str]]:
    """The library clips this search may take: every one but those another shot asks for by key. 2026-12-22: a loose
    desert search took the campus clip before the shot that named it, which then went blank (S2E3 draft)."""
    asked = _key_words(payload)
    return [c for c in lib if c not in reserved or _key_words(c[0]) == asked]


def library_also(path: Path | None = None) -> dict[str, list[str]]:
    """The other searches each clip answers (catalogue `also`), by link. 2026-12-21: «microchip close-up under light»
    and «semiconductor wafer in a cleanroom» found nothing and became cards while we owned a chip macro and a wafer
    clip: one subject word is never enough for library_pick, and the key called the same thing by another name."""
    return {u: [str(a) for a in e.get("also") or []] for u, e in library_catalog(path).items() if e.get("also")}


def library_pick(payload: str, lib: list[tuple[str, str]], by_key_only: set[str] = frozenset(),
                 also: dict[str, list[str]] | None = None) -> tuple[str, str] | None:
    """The library clip a stock shot should take before any search, or None.

    A shot that names a clip by its key (the director may ask for one: [Visual: stock <key>]) takes it. Otherwise the
    clip whose key shares the most subject words with the search, when they share at least two and at least half of
    the search's own subject words; colours, light and "animation" do not count (LIBRARY_LOOK), and relevance()'s
    rejections (off-topic words, a named country or Gulf place the clip does not show) still apply. Ties go to the
    earlier clip in the catalogue. Before that, a search the catalogue lists under a clip (`also`, see library_also)
    takes that clip. A clip whose link is in `by_key_only` (catalogue `by_key_only: true`: it shows one
    event, such as an outage or a breach) is taken only when asked for by its key."""
    import math
    words = lambda t: " ".join(re.findall(r"[a-z0-9]+", t.lower()))   # noqa: E731
    asked = words(payload)
    for c in lib:
        if words(c[0]) == asked:
            return c
    q = {_stem(w) for w in _words(payload) if w not in LIBRARY_LOOK}
    # A search the catalogue lists under a clip (`also`): every subject word of the listed phrase is in the search,
    # and they are at least half of the search's own. The longest listed phrase wins, then the earlier clip.
    also = library_also() if also is None else also
    named, most = None, 0
    for c in lib:
        if c[1] in by_key_only:
            continue
        for phrase in also.get(c[1], ()):
            a = {_stem(w) for w in _words(phrase) if w not in LIBRARY_LOOK}
            if a and a <= q and len(a) >= math.ceil(len(q) / 2) and len(a) > most:
                named, most = c, len(a)
    if named:
        return named
    need = max(2, math.ceil(len(q) / 2))
    best, top = None, 0
    for c in lib:
        if c[1] in by_key_only or relevance(payload, c[0]) is None:
            continue
        score = len(q & {_stem(w) for w in _words(c[0]) if w not in LIBRARY_LOOK})
        if score >= need and score > top:
            best, top = c, score
    return best


def own_clip(payload: str, own: dict[str, list[str]], cache: Path) -> Path | None:
    urls = own.get(" ".join(payload.lower().split()))
    if not urls:
        return None
    url = urls.pop(0)
    cache.mkdir(parents=True, exist_ok=True)
    dest = cache / (hashlib.sha1(url.split("?")[0].encode()).hexdigest()[:16] + ".mp4")
    if not dest.exists():
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        dest.write_bytes(r.content)
    return dest


def shot_cache_key(kind: str, payload: str, rep: int, w: int, h: int, fps: int, theme_name: str,
                   photos_dir: Path) -> str:
    """The shot cache key (card_cache/<key>.mp4) for a stock, generated or photo shot. A photo carries its name plate,
    drawn in the theme, so a change of theme makes it again. An episode's own photo (`Local:<file>`) is also keyed by
    the file's bytes: a photo replaced under the same name is made again (GITEX 2026-12-12, the My View photo)."""
    key: tuple = ("shot", kind, payload, rep, w, h, fps) + ((theme_name,) if kind == "photo" else ())
    if kind == "photo" and payload.startswith("Local:"):
        name = photo_parts(payload)[0].removeprefix("Local:").strip()
        f = photos_dir / name if name and Path(name).name == name else None
        if f and f.is_file():
            key += (hashlib.sha256(f.read_bytes()).hexdigest(),)
    return hashlib.sha256(repr(key).encode()).hexdigest()[:24]


def card_key(key_parts: tuple, w: int, h: int, fps: int, theme: Theme = HOUSE) -> str:
    """The card cache key (card_cache/<key>.mp4): the card's content, the picture size and the theme. The house
    key keeps its old form, so the weekly show's kept cards stay valid."""
    parts = (key_parts, w, h, fps) if theme.name == "house" else (key_parts, w, h, fps, "theme", theme.name)
    from pipeline import language
    if theme.arabic_mark(language._current):   # the corner name is Arabic: cards kept with the English one are drawn again
        parts = (*parts, "mark", *theme.mark("ar"))
    if not CARD_DRIFT:   # still cards (2026-12-06): clips kept from the drifting hold are drawn again
        parts = (*parts, "hold", "still")
    return hashlib.sha256(repr(parts).encode()).hexdigest()[:24]


def build(shots: list, items: list[NewsItem], cfg: dict[str, Any], out_dir: Path) -> tuple[dict[int, Path], list[dict]]:
    """A clip for every non-face shot that can be made; missing ones fall back to the face."""
    lang = cfg.get("language", "ar")
    heads_ar = headlines_ar(out_dir) if lang == "ar" else {}
    v = cfg.get("visuals", {})
    w, h, fps = int(v.get("width", 1920)), int(v.get("height", 1080)), int(v.get("fps", 30))
    work = out_dir / "visuals"
    work.mkdir(parents=True, exist_ok=True)
    by_id = {i.id: i for i in items}
    search = stock_search(cfg)
    from pipeline import local
    by_clip_id = clip_by_id if search else None     # a pinned or kept Pixabay or Commons clip, fetched by its id
    if search is None and local.on() and any(s.mode != "face" and s.kind in ("stock", "generated") for s in shots):
        # the founder's Mac: GitHub's recorded answers, never a quiet house shot
        provider, offline_search, by_clip_id = offline_stock(out_dir)
        search = (provider, offline_search)
    from pipeline.timing import TIMER
    stock_dir, photo_dir = media_cache("stock"), media_cache("photos")
    if search:   # each search is asked once: the prefetch and every shot share the answer
        memo: dict[str, list] = {}

        def _search(q: str, fn=search[1]) -> list:
            if q not in memo:
                memo[q] = fn(q)
            return memo[q]
        search = (search[0], _search)
    # Clips a review rejected by eye (figures on screen, off-topic picture): never picked again.
    used: set[str] = {str(i) for i in v.get("stock", {}).get("blocklist", [])}
    # Clips other episodes already showed (founder 2026-11-28: "repetition across the previous ones"); the Arabic
    # and English cuts of one week may share theirs.
    from pipeline.language import story_week     # also a breaking Short's English and Arabic twins (2026-12-06)
    from pipeline.post.photos import used_elsewhere
    again = v.get("stock", {}).get("reuse_after_days")   # a clip comes back after this many days (founder 2026-12-15)
    used |= {c for c in used_elsewhere(ROOT / "data" / "stock_used.json", story_week(out_dir.name),
                                       int(again) if again else None)
             if not str(c).startswith(story_week(out_dir.name) + ":")}
    stock_used: list[dict] = []          # which clip went on which shot, so a bad one can be named and blocked
    own = own_clips(out_dir)
    pins = stock_pins(out_dir)
    last = last_picks(out_dir)           # read before this render writes its own stock_used.json
    # Explainer charts (reviewed/<week>/charts.yaml), read only when a shot asks for one. A wrong file never sinks
    # the episode: its chart shots become house shots, with the reason in the shot list.
    from pipeline.post import charts as charts_mod
    from pipeline.post.theme import theme_for
    charts, charts_error = {}, ""
    if any(s.kind in charts_mod.CHART_KINDS for s in shots):
        try:
            charts = charts_mod.load_charts(charts_mod.charts_path(out_dir))
        except charts_mod.ChartError as exc:
            charts_error = str(exc)
            log.warning("Charts: %s", exc)
    # The episode's identity (pipeline/post/theme.py): the house look for the weekly show, «paper» for an explainer.
    theme = theme_for(cfg, out_dir.name)
    clips: dict[int, Path] = {}
    credits: list[dict] = []
    cards_needed = any(s.mode != "face" for s in shots)   # stock needs it too, for the backdrop fallback
    # Cards are a pure function of their page and length: a re-run with the same card (a voice fix
    # moves only the shots near it) copies last run's clip instead of animating it again (~13 s each).
    store, kept_keys, reused = out_dir / "card_cache", set(), 0

    # A clip is made `spare` s longer than its shot and cut to length in the edit, and a kept clip is used again
    # while it is long enough (2026-11-30: a change of voice moves every shot by a few frames, and matching on
    # the exact length remade 124 of 137 clips at 4K).
    spare = float(v.get("reuse_spare_seconds", 0.5))
    hold = int(v.get("dissolve_frames", 12)) + 1        # what the edit can ask of a clip past its shot

    def long_enough(meta_f: Path, need: int) -> bool:
        try:
            return int(json.loads(meta_f.read_text(encoding="utf-8")).get("frames", 0)) >= need
        except (OSError, ValueError):
            return False

    # The cards are made on a pool, side by side, while this loop goes on choosing the later shots (CardPool). A
    # card's place in `clips` is its file in the store, which exists by the time build() returns.
    pool = CardPool(int(v.get("card_workers", 2)), lambda: Renderer(w, h, theme))
    pending: dict[str, tuple[CardJob, int]] = {}      # this run's cards still being made: key -> (job, frames)
    waiting: list[tuple] = []                         # (job, n, shot, secs, dest): who to give a house shot if it fails

    def cached(key_parts: tuple, need: int, frames: int, make, shot: tuple) -> Path:
        """`make(renderer)` draws the clip, on a pool thread, with that thread's own browser."""
        nonlocal reused
        # the theme is part of every card's key: a change of identity draws every card again
        key = card_key(key_parts, w, h, fps, theme)
        hit, meta_f = store / f"{key}.mp4", store / f"{key}.json"
        kept_keys.update({hit.name, meta_f.name})
        prior = pending.get(key)
        if prior and prior[1] >= need:          # the same card again in this episode: one clip serves both shots
            reused += 1
            waiting.append((prior[0], *shot))
            return hit
        if not prior and hit.exists() and hit.stat().st_size > 0 and long_enough(meta_f, need):
            reused += 1
            return hit

        def job(r) -> None:
            made = make(r)
            store.mkdir(parents=True, exist_ok=True)
            part = hit.with_suffix(".part")
            shutil.copyfile(made, part)
            os.replace(part, hit)
            meta_f.write_text(json.dumps({"frames": frames}), encoding="utf-8")
        j = pool.submit(job, after=prior[0] if prior else None)
        pending[key] = (j, frames)
        waiting.append((j, *shot))
        return hit
    # Our own clip library (broll/catalog.yaml → config/clip_library.yaml): each clip at most once an episode, shared
    # by the library-first stock shots and the house fallback. Every theme takes the dark clips made in the house
    # violet (founder 2026-12-13, paper option C: on the light paper they play full-screen, as every library clip does
    # through stock_clip, never framed on the page); a clip this episode already shows as its own clip (a Short's
    # visuals.yaml) is not offered again.
    lib_info = library_catalog()
    own_urls = {u for us in own.values() for u in us}
    own_urls |= {str((lib_info.get(u) or {}).get(f)) for u in own_urls for f in ("url", "source_url", "url_1080")}
    lib_left = [c for c in library_clips() if c[1] not in own_urls]
    # Clips a stock shot names by key are kept for that shot: an earlier failed search's fallback took «blue-hour Gulf
    # office» before the shot that asked for it, which then fell back itself (W51 re-render, 2026-12-14).
    reserved = named_clips([s.payload for s in shots if s.mode != "face" and s.kind == "stock"], lib_left)
    lib_named = {s.payload for s in shots if s.mode != "face" and s.kind == "stock" and named_clips([s.payload], lib_left)}
    by_key_only = {u for u, e in lib_info.items() if e.get("by_key_only")}
    library_used: list[dict] = []        # which library clip went on which shot (library_used.json)
    lib_urls = {url for _, url in library_clips()}   # the active library, whatever this episode may still use
    lib_served: dict[str, tuple[Path, float]] = {}   # search → (library clip, seconds shown so far)
    if search:
        with TIMER.detail("visuals: stock search + parallel download"):
            prefetch_stock([(s.payload, s.seconds + 0.5) for s in shots if s.mode != "face" and s.kind in ("stock", "generated")
                            and not (s.kind == "stock" and library_pick(s.payload, unreserved(s.payload, lib_left, reserved), by_key_only))],
                           stock_dir, used, search[1], w, workers=int(v.get("stock", {}).get("download_workers", 8)))
    renderer = Renderer(w, h, theme) if cards_needed else None
    if renderer:
        renderer.__enter__()
    # The house network animation is the fallback for every shot without footage, and the explainer drafts were a
    # third purple network (founder, W48-en and 2026-11-30). It now gets a share of the picture (house.network_share,
    # about 5%) and never two within house.network_gap_seconds; past that, a clip from our own library
    # (config/clip_library.yaml) not yet shown in this episode, then the gold-line backdrop.
    hv = v.get("house", {})
    pic = sum(s.seconds for s in shots if s.mode != "face") or 1.0
    net = {"secs": 0.0, "end": -1e9}
    net_share, net_gap = float(hv.get("network_share", 0.05)), float(hv.get("network_gap_seconds", 60))

    fallbacks: list[dict] = []   # founder 2026-12-12: every house shot is listed, and publish refuses them unseen
    bought = {"n": 0}            # Recraft illustrations bought in this render (visuals.illustrations.max_per_episode)

    names_ar: dict[str, str] | None = None

    def arabic_names() -> dict[str, str]:
        """Latin name → the Arabic spelling this episode's script uses («أوبن إيه آي{OpenAI}»), for a company's
        title card in an Arabic episode. Read once, and only when a card needs it."""
        nonlocal names_ar
        if names_ar is None:
            names_ar = {}
            f = out_dir / "script.md"
            if lang != "en" and f.exists():
                from pipeline.script_format import latin_name_map
                try:
                    names_ar = {latin: ar for ar, latin in latin_name_map(f.read_text(encoding="utf-8")).items()}
                except Exception as exc:  # noqa: BLE001 — the Latin name is still a correct card
                    log.warning("Arabic names for title cards not read (%s)", exc)
        return names_ar

    def house(n: int, s, secs: float, dest: Path, seed: str, why: str) -> Path:
        need, frames = round(s.seconds * fps) + hold, round(secs * fps)
        before = reused

        def rec(result: str) -> None:
            fallbacks.append({"shot": n, "start": round(s.start, 1), "end": round(s.end, 1), "kind": s.kind,
                              "payload": s.payload, "why": why, "result": result})
            log.warning("Shot %d at %d:%02d (%s «%s»): %s → %s", n, int(s.start // 60), int(s.start % 60), s.kind,
                        s.payload[:60], why, result)

        def made(path: Path) -> Path:      # cached like the cards: a re-voice keeps the house shot it already has
            if reused > before:
                s.notes.append("reused from the last render")
            return path
        seed = seed or str(n)
        if why not in ("house shot", "asset failed"):   # chosen on purpose / already logged with its error
            log.warning("Shot %d (%s %s): %s; house shot instead", n, s.kind, s.payload[:60], why)
        # the first house shot of an episode is always the network; later ones only within the share and the gap
        if s.start - net["end"] >= net_gap and (net["secs"] == 0 or net["secs"] + s.seconds <= net_share * pic):
            net["secs"] += s.seconds
            net["end"] = s.end
            s.notes.append(f"{why}; house network animation")
            rec("house network animation")
            fdir = work / f"shot_{n:03d}_motion"

            def network(r) -> Path:
                with TIMER.detail("visuals: generated motion"):
                    r.tech_motion(seed, fdir, secs, fps=fps)
                _ff("-framerate", str(fps), "-i", str(fdir / "f%04d.png"), "-vf", f"scale={w}:{h},fps={fps}",
                    "-frames:v", str(frames), *_enc(fps), str(dest))
                return dest
            return made(cached(("house-network", seed), need, frames, network, (n, s, secs, dest)))
        # A library clip only where it fits the line (founder 2026-12-01: every visual relates to what is said):
        # taken in file order, the boardroom with a desk bell went under a Dubai cafe line and coins under Arabic.
        # A deliberate house shot (kind motion, "house animation") names no subject, so no library clip fits it: it
        # once matched "coins falling, dark background, animation" on the word "animation" and put that clip (a desk
        # bell in a hall) over the s3e03 sign-off (2026-12-02).
        fits = [] if s.kind == "motion" else [c for c in unreserved(s.payload, lib_left, reserved)
                                                 if relevance(s.payload, c[0]) is not None]
        while fits:
            key, url = fits.pop(0)
            lib_left.remove((key, url))
            try:
                src = own_clip(key, {" ".join(key.lower().split()): [url]}, work / "own")
            except Exception as exc:  # noqa: BLE001 — the next library clip, then the backdrop
                log.warning("Library clip %s failed: %s", key, exc)
                continue
            if src:
                s.notes.append(f"{why}; our own library clip «{key}»")
                rec(f"library clip «{key}»")
                return made(cached(("house-library", url), need, frames, lambda r: stock_clip(src, secs, dest, w, h, fps),
                                   (n, s, secs, dest)))
        s.notes.append(f"{why}; house backdrop")
        rec("house backdrop (still purple)")
        return made(cached(("house-backdrop", seed), need, frames, lambda r: still_clip(
            r.still(backdrop_html(seed, w, h, theme), work / f"shot_{n:03d}_backdrop.png"), secs, dest, w, h, fps),
            (n, s, secs, dest)))

    def library_first(n: int, s, secs: float, dest: Path) -> Path | None:
        """A stock shot whose search names one of our library clips (library_pick) takes that clip before any search,
        while the clip is still unused in this episode (founder 2026-12-12: our own clips, old and new)."""
        prior = lib_served.get(s.payload)
        if prior and any(x.startswith("split: part") for x in s.notes):
            # The second part of a long shot cut in two (visuals.plan) continues the first part's library clip from
            # where it stopped (our clips are seamless loops). It used to look for an unused clip of the same key,
            # found none and fell back to the network animation (W51 re-render, 2026-12-14).
            src, until = prior
            s.notes.append("our own library clip, continued from the part before")
            lib_served[s.payload] = (src, until + s.seconds)
            return stock_clip(src, secs, dest, w, h, fps, offset=until)
        pick = library_pick(s.payload, unreserved(s.payload, lib_left, reserved), by_key_only)
        while pick:
            lib_left.remove(pick)
            key, url = pick
            try:
                src = own_clip(key, {" ".join(key.lower().split()): [url]}, work / "own")
            except Exception as exc:  # noqa: BLE001 — the next library clip, then the stock search
                log.warning("Library clip %s failed: %s", key, exc)
                src = None
            if src:
                s.notes.append(f"our own library clip «{key}»")
                library_used.append({"shot": n, "start": round(s.start, 1), "end": round(s.end, 1),
                                     "search": s.payload, "key": key, "url": url})
                lib_served[s.payload] = (src, s.seconds)
                return stock_clip(src, secs, dest, w, h, fps)
            pick = library_pick(s.payload, unreserved(s.payload, lib_left, reserved), by_key_only)
        return None

    try:
        seen: dict[tuple, int] = {}
        for n, s in enumerate(shots):
            if s.mode == "face":
                continue
            secs = s.seconds + 0.5 + spare
            need, made_frames = round(s.seconds * fps) + hold, round(secs * fps)
            dest = work / f"shot_{n:03d}_{s.kind}.mp4"
            # An unchanged shot is reused from the last render (founder 2026-11-29: re-render only the parts we
            # discussed). Keyed by kind, subject and which repeat of that subject it is; cards have their own
            # cache below. The pick's credit and stock row come back with it, so the episode never shows it twice.
            shot_key = None
            if s.kind in ("stock", "generated", "photo"):
                rep = seen[(s.kind, s.payload)] = seen.get((s.kind, s.payload), 0) + 1
                shot_key = shot_cache_key(s.kind, s.payload, rep, w, h, fps, theme.name,
                                          ROOT / "reviewed" / out_dir.name / "photos")
                hit, meta_f = store / f"{shot_key}.mp4", store / f"{shot_key}.json"
                kept_keys.update({hit.name, meta_f.name})
                if hit.exists() and hit.stat().st_size > 0 and long_enough(meta_f, need):
                    meta = json.loads(meta_f.read_text(encoding="utf-8"))
                    # a kept fallback (no clip id, no credit) is made again: the house budget may now pick otherwise;
                    # so is an unpinned person's photo from before the pin-only rule
                    from pipeline.post.photos import needs_pin, pinned as _pinned
                    subj = photo_parts(s.payload)[0] if s.kind == "photo" else ""
                    stale = needs_pin(subj) and not _pinned(subj)
                    # a stock pick made under older footage rules is chosen again (2026-11-30: cartoon students and a
                    # chalkboard came back from the cache after the NEVER words were added)
                    stale = stale or (s.kind == "stock" and meta.get("rules") != STOCK_RULES)
                    # the second part of a long library shot continues the library clip; a stock clip cached for it
                    # by an older render (the Golden Gate under a Saudi line, W51 draft 2026-12-14) is not reused
                    stale = stale or (s.kind == "stock" and (s.payload in lib_named or (rep > 1 and s.payload in lib_served)))
                    if (meta.get("id") or meta.get("credit")) and not stale and (not meta.get("id") or str(meta["id"]) not in used):
                        if meta.get("id"):
                            used.add(str(meta["id"]))
                            stock_used.append({"shot": n, "start": round(s.start, 1), "end": round(s.end, 1),
                                               "search": s.payload, "id": meta["id"], "url": meta.get("url")})
                        if meta.get("credit") and meta["credit"] not in credits:
                            credits.append(meta["credit"])
                        s.notes.append("reused from the last render")
                        s.media, s.credit = str(meta.get("media") or ""), meta.get("credit")
                        clips[n] = hit
                        reused += 1
                        continue
            before_credits, before_stock = len(credits), len(stock_used)
            try:
                if lang == "en" and s.kind in ("title", "number") and ARABIC.search(s.payload):
                    # Last guard: an English episode never shows Arabic (W48-en). A title becomes the house
                    # animation; a number card keeps its figure and loses the Arabic label.
                    if s.kind == "title":
                        s.notes.append("Arabic title in an English week; house shot instead")
                        s.kind, s.payload = "motion", "abstract data network"
                    else:
                        fig, _, label = s.payload.partition("|")
                        s.payload = fig.strip() if ARABIC.search(label) else s.payload
                if s.kind in ("source", "title"):
                    item = by_id.get(s.payload) if s.kind == "source" else None
                    from pipeline.ingestion.publishers import on_screen_ok
                    if s.kind == "title":
                        page = title_html(s.payload, w, h, theme)
                    elif item is not None and not on_screen_ok(item):   # radar note / tier-C outlet: never the credit
                        s.notes.append(f"source {s.payload} ({item.source}) is not creditable on screen; title card instead")
                        page = title_html(uncredited_title(item, heads_ar.get(item.id, "")), w, h, theme)
                    elif item is None:
                        s.notes.append(f"unknown source id {s.payload}; title card instead")
                        page = title_html(ui("source"), w, h, theme)
                    else:
                        page = source_html(item, w, h, theme, (heads_ar.get(item.id, "") if lang == "ar" else ""), lang)
                    fdir = work / f"shot_{n:03d}_frames"
                    clips[n] = cached(("card", page), need, made_frames,
                                      lambda r, page=page, fdir=fdir, secs=secs, dest=dest: card_clip(
                                          fdir, r.animate(page, fdir, round(secs * fps), fps), secs, dest, w, h, fps),
                                      (n, s, secs, dest))
                elif s.kind in charts_mod.CHART_KINDS:
                    spec = charts_mod.lookup(charts, s.kind, s.payload)
                    if spec is None:
                        why = charts_error or f"no {s.kind} «{s.payload}» in charts.yaml"
                        clips[n] = house(n, s, secs, dest, s.payload, why)
                        continue
                    if lang == "en" and ARABIC.search(charts_mod.chart_text(spec)):
                        clips[n] = house(n, s, secs, dest, s.payload, "Arabic on a chart in an English week")
                        continue
                    page = charts_mod.chart_html(s.kind, spec, w, h, lang, theme)
                    intro = charts_mod.intro_seconds(s.kind, spec)
                    fdir = work / f"shot_{n:03d}_frames"
                    s.notes.append(f"{s.kind} «{s.payload}» ({charts_mod.content_hash(spec)})")
                    # keyed by the chart's content (and the page drawn from it): an edit to charts.yaml re-renders
                    clips[n] = cached(("chart", s.kind, charts_mod.content_hash(spec), page), need, made_frames,
                                      lambda r, page=page, fdir=fdir, secs=secs, dest=dest, intro=intro: card_clip(
                                          fdir, r.animate(page, fdir, round(secs * fps), fps, intro=intro),
                                          secs, dest, w, h, fps, drift=CARD_DRIFT),
                                      (n, s, secs, dest))
                elif s.kind == "list":
                    title, items = list_items(s.payload)
                    if lang == "en" and ARABIC.search(s.payload):
                        clips[n] = house(n, s, secs, dest, title, "Arabic on a list card in an English week")
                        continue
                    page = list_html(title, items, w, h, theme)
                    intro = list_intro(len(items))
                    fdir = work / f"shot_{n:03d}_frames"
                    s.notes.append(f"list «{title}» ({len(items)} items)")
                    clips[n] = cached(("list", page), need, made_frames,
                                      lambda r, page=page, fdir=fdir, secs=secs, dest=dest, intro=intro: card_clip(
                                          fdir, r.animate(page, fdir, round(secs * fps), fps, intro=intro),
                                          secs, dest, w, h, fps, drift=CARD_DRIFT),
                                      (n, s, secs, dest))
                elif s.kind == "gulfmap":
                    from pipeline.post import gulfmap
                    title, places, _links = gulfmap.parse(s.payload)
                    if lang == "en" and ARABIC.search(s.payload):
                        clips[n] = house(n, s, secs, dest, title, "Arabic on a Gulf map card in an English week")
                        continue
                    page = gulfmap.gulfmap_html(s.payload, w, h, theme)
                    intro = gulfmap.intro_seconds(len(places))
                    fdir = work / f"shot_{n:03d}_frames"
                    unknown = [p for p in places if gulfmap.lookup(p) is None]
                    s.notes.append(f"Gulf map «{title}» ({len(places)} places"
                                   + (f"; not on the map: {', '.join(unknown)}" if unknown else "") + ")")
                    clips[n] = cached(("gulfmap", page), need, made_frames,
                                      lambda r, page=page, fdir=fdir, secs=secs, dest=dest, intro=intro: card_clip(
                                          fdir, r.animate(page, fdir, round(secs * fps), fps, intro=intro),
                                          secs, dest, w, h, fps, drift=CARD_DRIFT),
                                      (n, s, secs, dest))
                elif s.kind == "number":
                    fig, _, label = s.payload.partition("|")
                    fdir = work / f"shot_{n:03d}_frames"
                    clips[n] = cached(("number", fig.strip(), label.strip()), need, made_frames,
                                      lambda r, fig=fig.strip(), label=label.strip(), fdir=fdir, secs=secs, dest=dest: card_clip(
                                          fdir, r.count_up(fig, label, fdir, min(int(fps * 1.2), round(secs * fps)), fps),
                                          secs, dest, w, h, fps),
                                      (n, s, secs, dest))
                elif s.kind == "photo":
                    from pipeline.post.photos import fetch_photo, is_place, used_elsewhere
                    from pipeline.post.photos import needs_pin, pinned
                    subject, who, role = photo_parts(s.payload)
                    exact = subject.startswith(("File:", "Local:"))
                    avoid = set() if exact else used_elsewhere(ROOT / "data" / "photos_used.json", out_dir.name)
                    if needs_pin(subject) and not pinned(subject):
                        # a person is never a search pick (W48: the Crown Prince shown as his father; 2026-12-23: two
                        # strangers under a Google lead's name)
                        s.notes.append(f"{subject}: no hand-checked photo pinned; name card instead")
                        log.warning("Shot %d (photo %s): no hand-checked photo in config/photo_pins.yaml; name card instead",
                                    n, subject[:60])
                        page = title_html(photo_card_text(s.payload, lang, arabic_names())[0], w, h, theme)
                        fdir = work / f"shot_{n:03d}_frames"
                        clips[n] = cached(("card", page), need, made_frames,
                                          lambda r, page=page, fdir=fdir, secs=secs, dest=dest: card_clip(
                                              fdir, r.animate(page, fdir, round(secs * fps), fps), secs, dest, w, h, fps),
                                          (n, s, secs, dest))
                        continue
                    got, why = None, "no reusable photo found on Wikimedia Commons"
                    if is_place(subject) and not exact and not pinned(subject):
                        why = "no hand-checked photo of this building in config/photo_pins.yaml"
                    try:
                        with TIMER.detail("visuals: photos"):
                            if subject.startswith("Local:"):   # the episode's own photos (reviewed/<week>/photos/)
                                from pipeline.post.photos import local_photo
                                why = "no such photo with a credit in reviewed/<week>/photos/"
                                got = local_photo(subject, ROOT / "reviewed" / out_dir.name / "photos")
                            else:
                                got = fetch_photo(subject, photo_dir, avoid=avoid)
                    except Exception as exc:  # noqa: BLE001 — a refused download (Wikimedia 429) gets a card
                        why = f"photo not fetched: {str(exc)[:240]}"
                    if got:
                        label = renderer.still(name_html(who, role, w, h, theme), work / f"shot_{n:03d}_name.png",
                                               transparent=True) if who else None
                        clips[n] = photo_clip(got[0], secs, dest, w, h, fps, label=label)
                        s.media, s.credit = str(got[0]), got[1]
                        if got[1] not in credits:
                            credits.append(got[1])
                        s.notes.append(f"photo: {got[1]['title']} ({got[1]['license']})")
                    else:
                        # No photo to show: the person's name card or the company's title card, never an empty
                        # backdrop under a line about them (2026-12-11, the Amodei Short; founder 2026-12-01: a card,
                        # never a filler). The card names the company, not "<Company> headquarters" (2026-11-28).
                        text, what = photo_card_text(s.payload, lang, arabic_names())
                        if not text:
                            clips[n] = house(n, s, secs, dest, subject, f"{why}, and the shot names nobody")
                        else:
                            log.warning("Shot %d (photo %s): %s; %s «%s» instead", n, subject[:60], why, what, text)
                            s.notes.append(f"{why}; {what} instead")
                            page = title_html(text, w, h, theme)
                            fdir = work / f"shot_{n:03d}_frames"
                            clips[n] = cached(("card", page), need, made_frames,
                                              lambda r, page=page, fdir=fdir, secs=secs, dest=dest: card_clip(
                                                  fdir, r.animate(page, fdir, round(secs * fps), fps), secs, dest, w, h, fps),
                                              (n, s, secs, dest))
                            continue
                elif s.kind == "motion":   # the house shot, chosen on purpose rather than as a fallback
                    clips[n] = house(n, s, secs, dest, s.payload, "house shot")
                elif s.kind == "illustration":   # a Recraft drawing of the concept (founder 2026-12-18)
                    from pipeline.post import illustrations as ill
                    iv = v.get("illustrations", {})
                    why = ""
                    if not iv.get("enabled", True):
                        why = "illustrations are off (visuals.illustrations.enabled)"
                    elif bought["n"] >= int(iv.get("max_per_episode", 12)):
                        why = f"over the episode's cap of {iv.get('max_per_episode', 12)} new illustrations"
                    drawing = None
                    if not why:
                        try:
                            drawing, paid = ill.fetch(s.payload, theme, media_cache("illustrations"),
                                                      size=str(iv.get("size", "16:9")), model=iv.get("model") or None,
                                                      recipe_name=str(iv.get("recipe", ill.DEFAULT_RECIPE)))
                            bought["n"] += int(paid)
                        except Exception as exc:  # noqa: BLE001 — no token, a refusal, a timeout: the house shot
                            why = f"illustration not made: {str(exc)[:200]}"
                    if drawing is None:
                        clips[n] = house(n, s, secs, dest, s.payload, why)
                    else:
                        page = ill.frame_html(drawing, w, h, theme)
                        png = renderer.still(page, work / f"shot_{n:03d}_illustration.png")
                        clips[n] = still_clip(png, secs, dest, w, h, fps, push=0.06)
                        s.notes.append("illustration (Recraft)" + (", bought" if paid else ", from the cache"))
                elif s.kind in ("stock", "generated"):
                    link = (own.get(" ".join(s.payload.lower().split())) or [""])[0]   # own_clip takes it off the list
                    got = own_clip(s.payload, own, work / "own")
                    if got:
                        # named for the visual check: a chart drawn in a library clip is ours (2026-12-23)
                        s.notes.append(f"our own library clip «{s.payload}»" if link in lib_urls else "our own generated clip")
                        clips[n] = stock_clip(got, secs, dest, w, h, fps)
                        continue
                    pin, why = next_pin(s.payload, pins, last, used)
                    # a search that names a library clip by its key, or the second part of a library shot, takes the
                    # library clip, whatever stock clip the last render kept for it (the Golden Gate came back under a
                    # Saudi line twice that way, W51 drafts 2026-12-14); a pin set by hand still wins
                    if s.kind == "stock" and library_wins(s.payload, why, set(lib_served), lib_named):
                        pin = None
                    # a pinned or kept clip stays; otherwise our own library clip of the same subject comes first
                    mine = library_first(n, s, secs, dest) if s.kind == "stock" and not pin else None
                    if mine:
                        clips[n] = mine
                    if pin and by_clip_id is not None:
                        try:
                            got = fetch_pinned(pin, s.payload, stock_dir, used, by_clip_id, w)
                        except Exception as exc:  # noqa: BLE001 — the search takes over
                            log.warning("Pinned clip %s failed: %s", pin, exc)
                        if got:
                            s.notes.append(f"{why} {pin}")
                    if not got and not mine and search:   # fetched per shot: a repeated query gets the next unused clip, not the same one
                        # Never the same clip twice in one episode (W47-en: four clips shown four times each, founder
                        # 2026-11-20): when a search has no unused clip left, the shot gets a generated tech animation.
                        with TIMER.detail("visuals: stock pick (+ late downloads)"):
                            got = fetch_stock(s.payload, stock_dir, used, search[1], w, secs)
                            # Looser searches only when the settings allow them (founder 2026-12-01: every visual
                            # relates to what is said; the broader word pairs brought a statue, a cartoon desk and
                            # stray letters, so by default a shot with no on-topic clip gets the house shot instead).
                            broad = v.get("stock", {}).get("broader_search", False)
                            for q in ([] if got or not broad else broader_queries(s.payload)):
                                got = fetch_stock(q, stock_dir, used, search[1], w, secs)
                                if got:
                                    s.notes.append(f"broader search «{q}»")
                                    break
                    if got:
                        with TIMER.detail("visuals: stock encodes"):
                            clips[n] = stock_clip(got[0], secs, dest, w, h, fps)
                        stock_used.append({"shot": n, "start": round(s.start, 1), "end": round(s.end, 1),
                                           "search": s.payload, "id": got[1].get("id"), "url": got[1].get("url")})
                        credit = dict(got[1], provider=clip_provider(got[1], search[0] if search else "stock"))
                        if credit not in credits:
                            credits.append(credit)
                    elif not mine:
                        clips[n] = house(n, s, secs, dest, s.payload, "no stock key" if not search else "no stock result")
            except Exception as exc:  # noqa: BLE001 — one bad asset must not sink the episode
                if local.on() and not local.allow_fallbacks():
                    # The founder's Mac: a picture that fails here (a download, a missing tool) would most likely
                    # have worked on GitHub, so the render stops instead of quietly showing something else.
                    local.stop(f"shot {n} ({s.kind} «{s.payload[:60]}») could not be made: {str(exc)[:200]}",
                               out_dir.name, fix="Run the same command again (everything made so far is kept); if it "
                               "fails again, add --allow-fallbacks to accept a house shot there, as GitHub would, "
                               "or render this week on GitHub.")
                # Never fall back to the face: its lip sync is why the face is kept to the open and close.
                log.warning("Shot %d (%s %s) failed: %s; tech animation instead", n, s.kind, s.payload[:40], exc)
                s.notes.append(f"asset failed: {exc}")
                try:
                    clips[n] = house(n, s, secs, dest, s.payload, "asset failed")
                except Exception as exc2:  # noqa: BLE001
                    log.warning("Shot %d fallback animation failed too: %s; face instead", n, exc2)
            if shot_key and clips.get(n) and Path(clips[n]).exists():
                store.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(clips[n], store / f"{shot_key}.mp4")
                row = stock_used[before_stock] if len(stock_used) > before_stock else {}
                credit = credits[before_credits] if len(credits) > before_credits else None
                (store / f"{shot_key}.json").write_text(json.dumps({"id": row.get("id"), "url": row.get("url"),
                                                                    "credit": credit, "frames": made_frames, "media": s.media,
                                                                    "rules": STOCK_RULES},
                                                                   ensure_ascii=False),
                                                        encoding="utf-8")

        def settle() -> list[tuple]:
            """Wait for the cards; the shots whose card failed, in shot order."""
            with TIMER.detail("visuals: cards, waited for after the last shot"):
                pool.drain()
            failed = sorted(((n, s, secs, dest, j.error) for j, n, s, secs, dest in waiting if j.error), key=lambda f: f[0])
            waiting.clear()
            for key in [k for k, (j, _) in pending.items() if j.error]:
                del pending[key]
            return failed

        for n, s, secs, dest, exc in settle():      # as a failure in the loop: one bad asset must not sink the episode
            if local.on() and not local.allow_fallbacks():
                local.stop(f"the card for shot {n} ({s.kind} «{s.payload[:60]}») could not be drawn: {str(exc)[:200]}",
                           out_dir.name, fix="Run the same command again; if it fails again, add --allow-fallbacks "
                           "to accept a house shot there, as GitHub would, or render this week on GitHub.")
            log.warning("Shot %d (%s %s) failed: %s; tech animation instead", n, s.kind, s.payload[:40], exc)
            s.notes.append(f"asset failed: {exc}")
            try:
                clips[n] = house(n, s, secs, dest, s.payload, "asset failed")
            except Exception as exc2:  # noqa: BLE001
                log.warning("Shot %d fallback animation failed too: %s; face instead", n, exc2)
                clips.pop(n, None)
        for n, s, secs, dest, exc2 in settle():
            log.warning("Shot %d fallback animation failed too: %s; face instead", n, exc2)
            clips.pop(n, None)
    finally:
        pool.drain()
        pool.close()
        # the work the cards took, added up across the workers (their own seconds, not the clock's)
        TIMER.add_detail("visuals: cards (browser frames + encode)", sum(j.seconds for j in pool.jobs))
        if renderer:
            renderer.__exit__(None, None, None)
    if store.is_dir():      # only this run's cards travel in the artifact
        for old in store.iterdir():
            if old.name not in kept_keys:
                old.unlink(missing_ok=True)
    cap = float(v.get("stock", {}).get("cache_gb", 3))
    for d in (stock_dir, photo_dir):   # the shared cache stays small enough to restore in seconds
        prune_cache(d, int(cap * 1e9))
    (out_dir / "stock_used.json").write_text(json.dumps(stock_used, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "library_used.json").write_text(json.dumps(library_used, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "fallbacks.json").write_text(json.dumps(fallbacks, ensure_ascii=False, indent=2), encoding="utf-8")
    from pipeline.post.shot_gate import fallbacks_md   # the draft's report lists them too (W51 draft, 2026-12-14)
    (out_dir / "fallbacks.md").write_text(fallbacks_md(out_dir, ROOT), encoding="utf-8")
    (out_dir / "credits.json").write_text(json.dumps(credits, ensure_ascii=False, indent=2), encoding="utf-8")
    # the Commons photos shown (a Commons video clip is recorded with the stock clips, by its id, in stock_used.json)
    (out_dir / "photos_used.json").write_text(json.dumps(sorted(c["title"] for c in credits if c.get("provider") == "Wikimedia Commons"
                                                                and not str(c.get("id") or "").startswith("commons_")),
                                                         ensure_ascii=False), encoding="utf-8")
    log.info("Visuals: %d card clips reused from the last run", reused)
    log.info("Visuals: %d clips made, %d shots fell back to the face, %d stock credits",
             len(clips), sum(1 for k, s in enumerate(shots) if s.mode != "face" and k not in clips), len(credits))
    return clips, credits
