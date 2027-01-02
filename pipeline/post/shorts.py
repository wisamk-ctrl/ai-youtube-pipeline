"""
Native 9:16 Shorts from the edited episode (review 2026-11-07, Tier 2: the old centre crop cut
the cards in half).

Picking (when no spans are given): 2–3 story sections of the script, each cut from the section's
first sentence to a sentence end, 30–58 s, one story each. The cold open, the outro and a
quick-fire round (several stories) are never used. Times come from the script-exact captions:
every sentence starts a new caption (script_captions flushes on a sentence end), so a sentence is
found by the caption that begins with its first words.

Layout, 1080×1920:
    top band     big Arabic title (the section's own title from the script)
    middle band  the edit's picture for that span, scaled to the full width
    behind both  the same picture, blurred and darkened, filling the frame
    lower band   the captions (script-exact)
    last 2 s     «الحلقة الكاملة على القناة» card, the voice already finished

Each Short varies slightly (title position, colour, band position) so a channel of Shorts does
not read as one template (YouTube's 2025 "inauthentic / mass-produced" rule).

Outputs output/<week>/shorts/short_NN.mp4, its cover short_NN_cover.png (post/short_cover.py) and shorts/shorts.json.
"""

from __future__ import annotations

import html
import json
import logging
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from pipeline.language import ui
from pipeline.post.theme import HOUSE, Theme
from pipeline.post.visual_assets import DISPLAY, GOLD, MONO, NAVY, SAND, TEXT, _fonts, leading
from pipeline.script_format import MARKER_RE, caption_text, spoken_text, spoken_words

log = logging.getLogger(__name__)

W, H = 1080, 1920
CARD_SECONDS = 2.0
OUTRO = Path(__file__).resolve().parents[2] / "assets" / "brand" / "shorts_outro_en.wav"   # "For the full story…"
SENTENCE_END = (".", "؟", "?", "!", "…")
SKIP_TITLES = ("سريع", "سريعة", "quick", "خلاصة", "ختام", "الختام")   # quick-fire rounds, outros

# Per-Short variations: (title band top as a share of the top band, title colour, title backing,
# middle band offset in px from centre). Cycled, so Shorts 1–3 of an episode all differ.
VARIANTS = [
    {"title_top": 0.30, "color": SAND, "pill": "rgba(30,10,71,.0)", "bar": GOLD, "mid": 0},
    {"title_top": 0.42, "color": NAVY, "pill": GOLD, "bar": SAND, "mid": -60},
    {"title_top": 0.22, "color": GOLD, "pill": "rgba(30,10,71,.9)", "bar": SAND, "mid": 60},
]



def _ink(theme: Theme | None) -> tuple[str, str, str]:
    """(ground, text, accent) of the Shorts' cards: the house names (NAVY, SAND, GOLD) or the theme's own."""
    t = theme or HOUSE
    return (NAVY, SAND, GOLD) if t is HOUSE or t == HOUSE else (t.ground, t.text, t.accent)


def variants(theme: Theme | None = None) -> list[dict[str, Any]]:
    """The title variants for a theme. A light theme's title always sits on an opaque plate: the blurred band
    behind it is a light grey on those episodes, where the house's bare light type would not read."""
    t = theme or HOUSE
    if not t.light:
        return VARIANTS
    return [{"title_top": 0.30, "color": t.text, "pill": t.panel, "bar": t.rule, "mid": 0},
            {"title_top": 0.42, "color": t.on_accent, "pill": t.accent, "bar": t.rule, "mid": -60},
            {"title_top": 0.22, "color": t.accent, "pill": t.panel, "bar": t.rule, "mid": 60}]


@dataclass
class Span:
    title: str
    start: float
    end: float


@dataclass
class _Sentence:
    words: list[str]          # caption-form words
    start: float | None = None


# ── Picking ─────────────────────────────────────────────────────────────────
def _sections(script: str) -> list[tuple[str, str]]:
    """(title, body) per [Section]; text before the first section is ignored."""
    out: list[tuple[str, str]] = []
    marks = [m for m in MARKER_RE.finditer(script) if m.group("body").strip().lower().startswith("section")]
    for k, m in enumerate(marks):
        title = m.group("body").partition(":")[2].strip()
        body = script[m.end(): marks[k + 1].start() if k + 1 < len(marks) else len(script)]
        out.append((title, body))
    return out


def _sentences(body: str) -> list[_Sentence]:
    words = [caption_text(t).strip() for t in spoken_words(spoken_text(body))]
    out, cur = [], []
    for w in words:
        cur.append(w)
        if w.endswith(SENTENCE_END):
            out.append(_Sentence(cur))
            cur = []
    if cur:
        out.append(_Sentence(cur))
    return out


def _caption_starts(srt: Path | None) -> list[tuple[float, float, str]]:
    from pipeline.post.overlays import _srt_index
    idx = _srt_index(srt)
    if not srt or not srt.exists():
        return []
    ends = [float(_ts(m[1])) for m in re.finditer(r"--> (\d\d:\d\d:\d\d[,.]\d\d\d)", srt.read_text(encoding="utf-8"))]
    return [(t, ends[k] if k < len(ends) else t, text) for k, (t, text) in enumerate(idx)]


def _ts(s: str) -> float:
    h, m, rest = s.split(":")
    return int(h) * 3600 + int(m) * 60 + float(rest.replace(",", "."))


def _time_sentences(sents: list[_Sentence], caps: list[tuple[float, float, str]], after: float) -> float:
    """Give each sentence the start of the first caption (at or after `after`, in order) that begins
    with its first words. Returns where the search ended."""
    k = 0
    while k < len(caps) and caps[k][0] < after - 0.01:
        k += 1
    for s in sents:
        probe = " ".join(s.words[:3]).rstrip("،,.:؛;")
        for j in range(k, len(caps)):
            if probe and caps[j][2].startswith(probe):
                s.start = caps[j][0]
                k = j + 1
                break
    return caps[k - 1][0] if 0 < k <= len(caps) else after


