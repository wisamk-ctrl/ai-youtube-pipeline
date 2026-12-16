"""Thumbnails A and B for the evergreen «AI in the Gulf» explainers (S2E01–S2E07), both editions (founder 2026-12-16).

Each side gets the story's own picture from Pixabay (a photo, or a frame of a Pixabay video) behind the stored words
(`thumbnail_text_<lang>` = A, the episode's question; `thumbnail_text_b_<lang>` = B, for YouTube Test & Compare), in
the explainer series' «paper» identity with the series badge. A and B differ in picture and in composition:
A sets the words on a paper panel beside the picture, B sets them white over the picture.

    PIXABAY_API_KEY=… python scripts/thumb_mockups.py fetch  <out>     # candidates per side, then render
    python scripts/thumb_mockups.py render <out>                        # render again from <out>/candidates

<out>/candidates/<ep>_<side>/NN_<photo|video>_<id>.jpg and manifest.json (the Pixabay page and the query of every
candidate); <out>/thumbs/<folder>_<A|B>.jpg (1920x1080 JPG under 2 MB); <out>/chosen.md lists each pick.
A side's `pick` (a Pixabay id) pins a candidate; otherwise the first candidate of the side's preferred kind.
"""
from __future__ import annotations

import base64
import html
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
W, H = 1920, 1080
MAX_BYTES = 2 * 1024 * 1024
PER_QUERY_PHOTOS, PER_QUERY_VIDEOS = 6, 3

FOLDERS = ["2026-s2e01-arabic-ai-models", "2026-s2e02-uae-ai-whos-who", "2026-s2e03-saudi-ai-buildout",
           "2026-s2e04-sovereign-ai", "2026-s2e05-gulf-data-centres", "2026-s2e06-ai-rules-in-the-gulf",
           "2026-s2e07-beyond-uae-and-saudi"]

# Per episode and side: Pixabay searches in order, the preferred kind, an optional pinned id, where the picture's
# subject sits (CSS object-position), and the accent words per edition (must occur in the stored words).
PLAN: dict[str, dict[str, dict]] = {
    "s2e01": {  # Arabic is about 0.5% of web data
        "A": {"pick": 1836525, "focus": "center 80%", "queries": ["arabic keyboard", "arabic calligraphy", "arabic text"], "kind": "photo",
              "accent": {"ar": "نصف بالمئة", "en": "0.5%"}},
        "B": {"pick": 6769577, "queries": ["arabic newspaper", "arabic book", "arabic letters"], "kind": "photo",
              "accent": {"ar": "نصف", "en": "HALF"}},
    },
    "s2e02": {  # G42, MGX, MBZUAI: who runs AI in the UAE (all in Abu Dhabi)
        "A": {"pick": 3667902, "queries": ["abu dhabi skyline", "abu dhabi"], "kind": "photo",
              "accent": {"ar": "الذكاء؟", "en": "UAE AI?"}},
        "B": {"pick": 8499602, "queries": ["masdar city", "abu dhabi corniche", "abu dhabi night"], "kind": "photo",
              "accent": {"ar": "استراتيجية واحدة؟", "en": "1 PLAN?"}},
    },
    "s2e03": {  # HUMAIN: 600,000 chips planned, 35,000 cleared
        "A": {"pick": 1201074, "queries": ["gpu chip", "graphics card", "computer chip"], "kind": "photo",
              "accent": {"ar": "الشرائح؟", "en": "CHIPS?"}},
        "B": {"pick": 2197496, "queries": ["riyadh skyline", "riyadh"], "kind": "photo",
              "accent": {"ar": "35,000", "en": "35,000"}},
    },
    "s2e04": {  # sovereign AI: who owns the Gulf's compute; the 270-day deadline for G42 and Core42 (US export rule)
        "A": {"pick": 240062, "queries": ["server room", "data center"], "kind": "photo",
              "accent": {"ar": "الخليج؟", "en": "GULF AI?"}},
        "B": {"pick": 2818664, "queries": ["microchip", "semiconductor", "circuit board"], "kind": "photo",
              "accent": {"ar": "270 يومًا", "en": "270-DAY"}},
    },
    "s2e05": {  # the Gulf's gigawatt data-centre build-out
        "A": {"pick": 4666566, "queries": ["power lines desert", "electricity pylons", "high voltage"], "kind": "photo",
              "accent": {"ar": "5 غيغاواط؟", "en": "5 GIGAWATTS?"}},
        "B": {"pick": 242599, "queries": ["data center", "server racks"], "kind": "video",
              "accent": {"ar": "5", "en": "5"}},
    },
    "s2e06": {  # which data-protection law covers your AI tool (UAE onshore, DIFC, ADGM; Saudi; Qatar)
        "A": {"pick": 3577254, "focus": "62% center", "queries": ["gavel", "law books", "justice"], "kind": "photo",
              "accent": {"ar": "قانون", "en": "LAW"}},
        "B": {"pick": 168485, "queries": ["chatbot", "artificial intelligence laptop", "ai smartphone"], "kind": "photo",
              "accent": {"ar": "ثلاثة قوانين", "en": "THREE LAWS"}},
    },
    "s2e07": {  # beyond the UAE and Saudi: Qatar first, then Egypt, Türkiye, Jordan
        "A": {"pick": 3566340, "focus": "68% center", "queries": ["doha skyline", "doha"], "kind": "photo",
              "accent": {"ar": "النتائج؟", "en": "DELIVERS?"}},
        "B": {"pick": 7637962, "queries": ["middle east globe", "globe network", "earth network"], "kind": "video",
              "accent": {"ar": "الأخرى", "en": "OTHER"}},
    },
}

