"""
The episode's YouTube package, made in phase post next to the final cut:

- thumbnail.png  (1280×720) — the plan's `thumbnail_text_ar` in big Arabic type, brand palette and
                 fonts, with an optional small still of the presenter at one side. No logos.
- end card       — a 15 s branded card appended to the final video (show name, «اشترك»), with the
                 left of the frame left empty for YouTube's end-screen elements. No captions over it.
- timeline.json  — where every [Section] starts on the FINAL video (after the intro sting is spliced
                 in), the sting and end-card spans and the final duration; phase publish builds the
                 description's chapters from it.

Cards are HTML rendered by the same Chromium the visual cards use (visual_assets.Renderer), with
the brand fonts embedded, so they look the same on every machine.
"""

from __future__ import annotations

import base64
import html
import json
import logging
import subprocess
from pathlib import Path
from typing import Any

from pipeline.post.theme import HOUSE, Theme, arabic_label, series_badge, theme_for
from pipeline.post.visual_assets import _fonts
from pipeline.script_format import caption_text, extract_cues, spoken_text, spoken_words

log = logging.getLogger(__name__)

THUMB_W, THUMB_H = 1280, 720
YOUTUBE_THUMB_MAX = 2 * 1024 * 1024        # thumbnails().set refuses files over 2 MB


def _show_name(cfg: dict[str, Any]) -> str:
    from pipeline.language import ui
    if cfg.get("language", "ar") != "ar":
        return str(cfg.get("scripting", {}).get(f"channel_name_{cfg['language']}") or ui("show", cfg["language"]))
    return str(cfg.get("scripting", {}).get("channel_name") or ui("show", "ar"))


def _brand(cfg: dict[str, Any], t: Theme) -> str:
    """The name the end card and the opening frame show: the theme's own («AI This Week · Explained», on an Arabic
    episode «أسبوع الذكاء الاصطناعي · ببساطة») or the show's."""
    return " ".join(t.mark(cfg.get("language", "ar"))).strip() if t.wordmark else _show_name(cfg)


def _ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


# ── Thumbnail ───────────────────────────────────────────────────────────────
def thumbnail_html(text: str, show: str, face_jpg: bytes | None = None, w: int = THUMB_W, h: int = THUMB_H,
                   theme: Theme | None = None, badge: str = "", lang: str | None = None) -> str:
    """The thumbnail page. `text` is the plan's 2–4 Arabic words; the presenter still (if any) sits
    small at the left, the words fill the right (RTL reading start). `lang` "ar" gives an explainer's
    thumbnail its Arabic labels (the weekly layout already shows the show's name in the episode's language)."""
    t = theme or HOUSE
    if t.wordmark:      # a theme with its own name (the explainers' «paper») has its own layout
        return explainer_thumbnail_html(text, t, badge, face_jpg, w, h, lang=lang)
    # "Days Offline / Record IPO": two stories, one per line, the second in gold (founder 2026-11-23, after
    # YouTube's own suggestions paired both lead stories). Without a slash: one block, last word in gold.
    lines = [part.split() for part in text.split("/") if part.strip()] if "/" in text else []
    words = text.replace("/", " ").split()
    size = h * (0.2 if len(words) <= 2 else 0.165)       # 3–4 words still read from a phone grid
    if len(lines) == 2:
        marked = f"{html.escape(' '.join(lines[0]))}<br><b>{html.escape(' '.join(lines[1]))}</b>"
    else:
        marked = _accent_last(words)
    face = ""
    if face_jpg:
        b64 = base64.b64encode(face_jpg).decode()
        face = (f'<div class="face"><img src="data:image/jpeg;base64,{b64}" alt=""></div>')
    text_w = w * (0.64 if face_jpg else 0.86)
    from pipeline.language import ui
    d, align = ui("dir"), ("right" if ui("dir") == "rtl" else "left")
    return f"""<!doctype html><html lang="ar"><head><meta charset="utf-8"><style>{_fonts()}
html,body{{margin:0;width:{w}px;height:{h}px;overflow:hidden}}
body{{background:{t.ground};color:{t.text};font-family:{t.body}}}
.grid,.glow{{display:none}}
.words{{position:absolute;right:{w * 0.05:.0f}px;top:50%;transform:translateY(-50%);width:{text_w:.0f}px;text-align:{align};
font:800 {size:.0f}px/1.06 {t.display};letter-spacing:-.035em;color:{t.text};
hyphens:none;word-break:keep-all;overflow-wrap:normal}}
.words b{{{t.foil_text};font-weight:800;padding-right:.05em}}
.bar{{position:absolute;right:{w * 0.05:.0f}px;bottom:{h * 0.09:.0f}px;width:{w * 0.12:.0f}px;height:{h * 0.014:.0f}px;background:{t.bar}}}
.show{{position:absolute;right:{w * 0.05:.0f}px;top:{h * 0.07:.0f}px;font:700 {h * 0.034:.0f}px {t.mono};letter-spacing:.12em;text-transform:uppercase;color:{t.accent}}}
.face{{position:absolute;left:{w * 0.05:.0f}px;top:50%;transform:translateY(-50%);width:{h * 0.42:.0f}px;height:{h * 0.42:.0f}px;
border-radius:50%;overflow:hidden;box-shadow:{h * 0.018:.0f}px {h * 0.018:.0f}px 0 {t.accent}}}
.face img{{width:100%;height:100%;object-fit:cover}}
</style></head><body><div class="grid"></div><div class="glow"></div>
<div class="show" dir="{d}">{html.escape(show)}</div>{face}
<div class="words" dir="{d}">{marked}</div><div class="bar"></div></body></html>"""