# Lines that hand over from one story to the next: fine in the episode, a weak first line for a Short.
_HAND_OVER = re.compile(r"(نبلّ?ش|نرو?ح|الخبر الت[اث]ني|خلّ?ينا|وهلّ?أ|هلّ?أ،|^طيب|^now\b|^next\b|let'?s (start|turn|move)|"
                        r"moving on|^from .+ to\b|^and now\b)", re.I)


def is_hand_over(sentence: str) -> bool:
    """A short sentence (at most eight words) that only moves the episode along: «طيب، والخبر التاني؟»,
    «وهلّأ نروح للاستثمارات.», "Now to the money."."""
    s = sentence.strip()
    return 0 < len(s.split()) <= 8 and bool(_HAND_OVER.search(s))


def pick_spans(script: str, srt: Path | None, count: int = 3, min_s: float = 30.0, max_s: float = 58.0,
               target_s: float = 45.0, skip_intro: frozenset[str] = frozenset()) -> list[Span]:
    """Up to `count` one-story spans, each starting at its section's first sentence and ending at a
    sentence end, min_s ≤ length ≤ max_s (closest to target_s). In episode order."""
    caps = _caption_starts(srt)
    if not caps:
        return []
    sections = _sections(script)
    timed: list[tuple[str, list[_Sentence]]] = []
    cursor = 0.0
    for title, body in sections:
        sents = _sentences(body)
        cursor = _time_sentences(sents, caps, cursor)
        timed.append((title, sents))
    spans: list[Span] = []
    last = len(timed) - 1
    for n, (title, sents) in enumerate(timed):
        if n == 0 or (n == last and last >= 2):           # cold open, outro
            continue
        if any(k in title.lower() for k in SKIP_TITLES):
            continue
        starts = [s.start for s in sents]
        if not starts or starts[0] is None:
            continue
        # The section ends where the next one begins (or at the last caption's end).
        nxt = next((s.start for _, ss in timed[n + 1:] for s in ss if s.start is not None), caps[-1][1])
        bounds = [t for t in starts[1:] if t is not None] + [nxt]
        a = starts[0]
        # A Short with its own opening line starts on the story's second sentence: the first is the
        # episode's hand-over ("From the US to Saudi Arabia…"), which reads as a clip of something longer.
        # So does any Short whose story opens on a hand-over (W51 draft, 2026-12-14: «طيب، والخبر التاني؟»).
        opener = " ".join(sents[0].words)
        if (title.strip().lower() in skip_intro or is_hand_over(opener)) and len(bounds) > 2:
            a, bounds = bounds[0], bounds[1:]
        ok = [b for b in bounds if min_s <= b - a <= max_s and b <= nxt + 1e-3]
        if not ok:
            continue
        b = min(ok, key=lambda x: abs((x - a) - target_s))
        spans.append(Span(title, round(a, 2), round(b - 0.05, 2)))
        if len(spans) >= count:
            break
    return spans


# ── Building ────────────────────────────────────────────────────────────────
def title_html(title: str, variant: dict[str, Any], band: int, theme: Theme | None = None) -> str:
    """Transparent 1080×1920 page with the title in the top band."""
    _, SAND, _ = _ink(theme)      # the module's names, in the theme's colours
    size = 92 if len(title) <= 22 else 76
    return f"""<!doctype html><html lang="ar"><head><meta charset="utf-8"><style>{_fonts()}
html,body{{margin:0;width:{W}px;height:{H}px;background:transparent;overflow:hidden}}
.t{{position:absolute;left:70px;right:70px;top:{band * variant['title_top']:.0f}px;text-align:center}}
.p{{display:inline-block;font:800 {size}px/{leading(title, 1.08)} {DISPLAY};letter-spacing:-.03em;color:{variant['color']};background:{variant['pill']};
padding:.12em .45em .22em;border-radius:.35em;text-shadow:{'none' if (theme or HOUSE).light else '0 4px 18px rgba(0,0,0,.45)'}}}
.bar{{width:150px;height:12px;margin:34px auto 0;background:{variant['bar']};border-radius:9px}}
.show{{position:absolute;top:70px;left:0;right:0;text-align:center;font:700 28px {MONO};letter-spacing:.14em;text-transform:uppercase;color:{SAND}}}
</style></head><body><div class="show" dir="{ui("dir")}">{ui("show")}</div>
<div class="t"><div class="p" dir="{ui("dir")}">{html.escape(title)}</div><div class="bar"></div></div></body></html>"""


FACE_H = W                         # the presenter's square at the top of the closing card
def outro_for(breaking: dict | None, cfg: dict) -> Path | None:
    """The closing line this Short speaks, or None. A Short that names its own recording (breaking.yaml `outro`)
    plays it in any language, and `outro: none` plays nothing; the default recording is English and plays on English weeks only."""
    own = str((breaking or {}).get("outro") or "")
    if own.lower().rsplit("/", 1)[-1] == "none":   # the Short's own last words stay last (founder 2027-01-02: a prayer)
        return None
    f = Path(own or OUTRO)
    if not f.is_absolute():
        f = Path(__file__).resolve().parents[2] / f
    return f if f.exists() and (own or str(cfg.get("language", "")) == "en") else None


FACE_LEAD = 0.3                    # the outro starts this long after the story ends (filter_graph)


