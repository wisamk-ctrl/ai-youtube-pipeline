"""TikTok's own cut of a news Short (TikTok reach review 2026-12-31; founder approved the sample the same day).

The review found that the posts that reach people open on a real person or moving footage filling the screen, while
ours opened on a title card. So TikTok gets its own file and every other platform keeps the usual one:

    every shot fills the screen (the 16:9 picture cropped on its busiest part, a photo cropped from the original)
    one opening line over the first sentence, no title band
    then 2-4 words at a time, inside the part of the screen TikTok's own buttons leave free
    the last sentence asks the question, with "Answer in the comments" above it; no end card, no spoken outro

A number or title card is redrawn upright over the neighbouring footage: cropped, its words would be cut. Anything
else that carries text is shown whole over a blurred copy of itself. The voice is the edit's own, untouched.

Outputs output/<week>/shorts/tiktok_01.mp4 and `tiktok`, `tiktok_variant` on the clip's record in shorts.json.
"""
from __future__ import annotations

import html
import json
import logging
import re
import subprocess
from pathlib import Path
from typing import Any

from pipeline.language import ui
from pipeline.post.theme import HOUSE

log = logging.getLogger(__name__)
W, H, FPS = 1080, 1920, 30
TAIL = 1.1                      # the picture runs on this long after the last word
HOOK_MIN, HOOK_MAX = 2.0, 4.5   # how long the opening line stays, whatever the first sentence's length
NAME = "tiktok_01.mp4"
# limited at four times the rate: at 48 kHz a peak between two samples passed (-0.4 dB true peak, 2026-12-31)
LIMIT = "aresample=192000,alimiter=limit=0.65:level=0,aresample=48000"


# ── Words on screen ──────────────────────────────────────────────────────────
def cues(srt_text: str) -> list[tuple[float, float, str]]:
    from pipeline.post.shorts import _ts
    out = []
    for blk in re.split(r"\n\s*\n", srt_text.strip()):
        lines = blk.splitlines()
        k = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
        if k is None:
            continue
        a, b = (_ts(x.strip()) for x in lines[k].split("-->"))
        text = " ".join(" ".join(lines[k + 1:]).split())
        if text and b > a:
            out.append((a, b, text))
    return out


LEAN = {"في", "أم", "حتى", "لا", "ما", "لم", "من", "على", "إلى", "عن", "مع", "أن", "أو", "عند", "لدى", "of", "the", "a", "an", "to", "in", "on", "at", "and", "for", "from", "by", "or", "with"}
TAIL_WORDS = {"إيه", "آي", "بي", "سي", "دي", "تي", "إس", "إكس"}


def ends(srt_text: str, script: str = "") -> set[int]:
    """Which captions end a sentence. The Arabic ones keep their full stops; the English ones show none
    (post/subtitles.py), so there the script says where each sentence ends, followed word by word."""
    c = cues(srt_text)
    out = {k for k, (_, _, t) in enumerate(c) if re.search(r"[.?!؟…]$", t)} | ({len(c) - 1} if c else set())
    if not script or any(re.search(r"\.$", t) for _, _, t in c):
        return out
    from pipeline.script_format import caption_text, spoken_text

    def norm(w: str) -> str:
        return re.sub(r"[^\w]", "", w).lower()
    said = [w for w in caption_text(spoken_text(script)).split() if norm(w)]
    i = 0
    for k, (_, _, text) in enumerate(c):
        for w in (x for x in text.split() if norm(x)):
            hit = next((j for j in range(i, min(i + 6, len(said))) if norm(said[j]) == norm(w)), None)
            if hit is not None:
                i = hit + 1
        if i and re.search(r"[.?!…][\"'”’)]*$", said[i - 1]):
            out.add(k)
    return out