def _accent_word(text: str) -> str:
    """The title with one accent word: the one marked *like this*, else the last word."""
    import re
    marked = re.search(r"\*([^*]+)\*", text)
    if not marked:
        return _accent_last(text.split())
    a, b = text[:marked.start()], text[marked.end():]
    return f"{html.escape(a)}<b>{html.escape(marked.group(1))}</b>{html.escape(b)}"


def explainer_thumbnail_html(text: str, t: Theme, badge: str = "", face_jpg: bytes | None = None,
                             w: int = THUMB_W, h: int = THUMB_H, lang: str | None = None) -> str:
    """The explainer series' thumbnail (founder 2026-11-30, «A · Paper»): the series badge in mono on an accent
    plate, the title large in dark type with one accent word, the name «AI This Week · Explained» at the foot.
    "Line one / line two" breaks the title there; *word* picks the accent word (else the last one).
    On an Arabic episode (`lang` "ar") the name at the foot is the theme's Arabic one («أسبوع الذكاء الاصطناعي ·
    ببساطة»), and the badge and the name are set in the Arabic face with no tracking and no capitals (both break
    Arabic joining)."""
    from pipeline.language import ui
    lines = [ln.strip() for ln in text.split("/") if ln.strip()] or [text.strip()]
    # sized by the longest line when the title is broken by hand, else by its length (it wraps by itself)
    n = (max(len(ln.replace("*", "")) for ln in lines) if len(lines) > 1
         else len(text.replace("*", "")) / (1.15 if face_jpg else 1.6))     # the portrait leaves a narrower column
    size = h * (0.2 if n <= 12 else 0.165 if n <= 18 else 0.135 if n <= 24 else 0.11)
    marked = "*" in text
    title = "<br>".join(_accent_word(ln) if ("*" in ln if marked else k == len(lines) - 1)
                        else html.escape(ln.replace("*", "")) for k, ln in enumerate(lines))
    face = ""
    if face_jpg:
        b64 = base64.b64encode(face_jpg).decode()
        face = f'<div class="face"><img src="data:image/jpeg;base64,{b64}" alt=""></div>'
    text_w = w * (0.6 if face_jpg else 0.88)
    d = ui("dir")
    side = "right" if d == "rtl" else "left"
    far = "left" if d == "rtl" else "right"
    plate = f'<div class="badge">{html.escape(badge)}</div>' if badge else ""
    brand, ar_css = f"{html.escape(t.wordmark)} <b>{html.escape(t.wordmark_bold)}</b>", ""
    if t.arabic_mark(lang):            # an Arabic episode: Arabic labels, read right to left
        plate = f'<div class="badge" dir="rtl">{arabic_label(badge)}</div>' if badge else ""
        quiet, bold = t.mark("ar")
        brand = f'<span dir="rtl">{arabic_label(quiet)} <b>{html.escape(bold)}</b></span>'
        ar_css = (f".badge{{font-family:Kufi,{t.mono};font-size:{h * 0.04:.0f}px;letter-spacing:0;text-transform:none;"
                  f"padding:.42em .75em .5em}}\n.brand{{font-family:Kufi,{t.body};letter-spacing:0}}\n")
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{_fonts()}
html,body{{margin:0;width:{w}px;height:{h}px;overflow:hidden}}
body{{background:{t.panel};color:{t.text};font-family:{t.body}}}
.badge{{position:absolute;{side}:{w * 0.055:.0f}px;top:{h * 0.085:.0f}px;font:700 {h * 0.036:.0f}px/1 {t.mono};
letter-spacing:.18em;text-transform:uppercase;color:{t.on_accent};background:{t.accent};padding:.42em .7em .44em .75em}}
.words{{position:absolute;{side}:{w * 0.055:.0f}px;top:{h * 0.53:.0f}px;transform:translateY(-50%);width:{text_w:.0f}px;
text-align:{side};font:800 {size:.0f}px/1.04 {t.display};letter-spacing:-.03em;color:{t.text};
hyphens:none;word-break:keep-all;overflow-wrap:normal}}
.words b{{color:{t.accent};font-weight:800}}
.rule{{position:absolute;{side}:{w * 0.055:.0f}px;bottom:{h * 0.155:.0f}px;width:{w * 0.07:.0f}px;height:{h * 0.008:.0f}px;background:{t.rule}}}
.brand{{position:absolute;{side}:{w * 0.055:.0f}px;bottom:{h * 0.075:.0f}px;font:500 {h * 0.042:.0f}px/1 {t.body};color:{t.quiet}}}
.brand b{{font-weight:700;color:{t.text}}}
.face{{position:absolute;{far}:{w * 0.055:.0f}px;top:50%;transform:translateY(-50%);width:{h * 0.5:.0f}px;height:{h * 0.5:.0f}px;
border-radius:50%;overflow:hidden;box-shadow:0 0 0 {h * 0.008:.0f}px {t.line}}}
.face img{{width:100%;height:100%;object-fit:cover}}
{ar_css}</style></head><body>{plate}{face}<div class="words" dir="{d}">{title}</div><div class="rule"></div>
<div class="brand">{brand}</div></body></html>"""


def _accent_last(words: list[str]) -> str:
    """The last word in gold: one accent, so the eye lands on the payoff."""
    if len(words) < 2:
        return html.escape(" ".join(words))
    return html.escape(" ".join(words[:-1])) + f" <b>{html.escape(words[-1])}</b>"


def face_still(video: Path, cfg: dict[str, Any], at: float = 2.0) -> bytes | None:
    """One JPEG of the presenter from the talking head (the face opens the episode): a square crop
    around the face, using the corner-shot crop settings tuned for the current look."""
    if not video.exists():
        return None
    c = cfg.get("visuals", {}).get("corner", {})
    crop, top = float(c.get("face_crop", 0.72)), float(c.get("face_top", 0.0))
    vf = f"crop=ih*{crop}:ih*{crop}:(iw-ih*{crop})/2:ih*{top},scale=480:480"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{at:.2f}", "-i", str(video),
                        "-frames:v", "1", "-vf", vf, "-q:v", "3", "-f", "image2pipe", "-vcodec", "mjpeg", "-"],
                       capture_output=True)
    return r.stdout if r.returncode == 0 and r.stdout else None


def portrait_still() -> bytes | None:
    """The approved portrait, cropped square on the face. Preferred over a frame of the talking head, which
    caught the presenter mid-word with half-closed eyes (W46-en thumbnail)."""
    if not PRESENTER.exists():
        return None
    vf = "crop=ih*0.80:ih*0.80:(iw-ih*0.80)/2:0,scale=480:480"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(PRESENTER), "-frames:v", "1",
                        "-vf", vf, "-q:v", "2", "-f", "image2pipe", "-vcodec", "mjpeg", "-"], capture_output=True)
    return r.stdout if r.returncode == 0 and r.stdout else None


def _layout(r: Any, out_dir: Path, stem: str) -> None:
    """Records whether the words just rendered overlap, sit on the face or run past the frame (thumb_layout; founder
    2026-12-22). A finding for the packaging check, never a reason to stop the render."""
    try:
        from pipeline.post import thumb_layout
        problems = thumb_layout.check(r.page)
        for ext in (".png", ".jpg"):
            thumb_layout.record(out_dir, stem + ext, problems)
    except Exception as exc:  # noqa: BLE001 — the measurement is optional
        log.warning("Thumbnail layout not measured (%s): %s", stem, exc)


def render_thumbnail(out_dir: Path, cfg: dict[str, Any], plan: dict[str, Any] | None = None,
                     talking_head: Path | None = None) -> Path | None:
    """output/<week>/thumbnail.png from the plan's thumbnail_text_ar (never made up when missing)."""
    t = cfg.get("post", {}).get("thumbnail", {})
    if not t.get("enabled", True):
        return None
    if plan is None:
        p = out_dir / "plan.json"
        plan = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    lang = cfg.get("language", "ar")
    key = f"thumbnail_text_{lang}"       # an English week takes the plan's English words
    text = str(plan.get(key) or "").strip()
    if not text:
        log.warning("No %s in plan.json; thumbnail not made", key)
        return None
    face = None
    if t.get("face", True):
        face = portrait_still() or (face_still(talking_head, cfg) if talking_head else None)
    from pipeline.post.visual_assets import Renderer
    dest = out_dir / "thumbnail.png"
    theme, badge = theme_for(cfg, out_dir.name), series_badge(cfg, out_dir.name, lang)    # Arabic episode: Arabic badge
    with Renderer(THUMB_W, THUMB_H) as r:
        r.still(thumbnail_html(text, _show_name(cfg), face, theme=theme, badge=badge, lang=lang), dest)
        _layout(r, out_dir, "thumbnail")
        if dest.stat().st_size > YOUTUBE_THUMB_MAX:   # a photo can push a PNG past YouTube's limit
            r.page.screenshot(path=str(out_dir / "thumbnail.jpg"), type="jpeg", quality=90)
    log.info("Thumbnail → %s (%s)", dest, "with presenter still" if face else "text only")
    try:   # the B side for YouTube's Test & Compare: other words, and the opposite face choice
        text_b = str(plan.get(f"{key.replace('thumbnail_text', 'thumbnail_text_b')}") or "").strip() or text
        face_b = None if face else (portrait_still() or (face_still(talking_head, cfg) if talking_head else None))
        if text_b != text or face_b != face:
            with Renderer(THUMB_W, THUMB_H) as r:
                r.still(thumbnail_html(text_b, _show_name(cfg), face_b, theme=theme, badge=badge, lang=lang),
                        out_dir / "thumbnail_b.png")
                _layout(r, out_dir, "thumbnail_b")
            log.info("Thumbnail B → thumbnail_b.png (%s, %s)", text_b, "with presenter still" if face_b else "text only")
    except Exception as exc:  # noqa: BLE001 — the B side is optional
        log.warning("Thumbnail B not made: %s", exc)
    return dest