def end_face_html(show: str, name: str, text: str | None = None, ask: str | None = None,
                  theme: Theme | None = None) -> str:
    """The closing card with the presenter on it (founder 2026-11-30: "show my face and say who I am"). The
    top square is left clear for the presenter's clip, which is laid under this page; the name sits on its
    lower edge and the question or the pointer to the episode below, clear of the app's own buttons."""
    NAVY, SAND, GOLD = _ink(theme)      # the module's names, in the theme's colours
    line = ask or text or ui("full")
    size = 76 if len(line) <= 40 else 64 if len(line) <= 70 else 54
    more = f'<div class="c">{html.escape(ui("answer_below"))}</div>' if ask else ""
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{_fonts()}
html,body{{margin:0;width:{W}px;height:{H}px;overflow:hidden;background:transparent}}
.low{{position:absolute;left:0;top:{FACE_H}px;width:{W}px;height:{H - FACE_H}px;background:{NAVY}}}
.fade{{position:absolute;left:0;top:{FACE_H - 260}px;width:{W}px;height:260px;background:linear-gradient(transparent,{NAVY})}}
.who{{position:absolute;left:72px;top:{FACE_H - 150}px;display:flex;flex-direction:column;align-items:flex-start;gap:14px}}
.n{{font:800 78px/1 {DISPLAY};letter-spacing:-.03em;color:{SAND}}}
.b{{font:700 38px {TEXT};color:{NAVY};background:{GOLD};padding:.26em .8em .32em}}
.say{{position:absolute;left:72px;right:150px;top:{FACE_H + 110}px;display:flex;flex-direction:column;gap:34px}}
.q{{font:800 {size}px/{leading(line, 1.1)} {DISPLAY};letter-spacing:-.03em;color:{SAND}}}
.c{{font:700 44px {TEXT};color:{GOLD}}}
</style></head><body dir="{ui("dir")}"><div class="low"></div><div class="fade"></div>
<div class="who"><div class="n">{html.escape(name)}</div><div class="b">{html.escape(show)}</div></div>
<div class="say"><div class="q">{html.escape(line)}</div>{more}</div></body></html>"""


def end_html(show: str, text: str | None = None, ask: str | None = None, theme: Theme | None = None) -> str:
    """The closing card. A Short that asks (founder 2026-11-27) shows its question and invites the answer."""
    NAVY, SAND, GOLD = _ink(theme)      # the module's names, in the theme's colours
    if ask:
        size = 96 if len(ask) <= 40 else 80 if len(ask) <= 60 else 68
        return f"""<!doctype html><html><head><meta charset="utf-8"><style>{_fonts()}
html,body{{margin:0;width:{W}px;height:{H}px;overflow:hidden}}
body{{background:{NAVY};color:{SAND};display:flex;flex-direction:column;align-items:center;justify-content:center;
gap:56px;padding:0 84px;box-sizing:border-box;font-family:{TEXT}}}
.q{{font:800 {size}px/{leading(ask, 1.08)} {DISPLAY};letter-spacing:-.03em;text-align:center}}
.c{{font:700 52px {TEXT};color:{GOLD};text-align:center}}
.b{{font:700 46px {TEXT};color:{NAVY};background:{GOLD};padding:.3em 1em .36em}}
</style></head><body dir="{ui("dir")}"><div class="q">{html.escape(ask)}</div>
<div class="c">{html.escape(ui("answer_below"))}</div><div class="b">{html.escape(show)}</div></body></html>"""
    return f"""<!doctype html><html lang="ar"><head><meta charset="utf-8"><style>{_fonts()}
html,body{{margin:0;width:{W}px;height:{H}px;overflow:hidden}}
body{{background:{NAVY};color:{SAND};
display:flex;flex-direction:column;align-items:center;justify-content:center;gap:48px;font-family:{TEXT}}}
.a{{font:800 104px/{leading(text or ui("full"), 1.05)} {DISPLAY};letter-spacing:-.035em;text-align:center;max-width:900px}}
.b{{font:700 46px {TEXT};color:{NAVY};background:{GOLD};padding:.3em 1em .36em}}
</style></head><body dir="{ui("dir")}"><div class="a">{html.escape(text) if text else ui("full")}</div><div class="b">{html.escape(show)}</div></body></html>"""


HOOK_SECONDS = 2.5


def hook_html(hook: str, show: str, theme: Theme | None = None) -> str:
    """The Short's own opening: one newly written line, full screen, before the episode's picture starts
    (monetisation playbook: a Short is a re-edit with a new opening, never a straight cut)."""
    NAVY, SAND, GOLD = _ink(theme)      # the module's names, in the theme's colours
    size = 124 if len(hook) <= 32 else 100 if len(hook) <= 52 else 84
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{_fonts()}
html,body{{margin:0;width:{W}px;height:{H}px;overflow:hidden}}
body{{background:{NAVY};color:{SAND};display:flex;flex-direction:column;justify-content:center;gap:56px;
padding:0 84px;box-sizing:border-box;font-family:{TEXT}}}
.k{{font:700 40px {TEXT};color:{GOLD};letter-spacing:.02em}}
.h{{font:800 {size}px/{leading(hook, 1.06)} {DISPLAY};letter-spacing:-.035em}}
.bar{{width:200px;height:12px;background:{GOLD}}}
</style></head><body dir="{ui("dir")}"><div class="k">{html.escape(show)}</div><div class="h">{html.escape(hook)}</div><div class="bar"></div></body></html>"""


