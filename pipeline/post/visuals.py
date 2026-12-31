"""
Shot timeline: where each shot starts and ends in the rendered video, and whether the episode
meets the visual standard (config/visual_standard.md).

Timing: Whisper's subtitle segments give real times. A script word offset maps to a time by
scaling it onto the transcript's words (the two counts differ a little), then snaps to the
nearest subtitle start within a couple of seconds, so cuts land on sentence starts.
Without subtitles (the review issue, before any video exists) times come from words per minute.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pipeline.script_format import count_spoken_words, extract_shots


@dataclass
class Shot:
    mode: str            # face | visual | corner
    kind: str            # "" | source | number | title | stock | photo | generated | motion | timeline | map
    payload: str
    start: float
    end: float
    notes: list[str] = field(default_factory=list)
    media: str = ""       # a photo shot's original picture, for the upright TikTok cut (post/tiktok_cut.py)
    credit: dict[str, Any] | None = None

    @property
    def seconds(self) -> float:
        return self.end - self.start


def read_srt(srt: Path | None) -> list[tuple[float, float, str]]:
    if not srt or not srt.exists():
        return []
    ts = r"(\d\d):(\d\d):(\d\d)[,.](\d\d\d)"
    out = []
    for block in re.split(r"\n\s*\n", srt.read_text(encoding="utf-8").strip()):
        m = re.search(ts + r"\s*-->\s*" + ts, block)
        if not m:
            continue
        g = list(map(int, m.groups()))
        a = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        b = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        text = " ".join(l for l in block.splitlines()[2:] if l.strip())
        out.append((a, b, text))
    return out


_ARABIC = re.compile(r"[\u0600-\u06FF]")
_GLOSS = re.compile(r"\(\s*[A-Za-z0-9][^()\u0600-\u06FF]*\)")      # script_format.caption_text writes « (Name)»


def word_clock(segments: list[tuple[float, float, str]]) -> list[float]:
    """The start time of every transcript word, spreading each segment's words across its span."""
    times: list[float] = []
    for a, b, text in segments:
        # An Arabic caption shows a name's Latin spelling in brackets, «داريو أمودي (Dario Amodei)», which nobody
        # says and the script's word count leaves out. Counted as words, the glosses ran the clock fast: the
        # Arabic Amodei Short's opening photo ended at 2.4 s instead of 5.7 s and was dropped as a sliver
        # (2026-12-11). English captions have no such glosses and are read as before.
        words = (_GLOSS.sub(" ", text) if _ARABIC.search(text) else text).split() or [""]
        step = (b - a) / len(words)
        times += [a + k * step for k in range(len(words))]
    return times


_SENTENCE_END = re.compile(r"[.!?؟:؛…]\W*$")


def mid_sentence(script: str) -> list[bool]:
    """For each shot marker (extract_shots order): does it fire inside a sentence, i.e. is the last spoken text before
    it not the end of a sentence? A marker at the very start fires at a sentence start."""
    return [m for m, _ in _marker_context(script)]


def _marker_context(script: str) -> list[tuple[bool, list[str]]]:
    """(mid-sentence?, the first spoken words after it) for each shot marker, in extract_shots order."""
    from pipeline.script_format import MARKER_RE, parse_shot, spoken_text, spoken_words
    out: list[tuple[bool, list[str]]] = []
    last, pos = "", 0
    for m in MARKER_RE.finditer(script):
        said = spoken_text(MARKER_RE.sub(" ", script[pos:m.start()])).strip()
        last = said or last
        pos = m.end()
        if parse_shot(m.group("body")):
            after = spoken_words(spoken_text(MARKER_RE.sub(" ", script[m.end():m.end() + 400])))[:3]
            out.append((bool(last) and not _SENTENCE_END.search(last), after))
    return out


_HARAKAT = re.compile(r"[\u064B-\u0652\u0640]")


def _norm(word: str) -> str:
    w = re.sub(r"\{[^}]*\}", "", word)
    return re.sub(r"[^\w]", "", _HARAKAT.sub("", w)).lower()