PAPER = {"ground": "#F4F4F6", "text": "#17141F", "accent": "#5B2BD6", "on_accent": "#F4F4F6", "quiet": "#6B6680",
         "rule": "#C9A227"}


def ep_key(folder: str) -> str:
    return re.match(r"^\d{4}-(s\d+e\d+)", folder).group(1)


# ── Pixabay ─────────────────────────────────────────────────────────────────
def _get(url: str, params: dict) -> dict:
    for n in range(6):
        r = requests.get(url, params=params, timeout=30)
        if r.status_code != 429 or n == 5:
            break
        time.sleep(float(r.headers.get("X-RateLimit-Reset") or 10) + 1 + n * 5)
    r.raise_for_status()
    return r.json()


def photos(q: str, key: str) -> list[dict]:
    d = _get("https://pixabay.com/api/", {"key": key, "q": q, "image_type": "photo", "orientation": "horizontal",
                                          "safesearch": "true", "per_page": PER_QUERY_PHOTOS, "min_width": 1280})
    return [{"kind": "photo", "id": h["id"], "page": h["pageURL"], "tags": h.get("tags", ""), "src": h["largeImageURL"],
             "user": h.get("user", "")} for h in d.get("hits") or []]


def videos(q: str, key: str) -> list[dict]:
    d = _get("https://pixabay.com/api/videos/", {"key": key, "q": q, "safesearch": "true",
                                                 "per_page": max(3, PER_QUERY_VIDEOS)})
    out = []
    for h in (d.get("hits") or [])[:PER_QUERY_VIDEOS]:
        v = h.get("videos") or {}
        f = next((v[k] for k in ("large", "medium") if (v.get(k) or {}).get("url") and v[k].get("width", 0) >= 1280),
                 None)
        if f:
            out.append({"kind": "video", "id": h["id"], "page": h["pageURL"], "tags": h.get("tags", ""), "src": f["url"],
                        "duration": h.get("duration", 0), "user": h.get("user", "")})
    return out


def fetch(out: Path) -> None:
    key = os.environ["PIXABAY_API_KEY"]
    for ep, sides in PLAN.items():
        for side, spec in sides.items():
            d = out / "candidates" / f"{ep}_{side}"
            d.mkdir(parents=True, exist_ok=True)
            seen, cands = set(), []
            for q in spec["queries"]:
                for c in photos(q, key) + videos(q, key):
                    if (c["kind"], c["id"]) in seen:
                        continue
                    seen.add((c["kind"], c["id"]))
                    c["query"] = q
                    dest = d / f"{len(cands):02d}_{c['kind']}_{c['id']}.jpg"
                    try:
                        if c["kind"] == "photo":
                            dest.write_bytes(requests.get(c["src"], timeout=60).content)
                        else:
                            at = min(max(float(c.get("duration") or 6) * 0.4, 1.0), 6.0)
                            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{at:.1f}",
                                            "-i", c["src"], "-frames:v", "1", "-vf", "scale=1920:-2", "-q:v", "2",
                                            str(dest)], check=True, timeout=180)
                    except Exception as exc:  # noqa: BLE001 — one candidate that will not load is skipped
                        print(f"  skip {c['page']}: {exc}")
                        continue
                    c["file"] = dest.name
                    cands.append(c)
            (d / "manifest.json").write_text(json.dumps(cands, indent=1, ensure_ascii=False), encoding="utf-8")
            print(f"{ep} {side}: {len(cands)} candidates")


