"""
Covers for Shorts (founder 2026-12-01, after a council on what drives views, likes and shares).

Three styles in the look of the episode thumbnails (chunky white and yellow words with a black edge on a vivid,
lit background), one per Short, so the Shorts tab does not read as one repeated tile:

    number   the Short opens on a number card: that figure, huge, with the title under it. No face.
    scene    every other Short: the title over one drawn object. No face.
    face     the founder's choice only (`cover: face` in reviewed/<week>/shorts.yaml): the presenter's cut-out,
             the title and one object. Meant for one or two Shorts a week.

Rules the tests hold:
  * a figure on a cover is read from the script's opening number card, never written by a model or invented;
  * every word sits inside the centre 1080x1080 square (y 420-1500), because profile grids crop to it and the
    apps' buttons cover the bottom and the right edge;
  * the object is a drawing from this file (render machines have no colour emoji font), picked by keyword.

Output: output/<week>/shorts/short_NN_cover.png (1080x1920), listed in shorts.json as `cover` and `cover_style`.
"""

from __future__ import annotations

import base64
import html
import re
from pathlib import Path
from typing import Any

from pipeline.post.visual_assets import DISPLAY, _fonts

W, H = 1080, 1920
SAFE_TOP, SAFE_BOTTOM = 420, 1500
STYLES = ("face", "number", "scene", "footage")
FACE = Path(__file__).resolve().parents[2] / "assets" / "brand" / "presenter" / "cover_cutout.png"

_OPENING = re.compile(r"\[Visual:\s*([^\]]*)\]")
_NUMBER = re.compile(r"^number\s+([^|\]]+)", re.I)
_VALUE = re.compile(r"^([$€£]?\d[\d.,]*(?:%|[BMK](?![A-Za-z]))?)[-\s]?([A-Za-z]{1,8})?$")


def opening_number(script: str) -> tuple[str, str] | None:
    """(figure, unit) of the number card the Short opens on, exactly as the script has it; None when it opens on
    anything else. "6-week" → ("6", "week"), "$81.3B" → ("$81.3B", ""), "400MW" → ("400", "MW")."""
    first = _OPENING.search(script or "")
    if not first:
        return None
    card = _NUMBER.match(first.group(1).strip())
    value = _VALUE.match(card.group(1).strip()) if card else None
    return (value.group(1), value.group(2) or "") if value else None


def style_for(script: str, wanted: str = "", have_face: bool = True) -> str:
    """The cover style for one Short. `wanted` is the founder's choice from shorts.yaml; it wins when it can be
    honoured (a number cover needs an opening number, a face cover needs the cut-out)."""
    auto = "number" if opening_number(script) else "scene"
    if wanted == "face":
        return "face" if have_face else auto
    if wanted == "scene":
        return "scene"
    return auto


def split_title(title: str) -> tuple[str, str]:
    """(white line, yellow line): the subject, then what it did. The break falls before the first verb-like word
    ("Delays", "Urges") when at most two words stand above it, else at the most even point; "A / B" in the title sets it by hand."""
    if "/" in title:
        a, _, b = title.partition("/")
        return a.strip(), b.strip()
    words = title.split()
    if len(words) < 2:
        return title.strip(), ""
    cut = next((k for k in range(1, len(words)) if len(words[k]) > 3 and words[k].endswith("s")), 0)
    if not 1 <= cut <= 2:       # no verb near the front (a question, a long subject): the most even break
        cut = min(range(1, len(words)), key=lambda k: abs(len(" ".join(words[:k])) - len(" ".join(words[k:]))))
    return " ".join(words[:cut]), " ".join(words[cut:])


# Which drawing fits a story: the first pattern that matches the title, then the script. Order is priority.
OBJECT_WORDS: dict[str, str] = {
    "warning": r"\b(outage|down|breach|hack\w*|attack\w*|fail\w*|crash\w*|leak\w*|sabotag\w*)\b",
    "hourglass": r"\b(delay\w*|postpon\w*|slip\w*|slow\w*|wait\w*|late|paus\w*)\b",
    "money": r"\b(ipo|funding|raise[sd]?|invest\w*|billion|million|valuation|revenue|price\w*|tax\w*|deal)\b",
    "shield": r"\b(safety|safeguard\w*|regulat\w*|law|rules?|limit\w*|ban\w*|security|control\w*|standard\w*)\b",
    "chip": r"\b(chip\w*|gpu\w*|nvidia|semiconductor\w*|data ?cent(?:er|re)s?|compute)\b",
    "globe": r"\b(uae|saudi|gulf|qatar|egypt|jordan|t[uü]rkiye|turkey|africa\w*|region\w*|sovereign)\b",
    "robot": r"\b(agent\w*|robot\w*|assistant\w*|chatbot\w*|copilot)\b",
}