def hook_overlay_html(hook: str, mid_y: int, theme: Theme | None = None) -> str:
    """The opening line as a band over the story's picture, for its first seconds while the voice already runs
    (founder 2026-11-24): the Short still opens with its own new line, but nobody waits through a card."""
    _, SAND, GOLD = _ink(theme)      # the module's names, in the theme's colours
    size = 96 if len(hook) <= 32 else 80 if len(hook) <= 52 else 68
    mid_h = round(W * 9 / 16 / 2) * 2
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{_fonts()}
html,body{{margin:0;width:{W}px;height:{H}px;background:transparent;overflow:hidden}}
.b{{position:absolute;left:0;right:0;top:{mid_y + mid_h // 2}px;transform:translateY(-50%);background:{(theme or HOUSE).plate if (theme or HOUSE).light else "rgb(11,22,40)"};
padding:44px 72px;box-sizing:border-box;color:{SAND};font:800 {size}px/{leading(hook, 1.06)} {DISPLAY};letter-spacing:-.03em;
border-top:10px solid {GOLD}}}
</style></head><body dir="{ui("dir")}"><div class="b">{html.escape(hook)}</div></body></html>"""


REVIEWED = Path(__file__).resolve().parents[2] / "reviewed"


def _reviewed(out_dir: Path, key: str) -> dict[str, str]:
    """One mapping (section title → line) from the founder's `reviewed/<week>/shorts.yaml`."""
    own = REVIEWED / out_dir.name / "shorts.yaml"
    if not own.exists():
        return {}
    import yaml
    got = (yaml.safe_load(own.read_text(encoding="utf-8")) or {}).get(key) or {}
    return {str(k).strip().lower(): str(v).strip() for k, v in got.items()}


def hooks_for(out_dir: Path) -> dict[str, str]:
    """Opening lines by section title: the founder's `reviewed/<week>/shorts.yaml` first, then the plan's
    `short_hooks` (written with the title options). A section with no line gets no opening card."""
    found: dict[str, str] = {}
    plan = out_dir / "plan.json"
    if plan.exists():
        for h in json.loads(plan.read_text(encoding="utf-8")).get("short_hooks") or []:
            found[str(h.get("section", "")).strip().lower()] = str(h.get("hook", "")).strip()
    found.update(_reviewed(out_dir, "hooks"))
    return {k: v for k, v in found.items() if k and v}


def _plan_hooks(out_dir: Path) -> list[dict]:
    plan = out_dir / "plan.json"
    return list(json.loads(plan.read_text(encoding="utf-8")).get("short_hooks") or []) if plan.exists() else []


def questions_for(out_dir: Path) -> dict[str, str]:
    """Closing questions by section title: the plan's `short_hooks` (written with the hooks, 2026-12-13), then
    `questions` in `reviewed/<week>/shorts.yaml`, which wins. Shown on that Short's end card. Until 2026-12-12 only a
    breaking Short could ask, so episode Shorts ended without a question."""
    found = {str(h.get("section", "")).strip().lower(): str(h.get("question") or "").strip() for h in _plan_hooks(out_dir)}
    found.update(_reviewed(out_dir, "questions"))
    return {k: v for k, v in found.items() if k and v}


def extras_for(out_dir: Path, breaking: dict | None = None) -> dict[str, dict]:
    """Per section title, what goes with the Short's question on the platforms (Instagram review 2026-12-13): the
    channel's own pick for the first comment (`answer`) and the Short's own hashtags (its place, company or regulator).
    From the plan's `short_hooks`, then `answers` / `tags` in `reviewed/<week>/shorts.yaml`; a breaking Short's
    breaking.yaml applies to every section."""
    out: dict[str, dict] = {}
    for h in _plan_hooks(out_dir):
        k = str(h.get("section", "")).strip().lower()
        out[k] = {"answer": str(h.get("answer") or "").strip(), "hashtags": list(h.get("hashtags") or [])}
    own = REVIEWED / out_dir.name / "shorts.yaml"
    if own.exists():
        import yaml
        doc = yaml.safe_load(own.read_text(encoding="utf-8")) or {}
        for k, v in (doc.get("answers") or {}).items():
            out.setdefault(str(k).strip().lower(), {})["answer"] = str(v).strip()
        for k, v in (doc.get("tags") or {}).items():
            out.setdefault(str(k).strip().lower(), {})["hashtags"] = list(v or [])
    if breaking:
        out["*"] = {"answer": str(breaking.get("answer") or "").strip(), "hashtags": list(breaking.get("hashtags") or [])}
    return out


def _short_srt(srt: Path, a: float, b: float, dest: Path) -> Path:
    """The captions inside [a, b], moved to start at 0, Latin runs isolated for libass."""
    from pipeline.post.subtitles import isolate_latin
    blocks = re.split(r"\n\s*\n", srt.read_text(encoding="utf-8").strip())
    out, n = [], 0
    for blk in blocks:
        lines = blk.splitlines()
        m = next((re.match(r"(\S+) --> (\S+)", ln) for ln in lines if "-->" in ln), None)
        if not m:
            continue
        t0, t1 = _ts(m[1]), _ts(m[2])
        if t1 <= a or t0 >= b:
            continue
        text = [isolate_latin(ln) for ln in lines[lines.index(m.string) + 1:] if ln.strip()]
        n += 1
        out += [str(n), f"{_fmt(max(0.0, t0 - a))} --> {_fmt(min(b, t1) - a)}", *text, ""]
    dest.write_text("\n".join(out), encoding="utf-8")
    return dest


def _fmt(x: float) -> str:
    ms = int(round(max(0.0, x) * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


SRC_W, SRC_H = 1920, 1080          # the uniform clip each Short is built from
ENCODE_LIMIT = 600                 # seconds one ffmpeg call may take; a Short is under a minute long


def _timed(*args: str) -> bool:
    """ffmpeg with a time limit: a stalled encode is logged and skipped instead of holding the whole run."""
    try:
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True, timeout=ENCODE_LIMIT)
        return True
    except subprocess.TimeoutExpired:
        log.error("Shorts: ffmpeg passed %d s and was stopped: %s", ENCODE_LIMIT, " ".join(args)[:1500])
        return False


OPENER_SIZE, OPENER_Y = 760, 110   # variant B: the presenter's square above the middle band
QUEUE = Path(__file__).resolve().parents[2] / "data" / "social_queue.json"


def captions_after(srt: Path, t0: float, dest: Path) -> Path:
    """The Short's captions with nothing before `t0`: while the opening line shows it is the only text (variants
    B and C; the review found three versions of the headline on screen at 0:01)."""
    blocks = [b for b in srt.read_text(encoding="utf-8").strip().split("\n\n") if b.strip()]
    out, n = [], 0
    for b in blocks:
        lines = b.splitlines()
        a, z = (_ts(x.strip()) for x in lines[1].split("-->"))
        if z <= t0 + 0.05:
            continue
        n += 1
        out += [str(n), f"{_fmt(max(a, t0))} --> {_fmt(z)}", *lines[2:], ""]
    dest.write_text("\n".join(out), encoding="utf-8")
    return dest


def pick_variant(folder: str, cfg: dict[str, Any], queue_path: Path = QUEUE) -> str:
    """The Short's opening (TikTok review 2026-12-14, test 1). During post.shorts.hook_test (from/until, ISO dates)
    each new story takes the next of `order`, counted from the queue; the other language of a story keeps the one
    its twin had. Outside the test: post.shorts.hook_variant (A)."""
    from datetime import datetime, timezone

    from pipeline.publish.social import story_key
    s = cfg.get("post", {}).get("shorts", {})
    default = str(s.get("hook_variant") or "A")
    test = s.get("hook_test") or {}
    day = folder[:10] if re.match(r"\d{4}-\d{2}-\d{2}", folder) else f"{datetime.now(timezone.utc):%Y-%m-%d}"
    if not test.get("order") or not (str(test.get("from")) <= day <= str(test.get("until"))):
        return default
    queue = json.loads(queue_path.read_text(encoding="utf-8")) if queue_path.exists() else []
    key = story_key(f"{folder}#1")
    seen: list[str] = []
    for e in queue:
        if not e.get("variant"):
            continue
        k = story_key(str(e["id"]).split("#")[0] + "#1")
        if k == key:
            return str(e["variant"])
        if str(test["from"]) <= str(e["id"])[:10] <= str(test["until"]) and k not in seen:
            seen.append(k)
    return str(test["order"][len(seen) % len(test["order"])])


def opener_face(video: Path, start: float, secs: float, work: Path, cfg: dict[str, Any]) -> Path | None:
    """Variant B: the presenter speaking the Short's first `secs` seconds, lip-synced by HeyGen (paid by the
    second, founder's go-ahead 2026-12-15). None when it cannot be made: the Short then opens as variant C."""
    import os
    key = os.environ.get("HEYGEN_API_KEY", "")
    if not key:
        log.info("Opening variant B: no HEYGEN_API_KEY, the Short opens as C")
        return None
    try:
        import hashlib
        from pipeline.video import faces, store
        from pipeline.video.common import download
        wav = work / "opener.wav"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{secs:.3f}", "-i", str(video),
                        "-vn", "-ac", "1", "-ar", "48000", str(wav)], check=True, timeout=120)
        # Named by its sound: every edit is edited.mp4, so by the video's name each story's sound had the same link and
        # HeyGen, which knows a clip by its links, would have answered with an earlier story's face (2026-12-31).
        wav = wav.rename(work / f"opener_{hashlib.sha256(wav.read_bytes()).hexdigest()[:16]}.wav")
        url = store.upload([wav], "shorts-faces")[wav.name]
        h = cfg["video"]["heygen"]
        repo = os.environ.get("GITHUB_REPOSITORY", "wisamk-ctrl/ai-youtube-pipeline")
        clip = faces.make_face(f"https://raw.githubusercontent.com/{repo}/main/{h['face_image']}", url, key,
                               engine=h.get("face_engine") or None, usd=faces.cost(secs, cfg), wait_s=900,
                               motion="Calm, hands low and together. Never raises or counts on fingers.")
        dest = wav.with_suffix(".mp4")
        download(clip, dest)
        return dest
    except Exception as exc:  # noqa: BLE001 — a missing face must not cost the Short
        log.warning("Opening variant B: no presenter clip (%s); the Short opens as C", exc)
        return None