def transcript_words(segments: list[tuple[float, float, str]]) -> list[str]:
    """The transcript's words, in the same order and count as word_clock's times."""
    out: list[str] = []
    for _, _, text in segments:
        out += (_GLOSS.sub(" ", text) if _ARABIC.search(text) else text).split() or [""]
    return out


def plan(script: str, duration: float, srt: Path | None = None, wpm: int = 130,
         snap: float = 2.0, min_shot: float = 1.5, max_visual: float = 12.0,
         corner: bool = True, face_mode: str = "normal", face_keep: float = 8.0,
         hide: list[tuple[float, float]] | None = None,
         face_only: list[tuple[float, float]] | None = None, card_max: float = 5.0,
         card_min: float = 3.0, chart_min: float = 6.0, chart_max: float = 10.0) -> list[Shot]:
    """Shot timeline for the edit.

    A source, number or title card stays on screen at most `card_max` seconds; the rest of its shot
    continues with a house tech animation (`_cap_cards`). A chart (timeline or map, charts.yaml) builds in over a few
    seconds, so it holds at least `chart_min` and at most `chart_max` seconds, and is never cut into parts.

    `corner=False` (visuals.corner.enabled off) renders every corner shot as a full-screen visual.
    `face_mode="minimal"` keeps the presenter's face only for the opening and the sign-off (each at
    most `face_keep` seconds); every other face shot becomes a house tech animation.
    `hide` spans (repaired speech, see post/repair.py) never show the face: the voice there no
    longer matches the lips.
    `face_only` spans (a voice-first render, video/voicefirst.py) are the only places the face can
    show: there the avatar video sits in the render, everywhere else is a visual. Minimal-face
    trimming does not move them."""
    marks = extract_shots(script)
    context = _marker_context(script)
    total_words = max(1, count_spoken_words(script))
    segs = read_srt(srt)
    clock = word_clock(segs)
    heard = [_norm(w) for w in transcript_words(segs)]
    starts = [a for a, _, _ in segs]

    def find(i0: int, after: list[str], reach: int = 25) -> int | None:
        """The transcript word nearest i0 where the marker's next words are heard."""
        want = [_norm(w) for w in after if _norm(w)]
        if not want:
            return None
        hits = [j for j in range(max(0, i0 - reach), min(len(heard), i0 + reach + 1))
                if heard[j:j + len(want)] == want]
        return min(hits, key=lambda j: abs(j - i0)) if hits else None

    def at(word: int, inside: bool = False, after: list[str] | None = None) -> float:
        if clock:
            i0 = min(len(clock) - 1, round(word * len(clock) / total_words))
            t = clock[i0]
            if inside:
                # A shot that fires inside a sentence (a number after «...مجموعها [Pause]») goes where its own words
                # are heard, never to a sentence start: snapped there it met the next shot, had no length and was
                # dropped (W51 draft, 2026-12-14: the 6 trillion card), or came seconds late (the 100 staff card).
                j = find(i0, after or [])
                return clock[j] if j is not None else t
            near = min(starts, key=lambda s: abs(s - t))
            return near if abs(near - t) <= snap else t
        return word / wpm * 60 * (duration / max(1e-6, total_words / wpm * 60))

    shots: list[Shot] = []
    if not marks:
        return [Shot("face", "", "", 0.0, duration)]
    if marks[0].at_word > 0:
        shots.append(Shot("face", "", "", 0.0, 0.0))
    prev = -1.0
    for k, mk in enumerate(marks):
        inside, after = context[k] if k < len(context) else (False, [])
        t = 0.0 if mk.at_word == 0 else at(mk.at_word, inside, after)
        if t <= prev and mk.at_word > marks[k - 1].at_word and clock:
            # Snapped back onto (or before) the shot before it: that shot would lose all its time. Take the word's
            # own time instead, and never less than the shot before it plus a moment.
            i0 = min(len(clock) - 1, round(mk.at_word * len(clock) / total_words))
            j = find(i0, after)
            t = max(clock[j] if j is not None else clock[i0], prev + 0.5)
        prev = t
        mode = "visual" if mk.mode == "corner" and not corner else mk.mode
        shots.append(Shot(mode, mk.kind, mk.payload, t, t))
    # Close each shot at the next one's start; drop zero-length shots, then merge slivers forward.
    shots.sort(key=lambda s: s.start)
    for a, b in zip(shots, shots[1:]):
        a.end = b.start
    shots[-1].end = duration
    shots = [s for s in shots if s.end - s.start > 1e-3]
    merged: list[Shot] = []
    for s in shots:
        if merged and s.mode == "face" and merged[-1].mode == "face":
            merged[-1].end = s.end      # two [Face] markers in a row are one continuous shot
            continue
        if merged and s.seconds < min_shot and s.kind not in CARDS:   # a card is never dropped: it is held longer below
            merged[-1].end = s.end
            merged[-1].notes.append(f"absorbed a {s.seconds:.1f}s {s.mode} shot")
            continue
        merged.append(s)
    if merged:
        merged[0].start = 0.0
        merged[-1].end = duration
    # A full-screen visual that runs long is cut into equal parts no longer than `max_visual`. Stock
    # parts keep the same search, and the asset builder never reuses a clip, so each part is a new
    # picture of the same subject (W46-en held single shots for 20–30 s). With the corner layout on,
    # a long visual still switches to it halfway instead.
    # A card or a photo is never cut: it has no second picture to show, and the second part replayed the first's
    # build-in (W51 draft, 2026-12-14: a 10 s number card counted 3, then 2 → 3 again). Cards are held and capped by
    # _cap_cards instead.
    out: list[Shot] = []
    for s in _cap_cards(merged, card_max, min_shot, chart_max):
        if s.mode == "visual" and s.seconds > max_visual and s.kind not in CARDS + ("photo",):
            if corner:
                mid = s.start + s.seconds / 2
                out.append(Shot("visual", s.kind, s.payload, s.start, mid, s.notes + ["split: long visual"]))
                out.append(Shot("corner", s.kind, s.payload, mid, s.end, ["split: second half in corner layout"]))
                continue
            n = int(-(-s.seconds // max_visual))
            step = s.seconds / n
            for k in range(n):
                out.append(Shot("visual", s.kind, s.payload, s.start + k * step, s.start + (k + 1) * step,
                                s.notes + ["split: long visual"] if k == 0 else [f"split: part {k + 1} of a long visual"]))
        else:
            out.append(s)
    out = _hold_cards(out, card_min, min_shot, chart_min)
    if face_only is not None:
        cut = _only_faces(out, [(max(0.0, a), min(duration, b)) for a, b in face_only if b > a], min_shot)
        return _hold_cards(cut, card_min, min_shot, chart_min)       # a face clip may have cut into a card: hold it again
    return _less_face(out, face_mode, face_keep, hide or [])


# The house look for shots that were face: a wider rotation than the director's eight, so a
# minimal-face episode does not loop the same few clips.
# W46-en: "data visualization dashboard" (figures on screen), "smart city night lights" (a foreign skyline
# under a Saudi story) and "cloud computing icons" (other companies' logos) were removed from this pool.
HOUSE_EXTRA = ["glowing fiber optic cables, macro",
               "binary code rain, blue", "robot arm in a modern lab",
               "quantum computer close-up, golden light", "network cables plugged into a switch",
               "programmer typing at night, screen glow", "satellite orbiting earth at night",
               "microchip production line", "abstract AI brain made of light",
               "cybersecurity padlock hologram", "motherboard close-up, slow pan",
               "server room corridor, slow walk"]


CHARTS = ("timeline", "map", "list", "gulfmap")  # charts.yaml explainer charts (2026-11-30); list and Gulf map cards build in like one (2026-12-15)
CARDS = ("source", "number", "title") + CHARTS
TEXT_CARDS = ("source", "number", "title", "list")   # words on the theme's plate: several in a row read as one card


def card_runs(shots: list, limit: int = 2) -> list[tuple[int, int]]:
    """Runs of more than `limit` text cards in a row, as (index of the first card, cards in the run).

    Founder 2026-12-20: on 6 finished edits, 59% of the time spent on one unchanged background was planned that way,
    card after card with no picture asked for (W50: three title cards in a row, 25 s). The house animation that
    takes over from a long card sits on the same ground, so it neither counts nor breaks a run. Works on the
    script's marks and on the planned shots alike (both have `mode`, `kind` and `payload`)."""
    out, first, n = [], None, 0
    for i, s in enumerate(list(shots) + [None]):
        if s is not None and s.mode != "face" and s.kind in TEXT_CARDS:
            first, n = (i if first is None else first), n + 1
        elif s is not None and s.kind == "motion" and "house" in str(s.payload) and first is not None:
            continue
        else:
            if n > limit:
                out.append((first, n))
            first, n = None, 0
    return out


def _hold_cards(shots: list[Shot], card_min: float, min_shot: float, chart_min: float | None = None) -> list[Shot]:
    """A card stays long enough to read. W46-en: the faster pace left number and title cards on screen for
    one or two seconds, and two number cards were dropped as slivers. A card shorter than `card_min`
    takes the time from the footage after it, then before it; and, when cards stand on both sides
    (W48-en: "The week in three points" for 1.9 s between two long title cards), from a neighbouring card
    that can spare it and still be read itself. A chart needs `chart_min` (its build-in alone takes ~3 s)."""
    def least(x: Shot) -> float:
        return chart_min if chart_min is not None and x.kind in CHARTS else card_min
    for i, s in enumerate(shots):
        if s.mode == "face" or s.kind not in CARDS or s.seconds >= least(s):
            continue
        nxt = shots[i + 1] if i + 1 < len(shots) else None
        prev = shots[i - 1] if i else None
        # footage first (it may shrink to min_shot), cards second (they keep card_min)
        for other, from_card in ((nxt, False), (prev, False), (nxt, True), (prev, True)):
            need = least(s) - s.seconds
            if need <= 0.01 or other is None or other.mode == "face" or (other.kind in CARDS) != from_card:
                continue
            take = min(need, max(0.0, other.seconds - (least(other) if from_card else min_shot)))
            if take <= 0:
                continue
            if other is nxt:
                s.end += take
                other.start += take
            else:
                s.start -= take
                other.end -= take
    return shots


def _cap_cards(shots: list[Shot], card_max: float, min_shot: float, chart_max: float | None = None) -> list[Shot]:
    """A card longer than `card_max` (plus a shot's worth of slack) holds for `card_max`, then the
    shot continues with a house tech animation, taken from the far end of the pool so it does not
    repeat the minimal-face rotation."""
    from pipeline.scripting.director import HOUSE_STOCK
    pool = HOUSE_STOCK + HOUSE_EXTRA
    out: list[Shot] = []
    for s in shots:
        cap = (chart_max if chart_max is not None else card_max) if s.kind in CHARTS else card_max
        if s.mode != "face" and s.kind in CARDS and s.seconds > cap + min_shot:
            cut = s.start + cap
            out += [Shot(s.mode, s.kind, s.payload, s.start, cut, s.notes + [f"card held {cap:g}s"]),
                    Shot(s.mode, "motion", "house animation", cut, s.end, ["after a card: house animation"])]
            # 2026-11-29: this used to be a stock search, which put a hooded figure and a green "matrix" clip
            # after W48-en's cards; the house animation is ours and never off-topic.
        else:
            out.append(s)
    return out


def _less_face(shots: list[Shot], face_mode: str, keep: float, hide: list[tuple[float, float]]) -> list[Shot]:
    from pipeline.scripting.director import HOUSE_STOCK
    pool = HOUSE_STOCK + HOUSE_EXTRA
    house = iter(range(10_000))

    def visual(a: float, b: float, why: str) -> Shot:
        return Shot("visual", "stock", pool[next(house) % len(pool)], a, b, [why])

    def split_hidden(s: Shot) -> list[Shot]:
        """Face shot minus the repaired spans: the face stays where its lips still match the voice."""
        cuts = sorted((max(s.start, a - 0.2), min(s.end, b + 0.2)) for a, b in hide if a < s.end and b > s.start)
        if not cuts:
            return [s]
        pieces, t = [], s.start
        for a, b in cuts:
            if a > t:
                pieces.append(("face", t, a))
            pieces.append(("hide", max(a, t), b))
            t = max(t, b)
        if t < s.end:
            pieces.append(("face", t, s.end))
        out: list[Shot] = []
        for kind, a, b in pieces:      # face slivers under a second read as a glitch: cover them too
            kind = "hide" if kind == "face" and b - a < 1.0 else kind
            if out and kind == "hide" and out[-1].mode == "visual":
                out[-1].end = b
            elif kind == "hide":
                out.append(visual(a, b, "face hidden: repaired speech") if s.mode == "face"
                           else Shot("visual", s.kind, s.payload, a, b, ["corner hidden: repaired speech"]))
            else:
                out.append(Shot(s.mode, s.kind, s.payload, a, b, s.notes))
        return out

    faces = [n for n, s in enumerate(shots) if s.mode == "face"]
    trimmed: list[Shot] = []
    for n, s in enumerate(shots):
        if s.mode != "face" or face_mode != "minimal":
            trimmed.append(s)
        elif n == faces[0] and s.seconds > keep:
            trimmed += [Shot("face", "", "", s.start, s.start + keep, s.notes), visual(s.start + keep, s.end, "minimal face")]
        elif n == faces[-1] and n != faces[0] and s.seconds > keep:
            trimmed += [visual(s.start, s.end - keep, "minimal face"), Shot("face", "", "", s.end - keep, s.end, s.notes)]
        elif n in (faces[0], faces[-1]):
            trimmed.append(s)
        else:
            trimmed.append(visual(s.start, s.end, "minimal face"))
    out: list[Shot] = []
    for s in trimmed:
        out += split_hidden(s) if s.mode in ("face", "corner") and hide else [s]
    return out


def _only_faces(shots: list[Shot], spans: list[tuple[float, float]], min_shot: float = 1.0) -> list[Shot]:
    base = []
    for s in shots:   # no face (nor corner presenter) outside the spans: the render has none
        if s.mode == "face":
            # Our house animation, not a stock search: the line is the presenter's own (a greeting, a sign-off), so
            # no footage fits it (s3e03 draft 2026-12-02: a fiery sunset, before that a neon tunnel, over the sign-off)
            base.append(Shot("visual", "motion", "house animation", s.start, s.end, ["voice-first: no face here"]))
        else:
            base.append(Shot("visual", s.kind, s.payload, s.start, s.end, list(s.notes)))
    spans = sorted(spans)
    pieces = [Shot("face", "", "", a, b, ["voice-first face span"]) for a, b in spans]
    for s in base:
        t = s.start
        for fa, fb in spans:
            if fb <= t or fa >= s.end:
                continue
            if fa > t:
                pieces.append(Shot(s.mode, s.kind, s.payload, t, fa, list(s.notes)))
            t = max(t, fb)
        if t < s.end:
            pieces.append(Shot(s.mode, s.kind, s.payload, t, s.end, list(s.notes)))
    # No sliver (founder 2026-11-29: no shot under 3 s). A face clip rarely ends exactly where its line does, and
    # W48-en flashed 0.4 to 0.7 s of stock after four face clips. A piece of footage shorter than `min_shot` joins
    # the visual before it, else the visual after it; between two face clips it has nowhere to go and stays.
    kept: list[Shot] = []
    for s in sorted(pieces, key=lambda x: x.start):
        if s.seconds <= 1e-3:
            continue
        if s.mode == "visual" and s.kind not in CARDS and s.seconds < min_shot and kept and kept[-1].mode == "visual":
            kept[-1].end = s.end
            continue
        kept.append(s)
    out: list[Shot] = []
    for n, s in enumerate(kept):
        nxt = kept[n + 1] if n + 1 < len(kept) else None
        if s.mode == "visual" and s.seconds < 0.1 and out:     # W48-en ended on a 0.01 s shot after the sign-off:
            out[-1].end = s.end                                # under a frame or two, whatever comes before holds
            continue
        if s.mode == "visual" and s.kind not in CARDS and s.seconds < min_shot and nxt and nxt.mode == "visual":
            nxt.start = s.start
            continue
        out.append(s)
    return out


def lint(shots: list[Shot], std: dict[str, Any] | None = None) -> dict[str, Any]:
    std = std or {}
    lo, hi = std.get("face_share", [0.10, 0.20])
    cap = std.get("face_share_max", 0.25)
    max_face, max_visual = std.get("max_face_seconds", 12), std.get("max_visual_seconds", 12)
    total = sum(s.seconds for s in shots) or 1.0
    face = sum(s.seconds for s in shots if s.mode == "face")
    share = face / total
    warnings = []
    if std.get("face_mode") in ("minimal", "openers"):
        lo = 0.0       # founder choice 2026-11-07: face only at the open and the sign-off
    if share > cap or share < lo:
        warnings.append(f"face on screen {share:.0%} (standard: {lo:.0%}–{hi:.0%}, never above {cap:.0%})")
    for s in shots:
        if s.mode == "face" and s.seconds > max_face:
            warnings.append(f"{s.seconds:.0f}s face stretch at {s.start:.0f}s (max {max_face}s)")
        if s.mode != "face" and s.seconds > max_visual and s.kind not in CARDS:   # cards: max_card_seconds below
            warnings.append(f"{s.seconds:.0f}s {s.kind} shot at {s.start:.0f}s (max {max_visual}s; the clip will loop or hold)")
        if s.kind in ("source", "number", "title") and s.seconds > std.get("max_card_seconds", 5) + 1.5:
            warnings.append(f"{s.seconds:.0f}s {s.kind} card at {s.start:.0f}s (max {std.get('max_card_seconds', 5)}s still)")
        if s.mode != "face" and s.kind in CHARTS:
            lo_c, hi_c = std.get("chart_min_seconds", 6), std.get("chart_max_seconds", 10)
            if s.seconds < lo_c - 0.05:
                warnings.append(f"{s.seconds:.1f}s {s.kind} chart at {s.start:.0f}s (needs {lo_c}s to be read)")
            elif s.seconds > hi_c + 1.5:
                warnings.append(f"{s.seconds:.0f}s {s.kind} chart at {s.start:.0f}s (max {hi_c}s)")
    limit = int(std.get("max_cards_in_a_row", 2))
    for i, n in card_runs(shots, limit):
        warnings.append(f"{n} cards in a row from {shots[i].start:.0f}s (max {limit}: put a picture between them)")
    kinds = {k: sum(1 for s in shots if s.kind == k) for k in ("source", "number", "title", "stock", "photo", "generated", "motion",
                                                                   "timeline", "map", "list", "gulfmap", "illustration")}
    return {"face_share": round(share, 3), "shots": len(shots), "kinds": kinds,
            "corner": sum(1 for s in shots if s.mode == "corner"), "warnings": warnings}


def shotlist_md(shots: list[Shot], report: dict[str, Any], estimated: bool, titles: dict[str, str] | None = None) -> str:
    def ts(x: float) -> str:
        return f"{int(x // 60)}:{int(x % 60):02d}"
    head = [f"## Shot list{' (estimated timings)' if estimated else ''}", "",
            f"Face on screen **{report['face_share']:.0%}** · {report['shots']} shots · "
            + " · ".join(f"{v} {k}" for k, v in report["kinds"].items()) + f" · {report['corner']} corner", ""]
    if report["warnings"]:
        head += ["⚠️ Against the visual standard:"] + [f"- {w}" for w in report["warnings"]] + [""]
    else:
        head += ["✅ Meets the visual standard.", ""]
    rows = ["| time | shot | content |", "|---|---|---|"]
    for s in shots:
        label = {"face": "face", "visual": f"{s.kind}", "corner": f"{s.kind} + corner"}[s.mode]
        content = (titles or {}).get(s.payload, s.payload) if s.kind == "source" else s.payload
        rows.append(f"| {ts(s.start)}–{ts(s.end)} | {label} | {content.replace('|', '/') if content else ''} |")
    return "\n".join(head + ["<details><summary>All shots</summary>", ""] + rows + ["", "</details>"]) + "\n"