def object_for(title: str, script: str) -> str:
    """By the title, then the Short's first spoken line. Not the whole script: a passing "billion" in line six put a
    dollar sign on a story about a CEO's return."""
    opening = next((ln for ln in (script or "").splitlines() if ln.strip() and not ln.lstrip().startswith("[")), "")
    for text in (title, opening):
        for name, pattern in OBJECT_WORDS.items():
            if re.search(pattern, text or "", re.I):
                return name
    return "spark"


# The drawings: flat shapes on a 200x200 box, lit by the CSS glow around them.
_G = ('<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffe27a"/>'
      '<stop offset="1" stop-color="#ffb300"/></linearGradient></defs>')
OBJECTS: dict[str, str] = {
    "hourglass": '<path d="M48 14h104v18H48zM48 168h104v18H48z" fill="#7a4a12"/>'
                 '<path d="M60 32h80c0 44-28 52-28 68s28 24 28 68H60c0-44 28-52 28-68S60 76 60 32z" fill="#eaf6ff"/>'
                 '<path d="M74 52h52c-4 22-20 30-26 40-6-10-22-18-26-40zM72 168c2-26 18-30 28-44 10 14 26 18 28 44z" fill="url(#g)"/>',
    "warning": '<path d="M100 14 192 176H8z" fill="url(#g)" stroke="#000" stroke-width="10" stroke-linejoin="round"/>'
               '<path d="M90 70h20l-4 62H94z" fill="#000"/><circle cx="100" cy="152" r="11" fill="#000"/>',
    "money": '<circle cx="100" cy="100" r="86" fill="url(#g)" stroke="#000" stroke-width="10"/>'
             '<path d="M108 38v14c18 3 28 14 30 28h-22c-2-7-8-10-16-10-10 0-16 4-16 10 0 20 58 6 58 44 0 16-12 26-34 29v13H92v-13'
             'c-20-3-32-15-34-31h22c2 9 10 13 20 13 12 0 18-4 18-11 0-20-58-6-58-44 0-15 12-25 32-28V38z" fill="#000"/>',
    "shield": '<path d="M100 10 180 40v54c0 48-34 80-80 96-46-16-80-48-80-96V40z" fill="url(#g)" stroke="#000" stroke-width="10"'
              ' stroke-linejoin="round"/><path d="m62 100 26 26 52-56" fill="none" stroke="#000" stroke-width="18"'
              ' stroke-linecap="round" stroke-linejoin="round"/>',
    "chip": '<path d="M62 4h12v192H62zM94 4h12v192H94zM126 4h12v192h-12zM4 62h192v12H4zM4 94h192v12H4zM4 126h192v12H4z" fill="#eaf6ff"/>'
            '<rect x="34" y="34" width="132" height="132" rx="14" fill="url(#g)" stroke="#000" stroke-width="10"/>'
            '<rect x="72" y="72" width="56" height="56" rx="6" fill="#000"/>',
    "globe": '<circle cx="100" cy="100" r="86" fill="url(#g)" stroke="#000" stroke-width="10"/>'
             '<path d="M14 100h172M100 14v172M100 14c-44 40-44 132 0 172M100 14c44 40 44 132 0 172M30 56h140M30 144h140"'
             ' fill="none" stroke="#000" stroke-width="8"/>',
    "robot": '<path d="M94 8h12v30H94z" fill="#eaf6ff"/><circle cx="100" cy="12" r="12" fill="url(#g)" stroke="#000" stroke-width="6"/>'
             '<rect x="24" y="38" width="152" height="130" rx="26" fill="url(#g)" stroke="#000" stroke-width="10"/>'
             '<circle cx="70" cy="92" r="18" fill="#000"/><circle cx="130" cy="92" r="18" fill="#000"/>'
             '<path d="M64 134h72" stroke="#000" stroke-width="14" stroke-linecap="round"/>',
    "spark": '<path d="M100 6 122 78 194 100 122 122 100 194 78 122 6 100 78 78z" fill="url(#g)" stroke="#000"'
             ' stroke-width="10" stroke-linejoin="round"/>',
}

