"""The visual tokens: one place for every colour and typeface the cards, charts and overlays use.

`HOUSE` is the show's brand (config/brand.md, founder 2026-11-16): royal violet ground, white text, one gold
accent, Sora / Inter / JetBrains Mono, never glows, gradient backgrounds, red or green.

A second identity drops in as `config/themes/<name>.yaml` with any of the Theme fields below; fields left out keep
the house value. The evergreen explainer series wear `paper` (founder 2026-11-30, "A · Paper"): a light ground,
dark text, one violet accent, gold only for thin rules, and the name "AI This Week · Explained".

Which theme a render uses (`theme_for`):
1. `theme:` in the episode's reviewed/<week>/meta.yaml;
2. else `paper` for an explainer render folder (a week id like 2026-s2e02-…, `EXPLAINER_WEEK`);
3. else `visuals.theme` in the settings (house when unset).
`apply_theme` writes the choice and the series badge (`series_badge:` in meta.yaml) into cfg["visuals"], so every
step that is handed the cfg (cards, charts, overlays, thumbnail, end card, Shorts) draws in the same identity.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

# An explainer render folder: reviewed/2026-s<series>e<nn>-<slug>-en (founder 2026-11-30).
EXPLAINER_WEEK = re.compile(r"^\d{4}-s(?P<series>\d+)e(?P<ep>\d+)")
EXPLAINER_THEME = "paper"
MIN_CONTRAST = 4.5          # WCAG AA for running text


@dataclass(frozen=True)
class Theme:
    name: str = "house"
    ground: str = "#2C0F66"       # every background (royal violet)
    deep: str = "#1E0A47"         # a darker ground: label plates on footage
    panel: str = "#1E0A47"        # boxes and plates drawn on the ground (chart nodes, name plates)
    text: str = "#FFFFFF"         # all text unless it is the accent
    accent: str = "#D9B13B"       # the one accent element on a screen (the key figure, one word)
    on_accent: str = "#1E0A47"    # text set on an accent plate (badges, «Subscribe»)
    quiet: str = "#B9A9DD"        # small secondary text
    soft: str = "#E4DCF7"         # running text on the ground (number-card labels, roles)
    rule: str = "#D9B13B"         # thin rules and borders (flat)
    bar: str = "linear-gradient(115deg,#F3E2A0 0%,#D9B44A 30%,#B8892B 55%,#E8CD7C 78%,#C79A35 100%)"  # short accent bars
    line: str = "rgba(185,169,221,.55)"   # chart connectors and axes that are not the accent
    foil: str = "linear-gradient(115deg,#F3E2A0 0%,#D9B44A 30%,#B8892B 55%,#E8CD7C 78%,#C79A35 100%)"
    highlight: str = "rgba(217,177,59,.38)"   # the sweep under a card's key line
    plate: str = "rgba(30,10,71,.94)"         # lower thirds over the picture
    # the news-clipping card (source card): paper, headline, its shadow, the publisher and the date line
    card: str = "#FFFFFF"
    card_text: str = "#2C0F66"
    card_shadow: str = "#D9B13B"
    card_kicker: str = "#9A7A1E"
    card_meta: str = "#6B5E8C"
    # the generated house animation (network and backdrop), as "r,g,b" so the alpha can move with the motion
    motion_line: str = "232,178,74"
    motion_dot: str = "244,241,234"
    motion_pulse: str = "232,178,74"
    # the name in the corner: empty = the show's name in the episode's language with an accent dot;
    # otherwise `wordmark` in quiet type and `wordmark_bold` after it in bold text (e.g. "AI This Week ·" "Explained")
    wordmark: str = ""
    wordmark_bold: str = ""
    # the same name on an Arabic episode («أسبوع الذكاء الاصطناعي ·» «ببساطة»); empty = the name above in every language
    wordmark_ar: str = ""
    wordmark_bold_ar: str = ""
    # Lane colours for a timeline with several groups, in order. Kept inside the palette: white, lavender and
    # two lighter violets (no red, no green; gold stays the one accent).
    lanes: tuple[str, ...] = ("#FFFFFF", "#B9A9DD", "#9C82E8", "#D7CBF5")
    display: str = "Display,Kufi,sans-serif"      # Sora 800: names and headlines
    body: str = "Sans,Naskh,Kufi,sans-serif"      # Inter: running text
    mono: str = "Mono,Kufi,monospace"             # JetBrains Mono: sources, dates, small labels
    extra: dict[str, Any] = field(default_factory=dict, compare=False)

    @property
    def foil_text(self) -> str:
        return f"background:{self.foil};-webkit-background-clip:text;background-clip:text;color:transparent"

    def mark(self, lang: str | None = None) -> tuple[str, str]:
        """The theme's own name as (quiet part, bold part) in the episode's language; ("", "") for the house."""
        if lang == "ar" and self.wordmark_ar:
            return self.wordmark_ar, self.wordmark_bold_ar
        return self.wordmark, self.wordmark_bold

    def arabic_mark(self, lang: str | None) -> bool:
        """True when this episode shows the theme's Arabic name: its labels then follow the Arabic type rules."""
        return lang == "ar" and bool(self.wordmark_ar)

    @property
    def light(self) -> bool:
        """A light ground (dark text on it): the house animation and photo plates take their light variant."""
        return luminance(self.ground) > 0.5