def choose(out: Path, ep: str, side: str) -> dict:
    spec = PLAN[ep][side]
    d = out / "candidates" / f"{ep}_{side}"
    cands = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    if not cands:
        raise SystemExit(f"{ep} {side}: no candidates")
    pick = spec.get("pick")
    if pick:
        hit = [c for c in cands if str(c["id"]) == str(pick)]
        if not hit:
            raise SystemExit(f"{ep} {side}: pinned id {pick} is not among the candidates")
        c = hit[0]
    else:
        c = next((c for c in cands if c["kind"] == spec.get("kind", "photo")), cands[0])
    return dict(c, path=str(d / c["file"]))


# ── Rendering ───────────────────────────────────────────────────────────────
def _face(name: str, rel: str, fmt: str) -> str:
    b64 = base64.b64encode((ROOT / rel).read_bytes()).decode()
    return f"@font-face{{font-family:{name};src:url(data:font/{fmt};base64,{b64}) format('{fmt}')}}\n"


FONTS = ""


def fonts() -> str:
    global FONTS
    if not FONTS:
        FONTS = (_face("Kufi", "lowerthird/fonts/display.ttf", "truetype") + _face("Display", "assets/fonts/sora.woff2", "woff2")
                 + _face("Sans", "assets/fonts/inter.woff2", "woff2") + _face("Mono", "assets/fonts/jetbrainsmono.woff2", "woff2"))
    return FONTS


def words_html(text: str, accent: str) -> str:
    if accent and accent in text:
        a, b = text.split(accent, 1)
        return f"{html.escape(a)}<b>{html.escape(accent)}</b>{html.escape(b)}"
    return html.escape(text)


def badge_text(folder: str, lang: str) -> str:
    from pipeline.post.theme import badge_ar, week_badge
    badge = week_badge(folder) or week_badge(re.sub(r"-en$", "", folder))
    return badge_ar(badge) if lang == "ar" else badge


DOT = '<span class="dot">·</span>'

FIT_JS = """
() => { const box = document.querySelector('.box'), w = document.querySelector('.words');
  let s = parseFloat(getComputedStyle(w).fontSize);
  while ((w.scrollWidth > box.clientWidth + 1 || w.offsetHeight > box.clientHeight) && s > 40) {
    s -= 3; w.style.fontSize = s + 'px'; }
  return s; }
"""