def filter_graph(span_s: float, mid_y: int, srt: Path | None, font: str, fps: int = 30, hook: float = 0.0,
                 bed: tuple[int, float] | None = None, voice_gain: float | None = None,
                 card: float = CARD_SECONDS, outro: tuple[int, float] | None = None, overlay: float = 0.0,
                 face: int | None = None, clean: float = 0.0, opener: tuple[int, float] | None = None) -> str:
    """[0]=edit span, [1]=title PNG, [2]=end card PNG, with a hook also [3]=hook PNG and [4]=chime → [v], [a].
    hook: a full-screen card for that long before the voice; overlay: the hook PNG over the first seconds of the
    story instead, the voice starting at once and no chime. clean: no title band for that long (opening variants B and
    C, TikTok review 2026-12-14); opener: (input, seconds) of the presenter speaking the opening words (variant B)."""
    mid_h = round(W * 9 / 16 / 2) * 2                        # 608: the 16:9 picture at full width
    g = [f"[0:v]fps={fps},setsar=1,split=2[a][b]",
         f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=28:2,eq=brightness=-0.18:saturation=0.8[bg]",
         f"[b]scale={W}:{mid_h}[mid]",
         f"[bg][mid]overlay=0:{mid_y}[m1]",
         "[m1][1:v]overlay=0:0:shortest=1" + (f":enable='gte(t,{clean:.3f})'" if clean else "") + "[m2]"]
    last = "m2"
    if srt:
        from pipeline.post.subtitles import TEXT_DIRECTION
        path = str(srt).replace("\\", "\\\\").replace(":", "\\:")
        style = (f"PlayResX={W},PlayResY={H},FontName={font},FontSize=64,PrimaryColour=&H00F4F1EA,BorderStyle=4,"   # one box per line, as the episode
                 f"Outline=12,OutlineColour=&HFF000000,BackColour=&H50201209,Shadow=0,Alignment=2,"
                 f"MarginV={H - (mid_y + mid_h) - 330},MarginL=80,MarginR=80,{TEXT_DIRECTION}")
        g.append(f"[m2]subtitles='{path}':original_size={W}x{H}:force_style='{style}'[m3]")
        last = "m3"
    lead = f"start_mode=clone:start_duration={hook}:" if hook else ""
    g.append(f"[{last}]tpad={lead}stop_mode=clone:stop_duration={card}[m4]")
    ends, base = hook + span_s, "m4"
    if face is not None:
        # The presenter saying the outro, under the closing card's clear top square: his first frame is held
        # until the outro starts, and his last one until the card ends.
        g.append(f"[{face}:v]fps={fps},crop=ih:ih:(iw-ih)/2:0,scale={FACE_H}:{FACE_H},setsar=1,"
                 f"tpad=start_mode=clone:start_duration={FACE_LEAD},setpts=PTS+{ends:.3f}/TB[fc]")
        g.append(f"[m4][fc]overlay=0:0:eof_action=repeat:enable='gte(t,{ends:.3f})'[m4f]")
        base = "m4f"
    if opener is not None:   # variant B: the presenter already speaking, above the opening line
        g.append(f"[{opener[0]}:v]fps={fps},crop=ih:ih:(iw-ih)/2:0,scale={OPENER_SIZE}:{OPENER_SIZE},setsar=1[op]")
        g.append(f"[{base}][op]overlay={(W - OPENER_SIZE) // 2}:{OPENER_Y}:eof_action=pass:"
                 f"enable='lt(t,{opener[1]:.3f})'[m4o]")
        base = "m4o"
    end = f"[{base}][2:v]overlay=0:0:shortest=1:enable='gte(t,{ends:.3f})'"
    # The voice is levelled on its own, then the rest is laid under it at fixed levels: levelling the mix
    # made the voice dip after the chime. `bed` = (input index, gain in dB) of our generated music, which
    # carries the script's pauses (W46-en: a Short went silent for 2 s twice; the edit it is cut from has
    # no music yet).
    total = hook + span_s + card
    # One fixed gain from the span's measured loudness: a levelling filter that follows the signal lifted
    # the voice after each pause.
    level = f"volume={voice_gain:.2f}dB" if voice_gain is not None else "loudnorm=I=-14:TP=-1.5:LRA=7"
    g.append(f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,afade=t=out:st={max(0.0, span_s - 0.25):.3f}:d=0.25,"
             f"{level},apad=pad_dur={card}" + (f",adelay={int(hook * 1000)}:all=1" if hook else "") + "[sp]")
    mix = ["[sp]"]
    if hook:
        g.append(f"{end}[m5]")
        g.append(f"[m5][3:v]overlay=0:0:shortest=1:enable='lt(t,{hook})',format=yuv420p[v]")
        g.append("[4:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=-6dB,adelay=150:all=1[ch]")
        mix.append("[ch]")
    elif overlay:
        g.append(f"{end}[m5]")
        g.append(f"[m5][3:v]overlay=0:0:shortest=1:enable='lt(t,{overlay})',format=yuv420p[v]")
    else:
        g.append(f"{end},format=yuv420p[v]")
    if outro is not None:   # the spoken pointer to the episode, over the end card (founder 2026-11-18)
        g.append(f"[{outro[0]}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={outro[1]:.2f}dB,"
                 f"adelay={int((hook + span_s + FACE_LEAD) * 1000)}:all=1[ou]")
        mix.append("[ou]")
    if bed:
        g.append(f"[{bed[0]}:a]atrim=0:{total:.3f},asetpts=PTS-STARTPTS,aformat=sample_rates=48000:channel_layouts=stereo,"
                 f"volume={bed[1]:.2f}dB,afade=t=in:d=0.4,afade=t=out:st={max(0.0, total - 1.5):.3f}:d=1.5[bd]")
        mix.append("[bd]")
    g.append(f"{''.join(mix)}amix=inputs={len(mix)}:duration=first:normalize=0,alimiter=limit=0.7:level=0[a]" if len(mix) > 1
             else "[sp]alimiter=limit=0.7:level=0[a]")
    return ";".join(g)