# Each style has its own light, so a grid of covers is not one colour.
_GROUNDS = {
    "face": ("radial-gradient(900px 700px at 78% 62%,#7a2cff 0%,rgba(122,44,255,0) 70%),"
             "radial-gradient(900px 800px at 12% 70%,#0a7bff 0%,rgba(10,123,255,0) 70%),"
             "radial-gradient(1200px 700px at 50% 22%,#1a2a8c 0%,rgba(26,42,140,0) 75%),"
             "linear-gradient(180deg,#050a2a 0%,#0b1150 45%,#12063a 100%)"),
    "number": ("radial-gradient(800px 800px at 50% 47%,#ffb300 0%,rgba(255,140,0,.55) 30%,rgba(255,120,0,0) 68%),"
               "radial-gradient(1000px 900px at 85% 80%,#7a2cff 0%,rgba(122,44,255,0) 70%),"
               "linear-gradient(180deg,#12063a 0%,#2a0d6e 50%,#12063a 100%)"),
    "scene": ("radial-gradient(760px 760px at 50% 62%,#ff3d6e 0%,rgba(255,61,110,.5) 35%,rgba(255,61,110,0) 70%),"
              "radial-gradient(1000px 900px at 10% 85%,#ff7a00 0%,rgba(255,122,0,0) 65%),"
              "radial-gradient(1000px 900px at 92% 30%,#5b2bd6 0%,rgba(91,43,214,0) 70%),"
              "linear-gradient(180deg,#14051f 0%,#3a0a3a 55%,#14051f 100%)"),
}
_GLOW = {"face": "#ffc400", "number": "#ffb300", "scene": "#ffffff"}
# Scene covers are the most common, so they come in three lights, fixed per title (the same Short always looks the same).
_SCENES = (_GROUNDS["scene"],
           ("radial-gradient(760px 760px at 50% 62%,#00c2a8 0%,rgba(0,194,168,.5) 35%,rgba(0,194,168,0) 70%),"
            "radial-gradient(1000px 900px at 10% 85%,#0a7bff 0%,rgba(10,123,255,0) 65%),"
            "radial-gradient(1000px 900px at 92% 30%,#1f8f4e 0%,rgba(31,143,78,0) 70%),"
            "linear-gradient(180deg,#03161c 0%,#06343a 55%,#03161c 100%)"),
           ("radial-gradient(760px 760px at 50% 62%,#2f7bff 0%,rgba(47,123,255,.5) 35%,rgba(47,123,255,0) 70%),"
            "radial-gradient(1000px 900px at 10% 85%,#b12cff 0%,rgba(177,44,255,0) 65%),"
            "radial-gradient(1000px 900px at 92% 30%,#00b7ff 0%,rgba(0,183,255,0) 70%),"
            "linear-gradient(180deg,#050a2a 0%,#0b1a5c 55%,#050a2a 100%)"))


def _ground(style: str, title: str) -> str:
    if style != "scene":
        return _GROUNDS[style]
    return _SCENES[sum(title.encode("utf-8")) % len(_SCENES)]


def _fit(text: str, most: float, width: float = 940, per_char: float = 0.74) -> float:
    """The largest size at which `text` stays on one line inside `width` (the display font's capitals are wide)."""
    return round(min(most, width / (per_char * max(len(text), 1))), 1)


def _plural(figure: str, unit: str) -> str:
    """ "6" + "week" reads "weeks" on the cover; symbols and short units (MW, GW) stay as written."""
    return unit + "s" if unit.isalpha() and len(unit) > 2 and unit.islower() and figure != "1" and not unit.endswith("s") else unit


def _svg(name: str, size: int) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-8 -8 216 216" width="{size}" height="{size}">'
            f'{_G}{OBJECTS.get(name, OBJECTS["spark"])}</svg>')


def _even_lines(text: str) -> list[str]:
    """The headline on one line when short, else two lines broken at the most even point."""
    words = text.split()
    if len(text) <= 16 or len(words) < 2:
        return [text]
    cut = min(range(1, len(words)), key=lambda k: abs(len(" ".join(words[:k])) - len(" ".join(words[k:]))))
    return [" ".join(words[:cut]), " ".join(words[cut:])]