def page(folder: str, side: str, text: str, img: Path, focus: str) -> str:
    lang = "en" if folder.endswith("-en") else "ar"
    rtl = lang == "ar"
    near, far = ("right", "left") if rtl else ("left", "right")
    ep = ep_key(folder)
    accent = PLAN[ep][side].get("accent", {}).get(lang, "")
    p = PAPER
    b64 = base64.b64encode(img.read_bytes()).decode()
    badge = html.escape(badge_text(folder, lang)).replace("·", DOT)
    brand = ('أسبوع الذكاء الاصطناعي ' + DOT + ' <b>ببساطة</b>') if rtl else ('AI This Week ' + DOT + ' <b>Explained</b>')
    face = "Kufi,Display,sans-serif" if rtl else "Display,Kufi,sans-serif"
    small = "Kufi,Sans,sans-serif" if rtl else "Mono,Sans,monospace"
    lh = 1.22 if rtl else 1.0
    track = "0" if rtl else "-.02em"
    upper = "none" if rtl else "uppercase"
    badge_track = "0" if rtl else ".14em"
    pad = W * 0.055
    if side == "A":       # the words on a paper panel at the reading side, the picture beside it
        pw = W * 0.6
        poly = "polygon(0 0,100% 0,100% 100%,13% 100%)" if rtl else "polygon(0 0,100% 0,87% 100%,0 100%)"
        layer = f"""
.bg{{{near}:auto;{far}:0;width:{W - pw * 0.87 + 24:.0f}px}}
.edge{{position:absolute;top:0;bottom:0;{near}:0;width:{pw + 16:.0f}px;background:{p['accent']};clip-path:{poly}}}
.panel{{position:absolute;top:0;bottom:0;{near}:0;width:{pw:.0f}px;background:{p['ground']};clip-path:{poly}}}
.badge{{background:{p['accent']};color:{p['on_accent']}}}
.box{{width:{pw - pad - pw * 0.13 - 30:.0f}px}}
.words{{color:{p['text']}}} .words b{{color:{p['accent']}}}
.brand{{color:{p['quiet']}}} .brand b{{color:{p['text']}}}"""
        shapes = '<div class="edge"></div><div class="panel"></div>'
    else:                 # B: the picture full frame, the words white over a dark fall-off on the reading side
        grad = f"linear-gradient(to {far},rgba(14,11,26,.93) 0%,rgba(14,11,26,.82) 38%,rgba(14,11,26,.35) 68%,rgba(14,11,26,0) 92%)"
        layer = f"""
.shade{{position:absolute;inset:0;background:{grad}}}
.foot{{position:absolute;left:0;right:0;bottom:0;height:{H * 0.2:.0f}px;background:linear-gradient(to top,rgba(14,11,26,.7),rgba(14,11,26,0))}}
.badge{{background:{p['ground']};color:{p['accent']}}}
.box{{width:{W * 0.6:.0f}px}}
.words{{color:#FFFFFF;text-shadow:0 4px 24px rgba(0,0,0,.45)}} .words b{{color:#BFA8FF}}
.brand{{color:#D9D6E3}} .brand b{{color:#FFFFFF}}"""
        shapes = '<div class="shade"></div><div class="foot"></div>'
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{fonts()}
html,body{{margin:0;width:{W}px;height:{H}px;overflow:hidden;background:{p['text']}}}
.bg{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:{focus}}}
.badge{{position:absolute;{near}:{pad:.0f}px;top:{H * 0.08:.0f}px;font:700 {H * 0.04:.0f}px/1 {small};letter-spacing:{badge_track};
text-transform:{upper};padding:.45em .75em .5em}}
.box{{position:absolute;{near}:{pad:.0f}px;top:{H * 0.2:.0f}px;height:{H * 0.58:.0f}px;display:flex;align-items:center}}
.words{{width:100%;text-align:{near};font:800 {H * 0.27:.0f}px/{lh} {face};letter-spacing:{track};text-transform:{upper};
text-wrap:balance;hyphens:none;word-break:keep-all;overflow-wrap:normal}}
.words b{{font-weight:800}}
.rule{{position:absolute;{near}:{pad:.0f}px;bottom:{H * 0.155:.0f}px;width:{W * 0.07:.0f}px;height:{H * 0.009:.0f}px;background:{p['rule']}}}
.brand{{position:absolute;{near}:{pad:.0f}px;bottom:{H * 0.065:.0f}px;font:500 {H * 0.042:.0f}px/1 {'Kufi,Sans' if rtl else 'Sans'},sans-serif}}
.brand b{{font-weight:700}}
.dot{{font-family:Sans,sans-serif;font-weight:900;margin:0 .12em}}
{layer}
</style></head><body><img class="bg" src="data:image/jpeg;base64,{b64}" alt="">{shapes}
<div class="badge" dir="{'rtl' if rtl else 'ltr'}">{badge}</div>
<div class="box"><div class="words" dir="{'rtl' if rtl else 'ltr'}" lang="{lang}">{words_html(text, accent)}</div></div>
<div class="rule"></div><div class="brand" dir="{'rtl' if rtl else 'ltr'}">{brand}</div></body></html>"""


def stored_words(folder: str) -> tuple[str, str]:
    from pipeline.publish.packaging_check import load
    pkg = load(ROOT / "reviewed" / folder)
    if not pkg.thumbnail_text_a or not pkg.thumbnail_text_b:
        raise SystemExit(f"{folder}: thumbnail words missing")
    return pkg.thumbnail_text_a, pkg.thumbnail_text_b


def render(out: Path) -> None:
    from playwright.sync_api import sync_playwright
    dest = out / "thumbs"
    dest.mkdir(parents=True, exist_ok=True)
    lines = ["| folder | side | words | query | picture |", "|---|---|---|---|---|"]
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception:  # noqa: BLE001 — the sandbox's own Chromium
            browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or "/opt/pw-browsers/chromium")
        pg = browser.new_page(viewport={"width": W, "height": H})
        for base in FOLDERS:
            ep = ep_key(base)
            for folder in (base, base + "-en"):
                a, b = stored_words(folder)
                for side, text in (("A", a), ("B", b)):
                    c = choose(out, ep, side)
                    pg.set_content(page(folder, side, text, Path(c["path"]), PLAN[ep][side].get("focus", "center")),
                                   wait_until="load")
                    size = pg.evaluate("document.fonts.ready.then(() => (" + FIT_JS + ")())")
                    f = dest / f"{folder}_{side}.jpg"
                    for q in (90, 84, 78, 70):
                        pg.screenshot(path=str(f), type="jpeg", quality=q)
                        if f.stat().st_size < MAX_BYTES:
                            break
                    print(f"{folder} {side}: «{text}» on {c['kind']} {c['page']} (query: {c['query']}), "
                          f"type {size:.0f}px, {f.stat().st_size // 1024} KB")
                    lines.append(f"| {folder} | {side} | {text} | {c['query']} | {c['page']} |")
        browser.close()
    (out / "chosen.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    mode, out = sys.argv[1], Path(sys.argv[2])
    if mode == "fetch":
        fetch(out)
    render(out)