def build(video: Path, script: str, srt: Path | None, spans_arg: list[tuple[float, float]] | None,
          cfg: dict[str, Any], out_dir: Path, sting: tuple[float, float] | None = None,
          breaking: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Make the week's Shorts from the edited cut (picture + voice, before captions and sting).

    `breaking` (a news Short made the day the story breaks, founder 2026-11-18): {"title", "end_text",
    "outro"}: one Short over the whole cut, its own end card line and spoken outro ("more on Sunday")."""
    s = cfg.get("post", {}).get("shorts", {})
    if not s.get("enabled", True) and not spans_arg:
        return []
    if breaking:
        spans = [Span(str(breaking["title"]), a, b) for a, b in spans_arg or []]
    elif spans_arg:
        spans = [Span(f"قصة {k}", a, b) for k, (a, b) in enumerate(spans_arg, 1)]
        named = pick_spans(script, srt, count=99, min_s=0, max_s=1e9)
        for sp in spans:   # a chosen span takes the title of the section it starts in, if known
            near = [p for p in named if p.start <= sp.start + 0.5]
            if near:
                sp.title = near[-1].title
    else:
        spans = pick_spans(script, srt, int(s.get("count", 3)), float(s.get("min_seconds", 30)),
                           float(s.get("max_seconds", 58)), float(s.get("target_seconds", 45)),
                           skip_intro=frozenset(hooks_for(out_dir)))
    if not spans:
        log.info("Shorts: no span of 30–60 s on one story found")
        return []
    from pipeline.post.packaging import _show_name, to_final
    from pipeline.post.subtitles import _font, _ffmpeg
    from pipeline.post.visual_assets import Renderer
    fps = int(cfg.get("visuals", {}).get("fps", 30))
    dest_dir = out_dir / "shorts"
    dest_dir.mkdir(parents=True, exist_ok=True)
    made: list[dict[str, Any]] = []
    mid_h = round(W * 9 / 16 / 2) * 2
    from pipeline.post.theme import theme_for
    theme = theme_for(cfg, out_dir.name)
    with Renderer(W, H) as r:
        end_png = dest_dir / "end_card.png"
        ask = str((breaking or {}).get("question") or "").strip() or None
        hooks = hooks_for(out_dir)
        # The opening tested on TikTok (review 2026-12-14): reviewed/<folder>/shorts.yaml `hook_variant` wins.
        own = REVIEWED / out_dir.name / "shorts.yaml"
        import yaml as _yaml
        variant = str(((_yaml.safe_load(own.read_text(encoding="utf-8")) or {}) if own.exists() else {}).get("hook_variant")
                      or pick_variant(out_dir.name, cfg)).upper()
        questions = questions_for(out_dir)
        extras = extras_for(out_dir, breaking)
        bed_wav, bed_gain = None, 0.0
        if str(cfg.get("post", {}).get("audio", {}).get("music", "generated")) == "generated":
            from pipeline.post import audio as audio_mod
            bed_wav = audio_mod.music_loop(dest_dir / "bed.wav")
            bed_gain = float(s.get("music_lufs", -30)) - audio_mod.measure(bed_wav)["input_i"]
        # The spoken pointer to the full episode (founder 2026-11-18). The default recording is English, so it plays
        # on English weeks only; a Short that names its own recording (breaking.yaml `outro`, e.g. the Arabic twin's,
        # founder 2026-12-08) plays that one in any language. Until 2026-12-11 the language test also blocked the
        # Arabic recording, so no Arabic Short ever spoke its closing line.
        outro_s, outro_gain = 0.0, 0.0
        outro_file = outro_for(breaking, cfg) or OUTRO
        if outro_for(breaking, cfg):
            from pipeline.post import audio as audio_mod
            outro_s = audio_mod.duration_of(outro_file)
            outro_gain = min(12.0, -14.0 - audio_mod.measure(outro_file)["input_i"])
        card = max(CARD_SECONDS, outro_s + 0.9)
        # The presenter on the closing card (founder 2026-11-30): his clip saying this outro sits beside the
        # recording (same name, .mp4), made once. Without it the card is the plain one, as before.
        face_file = outro_file.with_suffix(".mp4")
        with_face = bool(outro_s and s.get("face_outro", True) and face_file.exists())
        name = str(cfg.get("publish", {}).get("host_name_en") or "Wissam Kishek")

        def end_card(path: Path, q: str | None) -> None:
            if with_face:
                r.still(end_face_html(_show_name(cfg), name, (breaking or {}).get("end_text"), q, theme), path, transparent=True)
            else:
                r.still(end_html(_show_name(cfg), (breaking or {}).get("end_text"), q, theme), path)
        end_card(end_png, ask)
        chime = dest_dir / "hook_chime.wav"
        if hooks:
            from pipeline.post.audio import accent
            accent(chime)
        jobs_: list = []
        for k, sp in enumerate(spans, 1):
            var = variants(theme)[(k - 1) % len(VARIANTS)]
            mid_y = (H - mid_h) // 2 + int(var["mid"])
            title_png = dest_dir / f"title_{k:02d}.png"
            r.page.set_content(title_html(sp.title, var, mid_y, theme), wait_until="load")
            r.page.evaluate("document.fonts.ready")
            r.page.screenshot(path=str(title_png), omit_background=True)
            # Open in the pause before the first word, not at the caption's start time: the caption ran
            # ~0.1 s late and "Anthropic" came out as "thropic" (W46-en, Short 2, founder).
            caption_start = sp.start
            try:
                from pipeline.post import audio as audio_mod
                cut = audio_mod.silence_cut(video, sp.start, before=0.8, after=0.05)
                sp.start = round(cut if cut < sp.start else max(0.0, sp.start - 0.15), 2)
            except Exception:  # noqa: BLE001
                pass
            span_s = sp.end - sp.start
            sub = _short_srt(srt, sp.start, sp.end, dest_dir / f"short_{k:02d}.srt") if srt and srt.exists() else None
            dest = dest_dir / f"short_{k:02d}.mp4"
            hook_text = hooks.get(sp.title.strip().lower(), "")
            # The span is first cut to one uniform clip: the edit is joined from segments whose picture
            # properties differ, and the Shorts step twice sat for over half an hour on it (W46-en, runs
            # cancelled by hand). Every encode here is also time-limited, so a stall costs one Short.
            clip = dest_dir / f"span_{k:02d}.mkv"
            # The voice starts in the pause before the first word, but the picture starts on the story's own
            # first frame, held for that moment: the earlier start showed the tail of the previous shot (W46-en
            # Short 3: a flash of a green tunnel before the source card, founder).
            pre = max(0.0, caption_start - sp.start)
            hold = (f"trim=start={pre:.3f},setpts=PTS-STARTPTS,tpad=start_mode=clone:start_duration={pre:.3f},"
                    if pre > 0.02 else "")
            log.info("Short %d: %s, %.1f–%.1f s", k, sp.title, sp.start, sp.end)
            hook_s = float(cfg.get("post", {}).get("shorts", {}).get("hook_seconds", HOOK_SECONDS))
            over = str(cfg.get("post", {}).get("shorts", {}).get("hook_mode", "card")) == "overlay"
            lead, extra, hook_png = (hook_s if hook_text and not over else 0.0), [], dest_dir / f"hook_{k:02d}.png"
            if hook_text:   # the browser is used here, in order; the encodes below run side by side
                if over:
                    r.still(hook_overlay_html(hook_text, mid_y, theme), hook_png, transparent=True)
                else:
                    r.still(hook_html(hook_text, _show_name(cfg), theme), hook_png)
                extra = ["-loop", "1", "-i", str(hook_png), "-i", str(chime)]
            over_s = hook_s if hook_text and over else 0.0
            v_k = variant if over_s else "A"     # B and C need the line over the picture
            clean = over_s if v_k in ("B", "C") else 0.0
            if clean and sub:
                orig, sub = sub, captions_after(sub, clean, dest_dir / f"short_{k:02d}_clean.srt")
                orig.unlink(missing_ok=True)
            from pipeline.post.tiktok_cut import presenter_ok   # a presenter clip only after the narration is approved
            face_open = opener_face(video, sp.start, clean + 1.0, dest_dir, cfg) if v_k == "B" and presenter_ok(out_dir.name) else None
            if v_k == "B" and not face_open:
                v_k = "C"
            n_in = (5 if extra else 3) + (1 if bed_wav else 0) + (1 if outro_s else 0) + (1 if with_face else 0)
            opener = (n_in, clean + 1.0) if face_open else None
            q_k = questions.get(sp.title.strip().lower()) or ask
            card_png = end_png
            if q_k != ask:
                card_png = dest_dir / f"end_{k:02d}.png"
                end_card(card_png, q_k)

            def encode(k=k, sp=sp, span_s=span_s, sub=sub, dest=dest, clip=clip, hold=hold, mid_y=mid_y,
                       title_png=title_png, hook_png=hook_png, hook_text=hook_text, lead=lead, extra=extra,
                       over_s=over_s, card_png=card_png, q_k=q_k, v_k=v_k, clean=clean, opener=opener,
                       face_open=face_open):
                if not _timed("-ss", f"{sp.start:.3f}", "-t", f"{span_s:.3f}", "-i", str(video),
                              "-vf", f"{hold}scale={SRC_W}:{SRC_H},setsar=1,fps={fps},format=yuv420p", "-af", "aresample=48000",
                              "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-c:a", "pcm_s16le", str(clip)):
                    return None
                try:
                    from pipeline.post import audio as audio_mod
                    voice_gain = min(12.0, -14.0 - audio_mod.measure(clip)["input_i"])
                except Exception:  # noqa: BLE001 — an unmeasurable span falls back to the levelling filter
                    voice_gain = None
                done = _timed("-i", str(clip),
                        "-loop", "1", "-i", str(title_png), "-loop", "1", "-i", str(card_png), *extra,
                        *(["-stream_loop", "-1", "-i", str(bed_wav)] if bed_wav else []),
                        *(["-i", str(outro_file)] if outro_s else []),
                        *(["-i", str(face_file)] if with_face else []),
                        *(["-i", str(face_open)] if face_open else []),
                        "-filter_complex", filter_graph(span_s, mid_y, sub, _font(), fps, lead,
                                                        (5 if extra else 3, bed_gain) if bed_wav else None, voice_gain,
                                                        card, ((5 if extra else 3) + (1 if bed_wav else 0), outro_gain) if outro_s else None,
                                                        over_s,
                                                        ((5 if extra else 3) + (1 if bed_wav else 0) + 1) if with_face else None,
                                                        clean, opener),
                        "-map", "[v]", "-map", "[a]", "-t", f"{lead + span_s + card:.3f}",
                        # veryfast crf 17 ≈ medium crf 19 in picture quality, at a quarter of the CPU (2026-11-21)
                        "-c:v", "libx264", "-crf", "17", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", str(fps),
                        "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart", str(dest))
                for p in (title_png, sub, hook_png, clip, card_png if card_png != end_png else None, face_open):
                    if p:
                        p.unlink(missing_ok=True)
                if not done:
                    dest.unlink(missing_ok=True)
                    return None
                log.info("Short %d written: %s", k, dest.name)
                more = {k: v for k, v in (extras.get(sp.title.strip().lower()) or extras.get("*") or {}).items() if v}
                return dict(asdict(sp), file=dest.name, episode_start=round(to_final(sp.start, sting), 2), hook=hook_text,
                            hook_variant=v_k,
                            **({"question": q_k} if q_k else {}), **(more if q_k else
                                                                     {k: v for k, v in more.items() if k == "hashtags"}))
            jobs_.append(encode)
        # The Shorts are independent encodes: side by side (2026-11-21; W47-en: 3 × ~65 s one after another).
        from pipeline.post.jobs import run_all, workers
        made += [m for m in run_all(jobs_, min(len(jobs_), workers(cfg))) if m]
        if made and (s.get("cover") or {}).get("enabled", True):
            try:      # a cover must never cost us the Short it belongs to
                from pipeline.post import short_cover
                short_cover.render(r, made, script, out_dir, rtl=ui("dir") == "rtl", cfg=cfg)
            except Exception as e:  # noqa: BLE001
                log.warning("Shorts covers failed: %s", e)
        end_png.unlink(missing_ok=True)
        chime.unlink(missing_ok=True)
        if bed_wav:
            bed_wav.unlink(missing_ok=True)
    (dest_dir / "shorts.json").write_text(json.dumps(made, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("Shorts: %d made → %s", len(made), dest_dir)
    return made