HOUSE = Theme()


# ── Contrast (WCAG 2) ────────────────────────────────────────────────────────
_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


def luminance(hex_colour: str) -> float:
    h = hex_colour.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


# (text token, the token it is set on): every pairing the cards draw as text.
TEXT_PAIRS = (("text", "ground"), ("quiet", "ground"), ("soft", "ground"), ("accent", "ground"),
              ("text", "panel"), ("quiet", "panel"), ("soft", "panel"), ("on_accent", "accent"),
              ("card_text", "card"), ("card_kicker", "card"), ("card_meta", "card"))


def contrast_problems(t: Theme, minimum: float = MIN_CONTRAST, keys: set[str] | None = None) -> list[str]:
    """Text pairings below `minimum`:1. With `keys`, only the pairings that involve one of those tokens (a theme
    file answers for the colours it sets, not for the house values it keeps)."""
    out = []
    for fg, bg in TEXT_PAIRS:
        if keys is not None and not ({fg, bg} & keys):
            continue
        a, b = getattr(t, fg), getattr(t, bg)
        if not (_HEX.match(a) and _HEX.match(b)):
            continue        # gradients and rgba are not text colours
        r = contrast(a, b)
        if r < minimum:
            out.append(f"{fg} {a} on {bg} {b} is {r:.2f}:1 (needs {minimum}:1)")
    for k, lane in enumerate(t.lanes):          # a timeline lane's name is set in its colour on the ground
        if keys is not None and not ({"lanes", "ground"} & keys):
            break
        if _HEX.match(lane) and _HEX.match(t.ground) and contrast(lane, t.ground) < minimum:
            out.append(f"lane {k + 1} {lane} on ground {t.ground} is {contrast(lane, t.ground):.2f}:1 (needs {minimum}:1)")
    return out


# ── Loading and choosing ─────────────────────────────────────────────────────
def load_theme(name: str | None = None, folder: Path | None = None) -> Theme:
    """The named theme: the house values overlaid with config/themes/<name>.yaml. Unknown keys are an error, so a
    typo in a palette file does not silently fall back to the house colour; so is text that fails WCAG AA."""
    if not name or name == "house":
        return HOUSE
    import yaml
    path = (folder or ROOT / "config" / "themes") / f"{name}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"theme «{name}»: {path} not found")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    known = {f.name for f in fields(Theme)} - {"name", "extra"}
    unknown = sorted(set(data) - known)
    if unknown:
        raise ValueError(f"theme «{name}»: unknown keys {', '.join(unknown)} (known: {', '.join(sorted(known))})")
    if "lanes" in data:
        data["lanes"] = tuple(str(c) for c in data["lanes"])
    theme = replace(HOUSE, name=name, **{k: (v if k == "lanes" else str(v)) for k, v in data.items()})
    bad = contrast_problems(theme, keys=set(data))
    if bad:
        raise ValueError(f"theme «{name}»: text below WCAG AA: " + "; ".join(bad))
    return theme