def groups(text: str, most: int = 3, width: int = 20) -> list[str]:
    """2-4 words at a time: at most `most` words or `width` letters, broken after punctuation, never one word alone
    at the end of a sentence."""
    out: list[list[str]] = []
    for word in text.split():
        cur = out[-1] if out else None
        if cur and word.strip(".,،؛:?!؟") in TAIL_WORDS and not re.search(r"[,.;:?!،؛؟]$", cur[-1]):
            cur.append(word)               # a name spelled out is never cut: «أوبن إيه آي»
        elif cur and len(cur) < most and len(" ".join([*cur, word])) <= width and not re.search(r"[,.;:?!،؛؟]$", cur[-1]):
            cur.append(word)
        else:
            out.append([word])
    for k in range(len(out) - 1):          # a small word goes with what follows it: «في | الاختبارات», "of | people"
        if len(out[k]) > 1 and out[k][-1].lower() in LEAN and len(out[k + 1]) <= most:
            out[k + 1].insert(0, out[k].pop())
    k = 1
    while k < len(out):                    # a lone word joins the group before it, unless a sentence ended there
        if len(out[k]) == 1 and not re.search(r"[.?!؟]$", out[k - 1][-1]) and len(out[k - 1]) <= most:
            out[k - 1] += out.pop(k)
        else:
            k += 1
    return [" ".join(g) for g in out]


def captions(srt_text: str, after: float, until: float) -> list[tuple[float, float, str]]:
    """The captions cut into short groups, each timed by its share of its cue's letters; none before `after`, the end
    of the opening line. A group that began under the opening line shows from there."""
    out: list[tuple[float, float, str]] = []
    for a, b, text in cues(srt_text):
        parts = groups(text)
        total, t = sum(len(p) for p in parts) or 1, a
        for p in parts:
            z = t + (b - a) * len(p) / total
            if z > after + 0.3:
                out.append((max(t, after), z, p))
            t = z
    held = []
    for k, (a, z, p) in enumerate(out):    # held over a short pause, never into the next one
        nxt = out[k + 1][0] if k + 1 < len(out) else until
        held.append((a, min(nxt, z + 0.45) if k + 1 < len(out) else until, p))
    return held


def hook_end(srt_text: str, script: str = "") -> float:
    """The opening line stays while the first sentence is spoken."""
    c, stop = cues(srt_text), ends(srt_text, script)
    end = c[min(stop)][1] if c else 0.0
    return min(HOOK_MAX, max(HOOK_MIN, end))


def ask_from(srt_text: str, script: str = "") -> float | None:
    """When the closing question starts: the first caption of the last sentence, when that sentence is a question."""
    c, stop = cues(srt_text), ends(srt_text, script)
    if not c or not re.search(r"[?؟]$", c[-1][2]):
        return None
    before = [k for k in stop if k < len(c) - 1]
    start = c[max(before) + 1][0] if before else c[0][0]
    # a question longer than this is a sentence end missed: no prompt is better than one over the whole Short
    return start if c[-1][1] - start <= 12 else None


# ── Pages ────────────────────────────────────────────────────────────────────
def _page(css: str, body: str) -> str:
    from pipeline.post.visual_assets import _fonts
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{_fonts()}
html,body{{margin:0;width:{W}px;height:{H}px;overflow:hidden;background:transparent}}
{css}</style></head><body dir="{ui('dir')}">{body}</body></html>"""


def lines_html(text: str, size: int, top: int, fill: str, plate: str) -> str:
    """Words on a plate that hugs each line."""
    from pipeline.post.visual_assets import DISPLAY, text_dir
    css = f""".b{{position:absolute;left:64px;right:64px;top:{top}px;text-align:center}}
.b span{{font:800 {size}px/1.42 {DISPLAY};color:{fill};background:{plate};padding:.06em .28em;border-radius:18px;
-webkit-box-decoration-break:clone;box-decoration-break:clone;text-wrap:balance}}"""
    return _page(css, f'<div class="b" dir="{text_dir(text)}"><span>{html.escape(text)}</span></div>')


def mark_html(show: str, credit: str = "") -> str:
    from pipeline.post.visual_assets import TEXT
    css = f""".m{{position:absolute;inset-inline-start:60px;top:146px;font:600 30px/1.4 {TEXT};color:rgba(255,255,255,.88);
text-shadow:0 0 5px rgba(0,0,0,.6)}} .m div{{font-size:23px}}"""
    return _page(css, f'<div class="m">{html.escape(show)}<div dir="ltr">{html.escape(credit)}</div></div>')


def card_html(figure: str, label: str) -> str:
    """A number (figure and label) or a title (label alone), upright, over darkened footage."""
    from pipeline.post.visual_assets import DISPLAY, text_dir
    f_size = 250 if len(figure) <= 5 else 180 if len(figure) <= 9 else 124
    css = f"""body{{background:rgba(10,8,30,.62)}}