# Founder 2026-12-17 (TikTok grid of near-identical tiles): one accent colour per topic, so the grid scans by
# subject; a language tag; and the presenter on some covers, not all.
ACCENTS = {"security": "#ff5a36", "money": "#3ddc84"}


def topic_for(title: str, script: str, topic_words: dict[str, list[str]] | None) -> str:
    """The Short's topic from social.topic_words (the same words the posting rules use), read in its title first."""
    for text in (title.lower(), (script or "").lower()):
        for name, words in (topic_words or {}).items():
            if any(str(w).lower() in text for w in words):
                return str(name)
    return ""


def wants_face(out_dir: Path, every: int) -> bool:
    """The presenter on this cover? `cover_face: yes/no` in reviewed/<week>/shorts.yaml decides; else one story in
    `every` (0: never), picked from the story's name so both language editions of one story agree."""
    own = _own_yaml(out_dir).get("cover_face")
    if own is not None:
        return str(own).strip().lower() in ("yes", "true", "1", "on")
    if not every:
        return False
    import zlib
    story = re.sub(r"-(en|ar)$", "", out_dir.name)
    return zlib.crc32(story.encode()) % int(every) == 0


def footage_html(title: str, footage: bytes, breaking: bool, rtl: bool, accent: str = "",
                 face_png: bytes | None = None, lang_tag: bool = False) -> str:
    """Founder 2026-12-15, option A: a frame of the Short's own footage fills the cover; the company (before a colon)
    sits in gold above a headline of one or two lines, bottom-aligned inside the centre square.
    Founder 2026-12-17: `accent` replaces the gold (one colour per topic); `face_png` puts the presenter's cut-out above
    the words; `lang_tag` adds EN / عربي inside the centre square."""
    gold = accent or GOLD
    kicker, _, head = title.partition(":") if ":" in title else ("", "", title)
    kicker, head = kicker.strip(), head.strip()
    lines = _even_lines(head)
    font, per = ("Kufi,Naskh,sans-serif", 0.68) if rtl else (f"{DISPLAY}", 0.7)   # 0.56 let a short Arabic line run off the cover (2026-12-17)
    size = round(min(130.0, 940 / (per * max(len(x) for x in lines))), 1)
    head_top = round(1480 - len(lines) * size * 1.2, 1)
    side = "right" if rtl else "left"
    upper = "" if rtl else "text-transform:uppercase;"
    pill = f'<div class="pill" style="top:440px">{"عاجل" if rtl else "BREAKING"}</div>' if breaking else ""
    rows = "".join(f'<div class="h{i + 1}">{html.escape(x)}</div>' for i, x in enumerate(lines))
    kick_top = head_top - 100 if kicker else head_top
    face_h = max(0.0, kick_top - 30 - SAFE_TOP)          # the cut-out stands on the words, its head inside the square
    face = (f'<img class="face" src="data:image/png;base64,{base64.b64encode(face_png).decode()}" alt="" '
            f'style="top:{kick_top - 30 - face_h:.0f}px;height:{face_h:.0f}px">' if face_png and face_h >= 300 else "")
    tag = f'<div class="lang" style="top:{SAFE_TOP + 26}px">{"عربي" if rtl else "EN"}</div>' if lang_tag else ""
    body = (f'<div class="bg"></div><div class="shade"></div>{face}'
            f'<div class="show"><i></i>{html.escape(SHOW_AR if rtl else SHOW_EN)}</div>{tag}'
            + (f'<div class="kicker edge2" style="top:{head_top - 100}px">{html.escape(kicker)}</div>' if kicker else "")
            + f'<div class="head edge2" style="top:{head_top}px">{rows}</div>'
            f'<div class="rule" style="top:{head_top + len(lines) * size * 1.2 + 24:.0f}px"></div>{pill}')
    pic = "data:image/jpeg;base64," + base64.b64encode(footage).decode()
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{_fonts()}
html,body{{margin:0;width:{W}px;height:{H}px;overflow:hidden}}
body{{position:relative;font-family:{font};font-weight:800;color:#fff;background:#0d0524}}
.bg{{position:absolute;inset:0;background:url({pic}) center/cover}}
.shade{{position:absolute;inset:0;background:linear-gradient(180deg,rgba(13,5,36,.75) 0%,rgba(13,5,36,0) 20%,
rgba(13,5,36,0) 38%,rgba(13,5,36,.82) 58%,rgba(13,5,36,.9) 80%,rgba(13,5,36,.7) 100%)}}
.show{{position:absolute;{side}:70px;top:90px;font:600 38px/1 {font};color:rgba(255,255,255,.85)}}
.show i{{display:inline-block;width:14px;height:14px;border-radius:50%;background:{gold};margin-inline-end:16px;vertical-align:middle}}
.edge2{{position:absolute;{side}:70px;text-shadow:0 6px 30px rgba(0,0,0,.6);white-space:nowrap;{upper}}}
.kicker{{font:700 64px/1 {font};color:{gold}}}
.head{{font-size:{size}px;line-height:1.2;font-weight:800}}
.h2{{color:{gold}}}
.rule{{position:absolute;{side}:70px;width:180px;height:10px;background:{gold}}}
.face{{position:absolute;{"left" if rtl else "right"}:-40px;filter:drop-shadow(0 12px 30px rgba(0,0,0,.55))}}
.lang{{position:absolute;right:70px;font:700 40px/1 {font};color:#fff;border:3px solid {gold};padding:10px 18px;
background:rgba(13,5,36,.55)}}
.pill{{position:absolute;left:60px;font-size:44px;line-height:1;letter-spacing:.04em;color:#fff;background:#e5121f;
padding:14px 24px;transform:rotate(-3deg);box-shadow:0 8px 0 #000}}
</style></head><body dir="{"rtl" if rtl else "ltr"}">{body}</body></html>"""


GOLD = "#f5c242"
SHOW_AR, SHOW_EN = "أسبوع الذكاء الاصطناعي", "AI This Week"


def cover_html(style: str, title: str, number: tuple[str, str] | None = None, obj: str = "spark",
               face_png: bytes | None = None, breaking: bool = True, rtl: bool = False,
               footage: bytes | None = None, accent: str = "", lang_tag: bool = False) -> str:
    """One cover as an HTML page for the card renderer."""
    if style == "footage" and footage:
        return footage_html(title, footage, breaking, rtl, accent=accent, face_png=face_png, lang_tag=lang_tag)
    a, b = split_title(title)
    upper = "" if rtl else "text-transform:uppercase;"
    # founder 2026-12-15: Arabic covers say «عاجل», English ones BREAKING
    pill = f'<div class="pill" style="top:440px">{"عاجل" if rtl else "BREAKING"}</div>' if breaking else ""
    glow = _GLOW[style]
    if style == "number" and number:
        figure, unit = number
        words = title.replace("/", " ")
        unit_text = _plural(figure, unit)
        # one column, stacked: the figure, its unit, then the title on two lines at most
        body = (f'<div class="num edge" style="top:500px"><div class="fig">{html.escape(figure)}</div>'
                + (f'<div class="unit">{html.escape(unit_text)}</div>' if unit else "")
                + f'<div class="line">{html.escape(words)}</div></div>'
                # a bare figure ("$81.3B") leaves the lower half empty: the story's object fills it
                + ("" if unit else f'<div class="obj" style="left:330px;top:1040px">{_svg(obj, 420)}</div>'))
        extra = (f".fig{{font-size:{_fit(figure, 470, 900)}px;line-height:.95;color:#ffc400;-webkit-text-stroke:30px #000}}"
                 f".unit{{font-size:{_fit(unit_text, 190, 860)}px;line-height:1;color:#ffc400}}"
                 f".line{{font-size:{_fit(words, 104, 900 * 1.8)}px;line-height:1.04;color:#fff;-webkit-text-stroke:16px #000;"
                 f"margin:34px auto 0;width:960px}}"
                 f".obj{{position:absolute;filter:drop-shadow(0 0 50px #fff) drop-shadow(0 14px 0 rgba(0,0,0,.5))}}")
    else:
        two = len(b) > 14                                # a long second line wraps once instead of shrinking away
        l1, l2 = _fit(a, 200), _fit(b, 170, 940 * (1.8 if two else 1)) if b else 0
        face = ""
        if style == "face" and face_png:
            face = (f'<img class="face" src="data:image/png;base64,{base64.b64encode(face_png).decode()}" alt="">'
                    f'<div class="foot"></div>')
        low = 60 if two else 0                           # the object and the face move down under a wrapped line
        where = (f"left:50px;top:{1010 + low}px", 320) if face else (f"left:{270 + low // 2}px;top:{930 + low}px", 540 - low)
        body = (f'<div class="obj" style="{where[0]}">{_svg(obj, where[1])}</div>{face}'
                f'<div class="words edge" style="top:520px"><div class="l1">{html.escape(a)}</div>'
                + (f'<div class="l2">{html.escape(b)}</div>' if b else "") + "</div>")
        extra = (f".l1{{font-size:{l1}px;color:#fff;white-space:nowrap}}"
                 f".l2{{font-size:{l2}px;color:#ffc400;margin:18px auto 0;width:980px;line-height:1.02}}"
                 f".obj{{position:absolute;filter:drop-shadow(0 0 50px {glow}) drop-shadow(0 14px 0 rgba(0,0,0,.5))}}"
                 f".face{{position:absolute;left:50%;top:{985 + low}px;width:1760px;transform:translateX(-40%);"
                 "filter:drop-shadow(0 0 5px #fff) drop-shadow(0 0 5px #fff) drop-shadow(0 0 26px #5ec8ff) drop-shadow(0 0 70px #7a2cff)}}"
                 ".foot{position:absolute;left:0;right:0;bottom:0;height:300px;background:linear-gradient(180deg,transparent,rgba(0,0,0,.55))}")
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{_fonts()}
html,body{{margin:0;width:{W}px;height:{H}px;overflow:hidden}}
body{{position:relative;font-family:{DISPLAY};font-weight:800;letter-spacing:-.035em;{upper}background:{_ground(style, title)}}}
.rays{{position:absolute;left:-460px;top:160px;width:2000px;height:2000px;opacity:.17;
background:repeating-conic-gradient(from 0deg at 50% 50%,#fff 0deg 4deg,transparent 4deg 14deg);
-webkit-mask-image:radial-gradient(circle at 50% 50%,#000 0%,transparent 62%)}}
.pill{{position:absolute;left:60px;font-size:44px;line-height:1;letter-spacing:.04em;color:#fff;background:#e5121f;
padding:14px 24px;transform:rotate(-3deg);box-shadow:0 8px 0 #000}}
.edge{{position:absolute;left:0;width:{W}px;text-align:center;paint-order:stroke fill;-webkit-text-stroke:22px #000;
filter:drop-shadow(0 14px 0 #000) drop-shadow(0 0 40px rgba(0,0,0,.6))}}
.words{{line-height:.98}}
{extra}
</style></head><body dir="{"rtl" if rtl else "ltr"}"><div class="rays"></div>{body}{pill}</body></html>"""


REVIEWED = Path(__file__).resolve().parents[2] / "reviewed"


def _own_yaml(out_dir: Path) -> dict[str, Any]:
    own = REVIEWED / out_dir.name / "shorts.yaml"
    if not own.exists():
        return {}
    import yaml
    return yaml.safe_load(own.read_text(encoding="utf-8")) or {}


def wanted_styles(out_dir: Path) -> dict[str, str]:
    """The founder's choices from reviewed/<week>/shorts.yaml: `cover: face` for the whole week (a breaking Short
    is one week folder), or `covers: {<section title>: face}` per Short of an episode."""
    data = _own_yaml(out_dir)
    found = {str(k).strip().lower(): str(v).strip().lower() for k, v in (data.get("covers") or {}).items()}
    if data.get("cover"):
        found[""] = str(data["cover"]).strip().lower()
    return found


def cover_clip_url(out_dir: Path) -> str | None:
    """The clip a footage cover is taken from: the Short's own b-roll (reviewed/<week>/visuals.yaml), the one whose
    key contains shorts.yaml's `cover_shot`, else the first."""
    import yaml
    f = REVIEWED / out_dir.name / "visuals.yaml"
    if not f.exists():
        return None
    clips = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    pick = str(_own_yaml(out_dir).get("cover_shot") or "").strip().lower()
    for k, v in clips.items():
        urls = [v] if isinstance(v, str) else list(v or [])
        if urls and (not pick or pick in str(k).lower()):
            return str(urls[0])
    return None


def cover_footage(out_dir: Path) -> bytes | None:
    """A 1080x1920 JPEG frame of the cover clip, `cover_at` seconds in (shorts.yaml, default 3). None when there is no
    clip or it cannot be fetched: the cover then falls back to the drawn style, and a cover never stops a Short."""
    import logging
    import subprocess
    import tempfile
    from pipeline.post.visual_assets import media_cache, own_clip
    url = cover_clip_url(out_dir)
    if not url:
        return None
    try:
        clip = own_clip("cover", {"cover": [url]}, media_cache("own"))
        at = str(float(_own_yaml(out_dir).get("cover_at") or 3))
        with tempfile.TemporaryDirectory() as tmp:
            jpg = Path(tmp) / "frame.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", at, "-i", str(clip), "-frames:v", "1", "-vf",
                            "scale=-2:1920:flags=lanczos,crop=1080:1920", "-q:v", "3", str(jpg)],
                           check=True, capture_output=True)
            return jpg.read_bytes()
    except Exception as exc:  # noqa: BLE001 - any failure means the drawn cover instead
        logging.getLogger(__name__).warning("No footage cover for %s: %s", out_dir.name, exc)
        return None


def render(renderer: Any, made: list[dict[str, Any]], script: str, out_dir: Path, rtl: bool = False,
           cfg: dict[str, Any] | None = None) -> None:
    """A cover beside each Short in `made` (shorts.build's records), which gain `cover` and `cover_style`.
    Only a breaking Short (a `-brk-` folder) carries the red tag: an explainer or an episode's Short is not news.
    `tag: none` in its shorts.yaml drops the tag from a story posted days later (founder 2026-12-15)."""
    breaking = "-brk-" in out_dir.name and str(_own_yaml(out_dir).get("tag", "")).strip().lower() != "none"
    wanted = wanted_styles(out_dir)
    face = FACE.read_bytes() if FACE.exists() else None
    cover_cfg = (((cfg or {}).get("post") or {}).get("shorts") or {}).get("cover") or {}
    topic_words = ((cfg or {}).get("social") or {}).get("topic_words") or {}
    face_here = bool(face) and wants_face(out_dir, int(cover_cfg.get("face_every", 3)))
    footage: list[bytes | None] = []                 # fetched once, and only when some Short wants it
    for m in made:
        title = str(m.get("title") or "")
        part = _own_part(script, title)
        want = wanted.get(title.strip().lower(), wanted.get("", ""))
        # founder 2026-12-15: a breaking Short's cover is its own footage unless the founder chose another style
        if want == "footage" or ("-brk-" in out_dir.name and not want):
            if not footage:
                footage.append(cover_footage(out_dir))
        frame = footage[0] if footage else None
        style = "footage" if frame else style_for(part, "" if want == "footage" else want, have_face=bool(face))
        topic = topic_for(title, part, topic_words) if style == "footage" else ""
        with_face = style == "face" or (style == "footage" and face_here)
        page = cover_html(style, title, opening_number(part), object_for(title, part), face if with_face else None,
                          breaking=breaking, rtl=rtl, footage=frame,
                          accent=ACCENTS.get(topic, "") if cover_cfg.get("topic_accent", True) else "",
                          lang_tag=bool(cover_cfg.get("lang_tag", True)))
        name = Path(str(m["file"])).stem + "_cover.png"
        renderer.still(page, out_dir / "shorts" / name)
        m["cover"], m["cover_style"] = name, style
        if style == "footage":
            m["cover_topic"], m["cover_face"] = topic, bool(face and face_here)
        jpeg_copy(out_dir / "shorts" / name)


def jpeg_copy(png: Path) -> Path | None:
    """The cover again as a JPEG beside it (Instagram takes nothing else), made here because the render has ffmpeg
    and the posting job has none (2026-12-03: two Reels went out without their cover). A copy that cannot be made is
    left out and said so: a cover never stops a Short."""
    import logging
    import subprocess
    jpg = png.with_suffix(".jpg")
    try:
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(png), "-q:v", "2", str(jpg)], capture_output=True, text=True)
    except OSError as exc:
        logging.getLogger(__name__).warning("Cover JPEG not made for %s: %s", png.name, exc)
        return None
    if r.returncode != 0 or not jpg.exists():
        logging.getLogger(__name__).warning("Cover JPEG not made for %s: %s", png.name, r.stderr.strip()[-200:])
        return None
    return jpg


def _own_part(script: str, title: str) -> str:
    """The script section a Short was cut from (by its title), or the whole script for a one-story Short."""
    parts = re.split(r"(?m)^(?=\[Section:)", script or "")
    for p in parts:
        if p.lower().startswith(f"[section: {title.strip().lower()}]"):
            return p
    return script or ""