# ── Opening backdrop ────────────────────────────────────────────────────────
def opening_backdrop_html(show: str, headline: str, line: str, clip_w: int, w: int = 1920, h: int = 1080,
                          theme: Theme | None = None, lang: str | None = None) -> str:
    """The frame an upright presenter clip sits in (founder 2026-11-13: the casual, natural look is an
    upright clip): the clip fills the far side at full height, this page is everything else — the show's
    name, the episode's two or three words, one line under them. Also the episode's landing frame."""
    from pipeline.language import ui
    t = theme or HOUSE
    rtl = ui("dir") == "rtl"
    near, far = ("right", "left") if rtl else ("left", "right")
    words = headline.split()
    name, ar_css = html.escape(show), ""
    if t.arabic_mark(lang):     # an Arabic explainer: the theme's Arabic name, Arabic face, no tracking, no capitals
        name = arabic_label(show)
        ar_css = f".show{{font-family:Kufi,{t.mono};font-size:{h * 0.03:.0f}px;letter-spacing:0;text-transform:none}}\n"
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{_fonts()}
html,body{{margin:0;width:{w}px;height:{h}px;overflow:hidden}}
body{{background:{t.ground};color:{t.text};font-family:{t.body}}}
.grid{{display:none}}
.edge{{position:absolute;top:0;bottom:0;{far}:{clip_w}px;width:{w * 0.008:.0f}px;background:{t.rule}}}
.col{{position:absolute;{near}:{w * 0.05:.0f}px;top:{h * 0.1:.0f}px;width:{w - clip_w - w * 0.1:.0f}px;text-align:{near}}}
.show{{display:inline-block;font:700 {h * 0.026:.0f}px {t.mono};letter-spacing:.14em;text-transform:uppercase;color:{t.accent}}}
.words{{font:800 {h * (0.15 if len(words) <= 3 else 0.115):.0f}px/1.02 {t.display};letter-spacing:-.035em;margin-top:{h * 0.05:.0f}px;
hyphens:none;overflow-wrap:normal}}
.words b{{{t.foil_text};padding-right:.05em}}
.line{{font:500 {h * 0.036:.0f}px/1.35 {t.body};margin-top:{h * 0.04:.0f}px;color:{t.soft}}}
{ar_css}</style></head><body><div class="grid"></div><div class="edge"></div>
<div class="col" dir="{ui('dir')}"><div class="show">{name}</div>
<div class="words">{_accent_last(words)}</div><div class="line">{html.escape(line)}</div></div></body></html>"""


def opening_backdrop(out_dir: Path, cfg: dict[str, Any], clip_w: int, w: int, h: int) -> Path:
    plan = {}
    if (out_dir / "plan.json").exists():
        plan = json.loads((out_dir / "plan.json").read_text(encoding="utf-8"))
    lang = cfg.get("language", "ar")
    headline = str(plan.get(f"thumbnail_text_{lang}") or _show_name(cfg)).strip()
    line = str(plan.get(f"episode_title_{lang}") or "").strip()
    from pipeline.post.visual_assets import Renderer
    dest = out_dir / "opening_backdrop.png"
    theme = theme_for(cfg, out_dir.name)
    with Renderer(w, h) as r:
        r.still(opening_backdrop_html(_brand(cfg, theme), headline, line, clip_w, w, h, theme, lang), dest)
    return dest


# ── End card ────────────────────────────────────────────────────────────────
PRESENTER = Path(__file__).resolve().parents[2] / "assets" / "brand" / "presenter" / "look_c_navy_blazer_v2.png"   # v2: the same photo with a natural lip colour (founder 2026-12-22: the lips looked white on the end card)


def end_card_html(show: str, w: int = 1920, h: int = 1080, portrait: bool = True, theme: Theme | None = None,
                  lang: str | None = None) -> str:
    """The host's portrait in a gold ring at the left (founder 2026-11-17: the card felt empty), the show
    name and «اشترك» in the right column. The middle stays free for YouTube's end-screen video tile, which
    is placed in Studio. The ring's moving marks are a separate layer (`end_ring_html`)."""
    import base64
    from pipeline.language import ui
    t = theme or HOUSE
    d, cx = h * 0.60, w * 0.21
    face = ""
    if portrait and PRESENTER.exists():
        uri = "data:image/png;base64," + base64.b64encode(PRESENTER.read_bytes()).decode()
        face = (f'<div class="face" style="background-image:url({uri})"></div>'
                f'<div class="name">{html.escape(ui("host"))}</div>')
    name, ar_css = html.escape(show), ""
    if t.arabic_mark(lang):     # an Arabic explainer: the theme's Arabic name; every label in the Arabic face, no tracking
        quiet, bold = t.mark("ar")          # the series' word on its own line: a «·» would open that line
        name = f"{html.escape(quiet.rstrip(' ·'))}<br>{html.escape(bold)}"
        ar_css = (f".show{{font-family:Kufi,{t.display};font-size:{h * 0.068:.0f}px;line-height:1.2;letter-spacing:0}}\n"
                  f".name,.note{{font-family:Kufi,{t.mono};letter-spacing:0;text-transform:none}}\n")
    return f"""<!doctype html><html lang="ar"><head><meta charset="utf-8"><style>{_fonts()}
html,body{{margin:0;width:{w}px;height:{h}px;overflow:hidden}}
body{{background:{t.ground};color:{t.text};font-family:{t.body}}}
.face{{position:absolute;left:{cx - d / 2:.0f}px;top:{h * 0.46 - d / 2:.0f}px;width:{d:.0f}px;height:{d:.0f}px;border-radius:50%;
background-size:{d * 2.45:.0f}px auto;background-position:50% 12%;box-shadow:0 0 0 {h * 0.008:.0f}px {t.rule}}}
.name{{position:absolute;left:{cx - d / 2:.0f}px;width:{d:.0f}px;top:{h * 0.46 + d / 2 + h * 0.075:.0f}px;text-align:center;
font:500 {h * 0.026:.0f}px {t.mono};letter-spacing:.12em;text-transform:uppercase;color:{t.quiet}}}
.col{{position:absolute;right:{w * 0.05:.0f}px;top:0;bottom:0;width:{w * 0.27:.0f}px;display:flex;flex-direction:column;
justify-content:center;align-items:flex-start;gap:{h * 0.045:.0f}px}}
.show{{font:800 {h * 0.085:.0f}px/1.05 {t.display};letter-spacing:-.035em}}
.show{{{t.foil_text}}}
.bar{{width:{w * 0.08:.0f}px;height:{h * 0.012:.0f}px;background:{t.rule}}}
.sub{{font:700 {h * 0.045:.0f}px {t.body};color:{t.ground};background:{t.accent};padding:.3em 1em .36em}}
.note{{font:500 {h * 0.024:.0f}px {t.mono};letter-spacing:.1em;text-transform:uppercase;{"color:" + t.quiet if t.light else "opacity:.75"}}}
{ar_css}</style></head><body>{face}<div class="col" dir="{ui("dir")}">
<div class="show">{name}</div><div class="bar"></div><div class="sub">{ui("subscribe")}</div>
<div class="note">{ui("explainers" if t.wordmark else "weekly")}</div></div></body></html>"""


