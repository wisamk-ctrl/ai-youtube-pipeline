# AI This Week — the brand (founder decision 2026-11-16)

One look for everything the show puts out: videos, thumbnails, Shorts, the channel, LinkedIn.
The founder chose it after rejecting navy-and-gold with glows ("AI slop"), a cream-and-red editorial
look, four muted palettes and four gold-on-dark palettes. Do not drift back to any of those.

## Colours
| Token | Value | Use |
|---|---|---|
| Ground | `#2C0F66` royal violet | every background |
| Deep | `#1E0A47` | label plates over footage |
| White | `#FFFFFF` | all text unless it is gold |
| Gold | `#D9B13B` flat, or the foil gradient | the show's name ("AI"), the key figure, one accent word, thin rules |
| Quiet | `#B9A9DD` | small secondary text |

Gold is balanced, not everywhere: one gold element on a screen, the rest white.
The foil gradient is for that one element; thin lines use it too. Never a glow.

## Type
- **Sora** (800) for the name and headlines. Clean modern sans; the founder asked for this style.
- **Inter** for running text.
- **JetBrains Mono**, capitals with wide spacing, for sources, dates and small labels.

## Never
Glows, particles, circuit lines, gradient backgrounds, drop shadows, generated faces or figures,
a serif headline face, red, green, cream.

## Where it lives
`pipeline/post/theme.py` holds the tokens (`HOUSE`); `pipeline/post/visual_assets.py` re-exports them for the
cards, overlays, thumbnail, end card and Shorts, and the explainer charts take the theme directly. A second palette
(for example an explainer-series identity) is a `config/themes/<name>.yaml` switched on with `visuals.theme`. `sting/film.js` carries the same values. `scripts/brand_assets.py assets/brand` rebuilds the logo
and banners. Fonts are in `assets/fonts/` (all under the Open Font License).

## The explainer identity: «paper» (founder 2026-11-30)
The evergreen explainer series (render folders `reviewed/2026-s<series>e<nn>-<slug>-en`) wear `config/themes/paper.yaml`:
ground `#F4F4F6`, panel `#FFFFFF`, text `#17141F`, quiet `#6B6680`, one violet accent `#5B2BD6`, gold `#C9A227` for
thin rules only (2.2:1 as text, never text), line `#D9D6E3`; same fonts. The name reads "AI This Week · **Explained**"
and the thumbnail carries the series badge (`series_badge:` in the episode's meta.yaml). An explainer folder picks it
by its name, or any week by `theme:` in its meta.yaml (`pipeline/post/theme.py` apply_theme). The weekly show is
unchanged. Every text pairing is checked against WCAG AA when the theme loads.