def _meta(week: str, root: Path | None = None) -> dict[str, Any]:
    """reviewed/<week>/meta.yaml, or {} (a broken file never sinks a render: the week falls back to its default)."""
    import yaml
    f = (root or ROOT) / "reviewed" / week / "meta.yaml"
    try:
        data = yaml.safe_load(f.read_text(encoding="utf-8")) if f.exists() else {}
    except (OSError, yaml.YAMLError):
        return {}
    return data if isinstance(data, dict) else {}


def week_theme(week: str | None, root: Path | None = None) -> str | None:
    """The theme a week asks for: its meta.yaml `theme`, else `paper` for an explainer render folder, else None."""
    if not week:
        return None
    name = _meta(week, root).get("theme")
    if name:
        return str(name)
    return EXPLAINER_THEME if EXPLAINER_WEEK.match(week) else None


def week_badge(week: str | None, root: Path | None = None) -> str:
    """The series badge (e.g. "AI IN THE GULF · EP 2") from the week's meta.yaml, or ""."""
    return str(_meta(week, root).get("series_badge") or "").strip() if week else ""


def apply_theme(cfg: dict[str, Any], week: str, root: Path | None = None) -> dict[str, Any]:
    """Write the week's theme and series badge into cfg["visuals"] (in place), like apply_language does for the
    language. A week with no theme of its own keeps the settings' visuals.theme. `music_db:` in meta.yaml sets the
    music level of that episode only (post.audio.music_db)."""
    v = cfg.setdefault("visuals", {})
    name = week_theme(week, root)
    if name:
        v["theme"] = name
    badge = week_badge(week, root)
    if badge:
        v["series_badge"] = badge
    music_db = _meta(week, root).get("music_db")
    if music_db is not None:                  # this episode's own music level (founder 2026-12-30)
        cfg.setdefault("post", {}).setdefault("audio", {})["music_db"] = float(music_db)
    return cfg


def theme_for(cfg: dict[str, Any], week: str | None = None) -> Theme:
    """The render's theme: the week's own (when `week` is given), else cfg["visuals"]["theme"], else the house."""
    return load_theme(week_theme(week) or (cfg.get("visuals") or {}).get("theme"))


def series_badge(cfg: dict[str, Any], week: str | None = None, lang: str | None = None) -> str:
    """The series badge as written in meta.yaml; with lang "ar", in Arabic («الذكاء الاصطناعي ببساطة · الحلقة 5»)."""
    badge = str((cfg.get("visuals") or {}).get("series_badge") or "").strip() or week_badge(week)
    return badge_ar(badge) if lang == "ar" else badge


# The series' Arabic names (the terms table in config/style_guide.md; the Arabic scripts sign off with them).
SERIES_AR = {"AI EXPLAINED": "الذكاء الاصطناعي ببساطة", "AI IN THE GULF": "الذكاء الاصطناعي في الخليج",
             "AI FOR DECISION-MAKERS": "الذكاء الاصطناعي لأصحاب القرار"}
_BADGE = re.compile(r"^(?P<series>.+?)\s*·\s*EP\s*(?P<ep>\d+)$", re.IGNORECASE)


# The «·» between two Arabic names: Kufi's own is too faint at phone size, so it is set in the Latin face, heavy.
DOT_AR = '<span style="font-family:Sans,sans-serif;font-weight:900;font-size:1.25em;line-height:0;margin:0 .1em">·</span>'


def arabic_label(text: str) -> str:
    """An Arabic label as HTML: escaped, with every «·» made clearly visible (DOT_AR)."""
    import html
    return html.escape(text).replace("·", DOT_AR)


def badge_ar(badge: str) -> str:
    """"AI EXPLAINED · EP 5" → «الذكاء الاصطناعي ببساطة · الحلقة 5» (Western digits). A badge in another shape, or of
    a series with no Arabic name here, comes back unchanged: never a made-up name."""
    m = _BADGE.match(badge.strip())
    name = SERIES_AR.get(" ".join(m.group("series").upper().split())) if m else None
    return f"{name} · الحلقة {int(m.group('ep'))}" if name else badge