def end_ring_html(size: int, theme: Theme | None = None) -> str:
    """A transparent square with the opening sting's ring of gold marks; it turns slowly round the portrait."""
    import math
    rule = (theme or HOUSE).rule
    c, marks = size / 2, []
    for k in range(48):
        ang = 2 * math.pi * k / 48
        r0, r1 = size * 0.455, size * (0.495 if k % 4 == 0 else 0.472)
        marks.append(f'<line x1="{c + r0 * math.cos(ang):.1f}" y1="{c + r0 * math.sin(ang):.1f}" '
                     f'x2="{c + r1 * math.cos(ang):.1f}" y2="{c + r1 * math.sin(ang):.1f}" '
                     f'stroke="{rule}" stroke-width="{size * (0.006 if k % 4 == 0 else 0.003):.1f}" '
                     f'stroke-linecap="round" opacity="{0.95 if k % 4 == 0 else 0.55}"/>')
    arc = (f'<circle cx="{c}" cy="{c}" r="{size * 0.435:.1f}" fill="none" stroke="{rule}" stroke-width="{size * 0.004:.1f}" '
           f'stroke-dasharray="{size * 0.5:.0f} {size * 0.18:.0f}" opacity=".8"/>')
    return (f'<!doctype html><html><body style="margin:0;background:transparent">'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}">{arc}{"".join(marks)}</svg></body></html>')