.c{{position:absolute;left:90px;right:90px;top:560px;text-align:center;color:#fff}}
.f{{font:800 {f_size}px/1.1 {DISPLAY};color:{HOUSE.accent}}} .l{{font:800 {70 if figure else 96}px/1.35 {DISPLAY};margin-top:24px;text-wrap:balance}}"""
    fig = f'<div class="f" dir="{text_dir(figure)}">{html.escape(figure)}</div>' if figure else ""
    return _page(css, f'<div class="c">{fig}<div class="l" dir="{text_dir(label)}">{html.escape(label)}</div></div>')


def name_html(name: str, role: str) -> str:
    from pipeline.post.visual_assets import DISPLAY, TEXT, text_dir
    css = f""".n{{position:absolute;inset-inline-start:60px;top:1060px;max-width:760px;padding:16px 26px;background:rgba(10,8,30,.75);
border-inline-start:8px solid {HOUSE.accent};color:#fff;font:800 46px/1.25 {DISPLAY}}} .n div{{font:500 32px/1.35 {TEXT}}}"""
    return _page(css, f'<div class="n" dir="{text_dir(name)}">{html.escape(name)}<div>{html.escape(role)}</div></div>')


# ── Picture ──────────────────────────────────────────────────────────────────
def focus(clip: Path, at: float = 1.0) -> float:
    """Where the busiest upright window of a 16:9 clip lies: its centre, 0 (left) to 1 (right). The middle is
    favoured, so a clip with no clear subject stays centred."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{at:.2f}", "-i", str(clip), "-frames:v", "1", "-vf",
                          "scale=160:90,format=gray", "-f", "rawvideo", "-"], capture_output=True, timeout=60).stdout
    if len(raw) < 160 * 90:
        return 0.5
    cols = [sum(abs(raw[y * 160 + x + 1] - raw[y * 160 + x]) + abs(raw[(y + 1) * 160 + x] - raw[y * 160 + x])
                for y in range(4, 86)) for x in range(159)] + [0]
    win = 51
    best = max(range(160 - win + 1), key=lambda i: sum(cols[i:i + win]) * (1 - 0.35 * abs(i + win / 2 - 80) / 80))
    return (best + win / 2) / 160


def _names(cfg: dict[str, Any], out_dir: Path):
    """The name to show for a photo shot without a photo: the person or company, in an Arabic Short as its script
    spells it."""
    from pipeline.post.visual_assets import photo_card_text
    from pipeline.script_format import latin_name_map
    lang, f, names = str(cfg.get("language", "ar")), out_dir / "script.md", {}
    if lang != "en" and f.exists():
        names = {latin: ar for ar, latin in latin_name_map(f.read_text(encoding="utf-8")).items()}
    return lambda payload: photo_card_text(payload, lang, names)[0]


def _size(path: Path) -> tuple[int, int]:
    from PIL import Image
    with Image.open(path) as im:
        return im.size


# Footage that shows a place belongs to its own line. Lent to another it points at the wrong country: a Gulf corniche
# opened the story of an Indian bank's leak (2026-12-31).
PLACE = re.compile(r"\b(gulf|dubai|abu dhabi|uae|emirat\w*|saudi|riyadh|qatar|doha|kuwait|bahrain|oman|arab\w*|cit(?:y|ies)|"
                   r"skyline|corniche|desert|street|map|globe|flags?|mosque|parliament|capitol)\b", re.I)
LONG, CARD_LONG = 4.6, 3.6       # seconds: a longer shot is cut in two, a longer card gives way to footage


def plan(shots: list, clips: dict[int, Path], total: float, name_of=lambda payload: "",
         card_long: float = LONG) -> list[dict[str, Any]]:
    """One entry a shot, joined end to end over 0..total: {a, b, how, src, text}. how: fill (footage), photo (from
    the original), card (words over the nearest footage), whole (shown complete over its own blur), edit (cropped
    from the edit itself, where a shot has no clip of its own). A photo shot that got no photo is a name card in the
    usual Short; three in a row opened the first trial on 20 s of still purple, so here it is the story's own footage,
    unlabelled (the captions say the name). `name_of` gives the name for a card when the story has no footage at all.
    `card_long`: a card up to this many seconds keeps its whole line (see card_hold)."""
    out: list[dict[str, Any]] = []
    for n, s in enumerate(shots):
        a, b = max(0.0, s.start), min(total, s.end)
        if b - a < 0.05:
            continue
        clip = clips.get(n)
        e: dict[str, Any] = {"a": a, "b": b, "src": clip, "how": "whole", "kind": s.kind, "credit": None}
        media = Path(s.media) if getattr(s, "media", "") else None
        if clip is None or s.mode == "face":
            e.update(how="edit", src=None)
        elif s.kind == "photo" and media and media.exists():
            from pipeline.post.visual_assets import photo_parts
            _, who, role = photo_parts(s.payload)
            e.update(how="photo", src=media, name=who, role=role, credit=getattr(s, "credit", None))
        elif s.kind == "photo" and not getattr(s, "credit", None):     # a name card, not a photo
            e.update(how="lend", name=name_of(s.payload), role="")
        elif s.kind == "number":
            fig, _, label = s.payload.partition("|")
            e.update(how="card", figure=fig.strip(), label=label.strip())
        elif s.kind == "title":
            e.update(how="card", figure="", label=s.payload.strip())
        elif s.kind in ("stock", "generated", "motion"):
            e.update(how="fill", place=bool(PLACE.search(s.payload)))
        out.append(e)
    for k, e in enumerate(out):                      # no gaps: the picture runs to the next shot, the last to the end
        e["a"] = out[k - 1]["b"] if k else 0.0
        e["b"] = out[k + 1]["a"] if k + 1 < len(out) else total
        if k + 1 < len(out):
            e["b"] = max(e["b"], e["a"] + 0.05)
    return _pace(out, card_long)


def _pace(plan_: list[dict[str, Any]], card_long: float = LONG) -> list[dict[str, Any]]:
    """Footage under every card and name, and no shot longer than LONG: footage and photos continue closer in, a card
    gives way to footage. Borrowed footage is the story's own: the clip used least so far, never the one just shown
    nor the one that comes next."""
    pool = list(dict.fromkeys(e["src"] for e in plan_ if e["how"] == "fill" and not e.get("place")))
    used = {c: 0 for c in pool}
    out: list[dict[str, Any]] = []

    def lend(k: int) -> Path | None:
        near = {out[-1].get("under") or out[-1]["src"]} if out else set()
        nxt = plan_[k + 1]["src"] if k + 1 < len(plan_) else None
        pick = min(pool, key=lambda c: ((c in near) * 4 + (c == nxt) * 2 + used[c]), default=None)
        if pick is not None:
            used[pick] += 1
        return pick
    for k, e in enumerate(plan_):
        if e["how"] == "lend" and not pool:                      # nothing moves in this story: the name on its card
            e = dict(e, how="card", figure="", label=e.get("name") or "", name="")
        long = e["b"] - e["a"]
        cut = min(CARD_LONG, long / 2 + 0.6) if e["how"] == "card" else long / 2
        parts = [e]
        if long > (card_long if e["how"] == "card" else LONG) and e["how"] != "whole" and (e["how"] != "card" or pool):
            mid = round(e["a"] + cut, 3)
            parts = [dict(e, b=mid), dict(e, a=mid)]
        for n, part in enumerate(parts):
            if part["how"] == "card" and n == 0:
                part["under"] = lend(k)
                if part["under"] is None:              # its own clip carries the same words: only its colours show
                    part.update(under=part["src"], blur=True)
            elif part["how"] in ("card", "lend"):
                part.update(how="fill", src=lend(k), name="")     # no label: it would say this office is theirs
            elif n:
                part.update(zoom=1.25, skip=round(cut, 3))
            out.append(part)
    return out


def shot_filter(i: int, e: dict[str, Any], frames: int) -> str:
    """The ffmpeg chain that turns input `i` into this shot, W x H, exactly `frames` long."""
    end = f"fps={FPS},setsar=1,tpad=stop_mode=clone:stop_duration=3,trim=end_frame={frames},setpts=PTS-STARTPTS,format=yuv420p[v{i}]"
    zoom = float(e.get("zoom", 1.0))
    push = f"zoompan=z='{zoom}+0.09*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih*0.38-(ih/zoom*0.38)':d=1:s={W}x{H}:fps={FPS}"
    if e["how"] == "photo" and not e.get("wide"):
        return (f"[{i}:v]scale={2 * W}:{2 * H}:force_original_aspect_ratio=increase,"
                f"crop={2 * W}:{2 * H}:(iw-ow)/2:(ih-oh)*0.25,{push},{end}")
    if e["how"] in ("photo", "whole"):
        return (f"[{i}:v]fps={FPS},split[p{i}][q{i}];[p{i}]scale={W // 4}:{H // 4}:force_original_aspect_ratio=increase,"
                f"crop={W // 4}:{H // 4},boxblur=8:2,eq=brightness=-0.2,scale={W}:{H}[g{i}];[q{i}]scale={W}:-2[f{i}];"
                f"[g{i}][f{i}]overlay=0:(H-h)*0.42,{end}")
    x = f"min(max(0\\,iw*{e.get('x', 0.5):.3f}-{W}/2)\\,iw-{W})"
    tall = round(H * zoom / 2) * 2
    dim = (",boxblur=60:3" if e.get("blur") else "") + ",eq=brightness=-0.06" if e["how"] == "card" else ""
    return f"[{i}:v]scale=-2:{tall},crop={W}:{H}:{x}:(ih-{H})*0.45{dim},{end}"


def make(edited: Path, srt: Path, shots: list, clips: dict[int, Path], hook: str, cfg: dict[str, Any], out_dir: Path,
         face: Path | None = None, face_s: float = 0.0) -> Path:
    """The cut. `face`: the presenter speaking the first sentence, in place of the first shot (test 2)."""
    from pipeline.post import audio
    from pipeline.post.packaging import _show_name
    from pipeline.post.visual_assets import Renderer
    work = out_dir / "shorts" / "tiktok"
    work.mkdir(parents=True, exist_ok=True)
    dest = out_dir / "shorts" / NAME
    text = srt.read_text(encoding="utf-8")
    spoken = audio.duration_of(edited)
    last = max((b for _, b, _ in cues(text)), default=spoken)
    total = round(min(spoken, last) + TAIL, 3)
    said = (out_dir / "script.md").read_text(encoding="utf-8") if (out_dir / "script.md").exists() else ""
    hook_t = hook_end(text, said)
    shots_ = plan(shots, clips, total, _names(cfg, out_dir), card_hold(out_dir.name))
    if not shots_:
        raise ValueError("no shots")
    if face:
        shots_ = [{"a": 0.0, "b": (till := min(face_s or hook_t, hook_t)), "how": "fill", "src": face, "kind": "face", "x": 0.5}] + [
            dict(e, a=max(e["a"], till)) for e in shots_ if e["b"] > till + 0.3]
        shots_[1:2] = [dict(shots_[1], a=till)] if len(shots_) > 1 else []
    inputs: list[str] = []
    graph: list[str] = []
    for i, e in enumerate(shots_):
        frames = max(1, round(e["b"] * FPS) - round(e["a"] * FPS))
        src = e.get("under") if e["how"] == "card" else e["src"]
        if e["how"] == "photo":
            w, h = _size(Path(src))
            # a wide picture of a named person may hold the face anywhere: shown whole, never cut
            e["wide"] = bool(e.get("name")) and w > h * 1.1
            inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{frames / FPS + 0.5:.3f}", "-i", str(src)]
        elif e["how"] == "edit":
            inputs += ["-ss", f"{e['a']:.3f}", "-t", f"{frames / FPS + 0.5:.3f}", "-i", str(edited)]
        else:
            if "x" not in e:
                e["x"] = focus(Path(src)) if e["how"] in ("fill", "card") else 0.5
            inputs += ["-stream_loop", "-1", *(["-ss", f"{e['skip']:.3f}"] if e.get("skip") else []),
                       "-t", f"{frames / FPS + 0.5:.3f}", "-i", str(src)]
        graph.append(shot_filter(i, e, frames))
    graph.append("".join(f"[v{i}]" for i in range(len(shots_))) + f"concat=n={len(shots_)}:v=1:a=0[b0]")
    layers: list[tuple[Path, float, float]] = []
    show = _show_name(cfg)
    dark, gold = "rgba(10,8,30,.78)", HOUSE.accent
    with Renderer(W, H) as r:
        def put(name: str, page: str, a: float, b: float) -> None:
            if b > a:
                layers.append((r.still(page, work / f"{name}.png", transparent=True), a, b))
        ask = ask_from(text, said)
        for i, e in enumerate(shots_):
            if e["how"] == "card":
                put(f"card_{i}", card_html(e["figure"], e["label"]), max(e["a"], hook_t), e["b"])
            c = e.get("credit") or {}
            by = f"Photo: {c.get('author')}, {c.get('license')}" if str(c.get("license", "")).upper().startswith("CC BY") else ""
            put(f"mark_{i}", mark_html(show, by), e["a"], e["b"])
            if e.get("name"):
                put(f"name_{i}", name_html(e["name"], e.get("role", "")), max(e["a"], hook_t), min(e["b"], ask or total))
        if hook:
            size, low = 84 if len(hook) <= 30 else 70 if len(hook) <= 48 else 60, shots_[0]["b"] if face else 0.0
            put("hook_face", lines_html(hook, size, 960, "#fff", dark), 0.0, low)     # below his chin, never on his face
            put("hook", lines_html(hook, size, 215, "#fff", dark), low, hook_t)
        caps = captions(text, hook_t if hook else 0.0, total)
        for k, (a, b, words) in enumerate(caps):
            strong = bool(re.search(r"\d", words)) or k == len(caps) - 1
            put(f"cap_{k:02d}", lines_html(words, 78, 1230, gold if strong else "#fff", dark), a, b)
        if ask is not None:
            put("ask", lines_html(ui("answer_below"), 58, 1115,   # above the captions: under them, a second line ran into it
                                   "#14102e", gold), ask, total)
    first = len(shots_)
    for k, (png, a, b) in enumerate(layers):
        inputs += ["-i", str(png)]
        graph.append(f"[b{k}][{first + k}:v]overlay=0:0:enable='between(t,{a:.3f},{b - 0.001:.3f})'[b{k + 1}]")
    voice = first + len(layers)
    inputs += ["-i", str(edited)]
    fmt = "aformat=sample_rates=48000:channel_layouts=stereo"
    gain = min(12.0, -14.0 - audio.measure(edited)["input_i"])
    graph.append(f"[{voice}:a]{fmt},volume={gain:.2f}dB,apad,atrim=0:{total:.3f}[sp]")
    s = cfg.get("post", {}).get("shorts", {})
    if str(cfg.get("post", {}).get("audio", {}).get("music", "generated")) == "generated":
        bed = audio.music_loop(work / "bed.wav")
        low = float(s.get("music_lufs", -30)) - audio.measure(bed)["input_i"]
        inputs += ["-stream_loop", "-1", "-i", str(bed)]
        graph.append(f"[{voice + 1}:a]atrim=0:{total:.3f},asetpts=PTS-STARTPTS,{fmt},volume={low:.2f}dB,"
                     f"afade=t=in:d=0.3,afade=t=out:st={total - 1:.3f}:d=1[bd]")
        graph.append(f"[sp][bd]amix=inputs=2:duration=first:normalize=0,{LIMIT}[a]")
    else:
        graph.append(f"[sp]{LIMIT}[a]")
    from pipeline.post.shorts import _timed
    if not _timed(*inputs, "-filter_complex", ";".join(graph), "-map", f"[b{len(layers)}]", "-map", "[a]",
                  "-t", f"{total:.3f}", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                  "-r", str(FPS), "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart", str(dest)):
        dest.unlink(missing_ok=True)
        raise RuntimeError("the encode was stopped")
    got = audio.duration_of(dest)
    if abs(got - total) > 0.5:
        dest.unlink(missing_ok=True)
        raise RuntimeError(f"{got:.1f} s long, expected {total:.1f} s")
    log.info("TikTok cut: %s, %.1f s, %d shots, opening line to %.1f s", dest.name, total, len(shots_), hook_t)
    return dest


def presenter(week: str) -> dict[str, Any]:
    """The presenter's opening, from reviewed/<week>/shorts.yaml. `presenter_ok: yes`: the founder has heard and approved
    this Short's narration; presenter clips are bought last, only after that (founder 2026-12-26), so nothing else
    buys one. `presenter_clip`: a clip already bought, kept in that folder. `presenter_seconds`: he is on screen this
    long, then footage (cut before a wrong gesture: two fingers up on "sixteen billion", 2026-12-31)."""
    import yaml

    from pipeline.post.shorts import REVIEWED
    f = REVIEWED / week / "shorts.yaml"
    d = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.exists() else {}
    clip = REVIEWED / week / str(d.get("presenter_clip") or "-")
    return {"ok": d.get("presenter_ok") is True, "clip": clip if clip.is_file() else None,
            "seconds": float(d.get("presenter_seconds") or 0)}


def card_hold(week: str) -> float:
    """How long a card may stay before footage takes over: `card_seconds` in reviewed/<week>/shorts.yaml, else LONG.
    For a story whose footage does not fit the card's line (2027-01-02: a printer under the generator's line)."""
    import yaml

    from pipeline.post.shorts import REVIEWED
    f = REVIEWED / week / "shorts.yaml"
    return float(((yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.exists() else {}).get("card_seconds") or LONG)


def presenter_ok(week: str) -> bool:
    return presenter(week)["ok"]


def add(made: list[dict[str, Any]], edited: Path, srt: Path | None, shots: list, clips: dict[int, Path],
        cfg: dict[str, Any], out_dir: Path) -> None:
    """TikTok's cut beside a news Short's usual file. It never costs the Short: on any failure TikTok posts the usual
    file, and the log says why."""
    s = cfg.get("post", {}).get("shorts", {})
    if not (s.get("tiktok_cut") or {}).get("enabled") or len(made) != 1 or not srt or not srt.exists() or not shots:
        return
    import shutil
    sh = made[0]
    try:
        who = presenter(out_dir.name)
        face = who["clip"] if who["ok"] else None
        if who["ok"] and not face:
            from pipeline.post.shorts import opener_face
            script = out_dir / "script.md"
            face = opener_face(edited, 0.0, hook_end(
                srt.read_text(encoding="utf-8"), script.read_text(encoding="utf-8") if script.exists() else "") + 0.3, out_dir / "shorts", cfg)
        make(edited, srt, shots, clips, str(sh.get("hook") or sh.get("title") or ""), cfg, out_dir, face, who["seconds"])
        sh.update(tiktok=NAME, tiktok_variant="E" if face else "D")
        (out_dir / "shorts" / "shorts.json").write_text(json.dumps(made, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        log.warning("TikTok cut not made (%s); TikTok gets the usual file", str(exc)[:400])
    finally:
        shutil.rmtree(out_dir / "shorts" / "tiktok", ignore_errors=True)
