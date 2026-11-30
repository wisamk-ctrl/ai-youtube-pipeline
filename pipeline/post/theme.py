"""The visual tokens: one place for every colour and typeface the cards, charts and overlays use.

`HOUSE` is the show's brand (config/brand.md, founder 2026-11-16): royal violet ground, white text, one gold
accent, Sora / Inter / JetBrains Mono, never glows, gradient backgrounds, red or green.

A second identity (the founder is considering one for the explainer series) drops in as
`config/themes/<name>.yaml` with any of the Theme fields below, and is switched on with `visuals.theme: <name>`
in the settings. Fields left out keep the house value. The charts read the theme they are given; the older cards
read the house tokens through visual_assets' module names (INK, PAPER, RED, ...), which come from here.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Theme:
    name: str = "house"
    ground: str = "#2C0F66"       # every background (royal violet)
    deep: str = "#1E0A47"         # label plates, chart boxes
    text: str = "#FFFFFF"         # all text unless it is the accent
    accent: str = "#D9B13B"       # the one gold element on a screen, and thin rules
    quiet: str = "#B9A9DD"        # small secondary text
    soft: str = "#E4DCF7"         # running text on the ground (number-card labels, roles)
    line: str = "rgba(185,169,221,.55)"   # chart connectors and axes that are not the accent
    foil: str = "linear-gradient(115deg,#F3E2A0 0%,#D9B44A 30%,#B8892B 55%,#E8CD7C 78%,#C79A35 100%)"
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


HOUSE = Theme()


def load_theme(name: str | None = None, folder: Path | None = None) -> Theme:
    """The named theme: the house values overlaid with config/themes/<name>.yaml. Unknown keys are an error, so a
    typo in a palette file does not silently fall back to the house colour."""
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
    return replace(HOUSE, name=name, **{k: v for k, v in data.items()})


def theme_for(cfg: dict[str, Any]) -> Theme:
    return load_theme((cfg.get("visuals") or {}).get("theme"))