def end_card_key(card_html: str, ring_html: str, picture: str, secs: float, w: int, h: int, fps: int) -> str:
    """What the end card's picture is made of. The segment render keys the end card on this (end_card.recipe), not on
    the file, whose bytes change on every run although nothing on it did (2026-12-08). Its sound is mixed apart."""
    import hashlib
    parts = ["end-card-1", card_html, ring_html, picture, f"{secs:.3f}", str(w), str(h), str(fps), "libx264 crf18 medium"]
    return hashlib.sha256("\x00".join(parts).encode("utf-8")).hexdigest()


def end_card(cfg: dict[str, Any], out_dir: Path) -> Path | None:
    """The end card as an MP4 with its own soft music (our generated bed, never licensed music),
    sized to the edit; None when post.end_card.enabled is false."""
    e = cfg.get("post", {}).get("end_card", {})
    if not e.get("enabled", True):
        return None
    v = cfg.get("visuals", {})
    w, h, fps = int(v.get("width", 1920)), int(v.get("height", 1080)), int(v.get("fps", 30))
    secs = float(e.get("seconds", 15))
    work = out_dir / "endcard"
    work.mkdir(parents=True, exist_ok=True)
    from pipeline.post.visual_assets import Renderer
    theme = theme_for(cfg, out_dir.name)
    card_html = end_card_html(_brand(cfg, theme), w, h, theme=theme, lang=cfg.get("language", "ar"))
    with Renderer(w, h) as r:
        png = r.still(card_html, work / "end_card.png")
    ring_px = int(h * 0.60 / 0.87 / 2) * 2                 # the marks sit just outside the portrait
    ring, ring_html = None, ""
    if PRESENTER.exists():
        ring_html = end_ring_html(ring_px, theme)
        with Renderer(ring_px, ring_px) as r:
            ring = work / "end_ring.png"
            r.page.set_content(ring_html, wait_until="load")
            r.page.screenshot(path=str(ring), omit_background=True)
    music = str(cfg.get("post", {}).get("audio", {}).get("music", "generated"))
    if music == "none":
        audio_in = ["-f", "lavfi", "-t", f"{secs:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
        afilter = "[1:a]anull[a]"
    else:
        from pipeline.post import audio
        bed = audio.music_loop(work / "bed.wav") if music == "generated" else Path(music)
        gain = float(e.get("music_lufs", -20)) - audio.measure(bed)["input_i"]
        audio_in = ["-stream_loop", "-1", "-i", str(bed)]
        afilter = (f"[1:a]atrim=0:{secs:.3f},asetpts=PTS-STARTPTS,aformat=sample_rates=48000:channel_layouts=stereo,"
                   f"volume={gain:.2f}dB,afade=t=in:d=1.5,afade=t=out:st={max(0.0, secs - 3):.3f}:d=3[a]")
    dest = work / "end_card.mp4"
    picture = f"[0:v]scale={w}:{h},format=yuv420p,setsar=1,fade=t=in:d=0.5[v]"
    ring_in: list[str] = []
    if ring:                                                # inputs: 0 card, 1 music, 2 ring
        ring_in = ["-loop", "1", "-framerate", str(fps), "-t", f"{secs:.3f}", "-i", str(ring)]
        x, y = round(w * 0.21 - ring_px / 2), round(h * 0.46 - ring_px / 2)
        picture = (f"[2:v]format=rgba,rotate=0.12*t:c=none:ow=iw:oh=ih[ring];[0:v]scale={w}:{h},setsar=1[bg];"
                   f"[bg][ring]overlay={x}:{y}:shortest=1,format=yuv420p,fade=t=in:d=0.5[v]")
    _ff("-loop", "1", "-framerate", str(fps), "-t", f"{secs:.3f}", "-i", str(png), *audio_in, *ring_in,
        "-filter_complex", f"{picture};{afilter}",
        "-map", "[v]", "-map", "[a]", "-t", f"{secs:.3f}", "-c:v", "libx264", "-crf", "18", "-preset", "medium",
        "-pix_fmt", "yuv420p", "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(dest))
    dest.with_suffix(".recipe").write_text(end_card_key(card_html, ring_html, picture, secs, w, h, fps), encoding="utf-8")
    return dest


# ── Timeline of the final video ─────────────────────────────────────────────
def section_marks(script: str, srt: Path | None, wpm: int) -> list[tuple[str, float]]:
    """(title, start) of every [Section] on the edit's timeline (before the sting): the start of the
    caption that begins with the section's first spoken words, else the words-per-minute estimate.
    The first section (the cold open) starts at 0."""
    from pipeline.post.overlays import _srt_index
    words = [caption_text(w).strip() for w in spoken_words(spoken_text(script))]
    idx = _srt_index(srt)
    out: list[tuple[str, float]] = []
    for c in extract_cues(script, wpm):
        if c.kind != "section":
            continue
        if c.at_word == 0 or not out:
            out.append((c.text, 0.0))
            continue
        probe = " ".join(words[c.at_word:c.at_word + 3])
        hits = [t for t, text in idx if probe and text.startswith(probe)]
        out.append((c.text, min(hits, key=lambda t: abs(t - c.at_seconds)) if hits else c.at_seconds))
    return out


def to_final(t: float, sting: tuple[float, float] | None) -> float:
    """A time on the edit's timeline → the same moment in the final video (sting = (at, seconds))."""
    if sting and t >= sting[0] - 1e-3:
        return t + sting[1]
    return t


def write_timeline(out_dir: Path, script: str, srt: Path | None, cfg: dict[str, Any],
                   sting: tuple[float, float] | None, end_card_seconds: float | None,
                   final_duration: float | None) -> Path:
    marks = section_marks(script, srt, int(cfg["scripting"]["words_per_minute"]))
    data = {
        "sections": [{"title": t, "start": round(to_final(s, sting), 2)} for t, s in marks],
        "sting": {"at": round(sting[0], 3), "seconds": round(sting[1], 3)} if sting else None,
        "end_card": ({"start": round(final_duration - end_card_seconds, 2), "seconds": end_card_seconds}
                     if end_card_seconds and final_duration else None),
        "duration": round(final_duration, 2) if final_duration else None,
    }
    dest = out_dir / "timeline.json"
    dest.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return dest
