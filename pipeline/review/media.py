"""The x10 review's measurements on a rendered file (founder 2026-12-16: "the X10 review automatic at every stage").

Everything here is code, no model: ffmpeg reads the file once for the sound and once for the picture, and numpy does
the rest, so the checks are the same on every run and every test can feed them made-up samples.

Sound: loudness (EBU R128 integrated, range, true peak), dead air in the mix, the voice's pauses, the joins between
voice chunks (gap and level jump, from voice_joins.json) and the music bed under the voice (the mix's level in the
voice's pauses against the voice).
Picture: one small grey frame every 2.5 s (`EVERY`), for black stretches, a picture standing still, one background
held while only the words on it change, and shots that show the same picture twice; card reading time from shots.json.
Words: the captions against the approved script, what Whisper heard against the script (scripts/transcript_report.py),
and the delivery pace per section.

Times are on the FINAL video's timeline (the sting moves everything after it; pipeline/post/packaging.to_final)."""
from __future__ import annotations

import json
import logging
import re
import subprocess
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import numpy as np

log = logging.getLogger(__name__)

EVERY = 2.5            # seconds between sampled frames (X10_REVIEW.md: "frames every 2-3 s")
RATE = 16000           # samples a second for the sound checks (speech and silence, not hi-fi)
FRAME_W, FRAME_H = 64, 36
CARDS = ("number", "title", "source", "timeline", "map", "list", "gulfmap")


def ts(x: float | None) -> str:
    if x is None:
        return ""
    return f"{int(x // 60)}:{int(x % 60):02d}"


# ── ffmpeg ───────────────────────────────────────────────────────────────────
def probe(path: Path) -> dict[str, Any]:
    """{width, height, duration, audio, video}; zeros/False for what is not there."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                        "-of", "json", str(path)], capture_output=True, text=True)
    try:
        d = json.loads(r.stdout or "{}")
    except ValueError:
        d = {}
    streams = d.get("streams") or []
    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    return {"width": int(v.get("width") or 0), "height": int(v.get("height") or 0),
            "duration": float((d.get("format") or {}).get("duration") or 0),
            "video": bool(v), "audio": any(s.get("codec_type") == "audio" for s in streams)}


def parse_ebur128(text: str) -> dict[str, float]:
    """The summary block of ffmpeg's ebur128 filter → {lufs, lra, true_peak} (what is missing is left out)."""
    out: dict[str, float] = {}
    summary = text.rsplit("Summary:", 1)[-1]
    for key, pat in (("lufs", r"I:\s+(-?[\d.]+|-inf) LUFS"), ("lra", r"LRA:\s+(-?[\d.]+) LU\b"),
                     ("true_peak", r"Peak:\s+(-?[\d.]+|-inf) dBFS")):
        m = re.findall(pat, summary)
        if m and m[-1] != "-inf":
            out[key] = float(m[-1])
    return out


def loudness(path: Path) -> dict[str, float]:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True)
    return parse_ebur128(r.stderr or "")


def mono(path: Path, rate: int = RATE) -> np.ndarray:
    """The file's sound as mono floats in [-1, 1] at `rate` (empty when it has none)."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"],
                       capture_output=True)
    return np.frombuffer(r.stdout or b"", dtype=np.int16).astype(np.float32) / 32768.0


def frames(path: Path, every: float = EVERY) -> np.ndarray:
    """One small grey frame every `every` seconds: shape (n, FRAME_H, FRAME_W), uint8."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-an", "-vf",
                        f"fps=1/{every},scale={FRAME_W}:{FRAME_H},format=gray", "-f", "rawvideo", "-"],
                       capture_output=True)
    raw = np.frombuffer(r.stdout or b"", dtype=np.uint8)
    n = raw.size // (FRAME_W * FRAME_H)
    return raw[: n * FRAME_W * FRAME_H].reshape(n, FRAME_H, FRAME_W)


# ── sound ────────────────────────────────────────────────────────────────────
def frame_db(samples: np.ndarray, rate: int = RATE, frame: float = 0.02) -> np.ndarray:
    """RMS level in dBFS of each `frame`-second slice."""
    n = int(rate * frame)
    k = samples.size // n
    if k == 0:
        return np.zeros(0, dtype=np.float32)
    x = samples[: k * n].reshape(k, n)
    rms = np.sqrt(np.mean(x * x, axis=1) + 1e-12)
    return 20 * np.log10(rms)


def quiet_runs(samples: np.ndarray, rate: int = RATE, floor_db: float = -40.0, min_s: float = 0.3,
               frame: float = 0.02) -> list[tuple[float, float]]:
    """(start, end) of every stretch quieter than `floor_db` lasting at least `min_s`."""
    db = frame_db(samples, rate, frame)
    out, start = [], None
    for i, quiet in enumerate(np.append(db < floor_db, False)):
        if quiet and start is None:
            start = i
        elif not quiet and start is not None:
            if (i - start) * frame >= min_s - 1e-9:
                out.append((round(start * frame, 2), round(i * frame, 2)))
            start = None
    return out


def speech_db(samples: np.ndarray, a: float, b: float, rate: int = RATE, floor_db: float = -45.0) -> float | None:
    """The level of the speech between a and b seconds: the mean of the frames above `floor_db` (pauses left out)."""
    seg = samples[max(0, int(a * rate)): max(0, int(b * rate))]
    db = frame_db(seg, rate)
    act = db[db > floor_db]
    return float(np.mean(act)) if act.size else None


def outside(t: float, windows: list[tuple[float, float]]) -> bool:
    return not any(a - 0.5 <= t <= b + 0.5 for a, b in windows)


def sound(lufs: dict[str, float], mix: np.ndarray, voice: np.ndarray | None, joins: list[dict[str, Any]],
          cfg: dict[str, Any], skip: list[tuple[float, float]], sting: tuple[float, float] | None) -> tuple[list[dict], dict]:
    """Findings and measurements for the sound. `mix` is the final file's sound (final timeline); `voice` the
    narration alone (edit timeline: before the sting), when it is still there."""
    from pipeline.post.packaging import to_final
    a = (cfg.get("post") or {}).get("audio") or {}
    target, tp_max = float(a.get("loudness_lufs", -14)), float(a.get("true_peak", -1.5))
    out: list[dict] = []
    m: dict[str, Any] = {"loudness": lufs}
    if "lufs" in lufs:
        off = lufs["lufs"] - target
        if abs(off) > 2.0:
            out.append(F("sound", "major", f"Loudness {lufs['lufs']:.1f} LUFS, {abs(off):.1f} LU off the {target:g} target: "
                         "YouTube plays it " + ("quiet" if off < 0 else "turned down") + ".",
                         "Re-run the audio master (post/audio.normalise) before publishing.", gate=True))
        elif abs(off) > 1.0:
            out.append(F("sound", "minor", f"Loudness {lufs['lufs']:.1f} LUFS ({off:+.1f} LU from {target:g}).",
                         "Check the master's two-pass loudnorm."))
    else:
        out.append(F("sound", "major", "Loudness could not be measured (no sound, or ffmpeg failed).",
                     "Open the file and listen: it may have no sound track.", gate=True))
    if "true_peak" in lufs:
        if lufs["true_peak"] > -1.0:
            out.append(F("sound", "major", f"True peak {lufs['true_peak']:.1f} dBTP: it can clip on phones.",
                         "Lower the limiter ceiling (audio.PEAK_CEILING_DB) and re-master.", gate=True))
        elif lufs["true_peak"] > tp_max + 0.3:
            out.append(F("sound", "minor", f"True peak {lufs['true_peak']:.1f} dBTP, above the {tp_max:g} aim.",
                         "Check the limiter after loudnorm."))
    if lufs.get("lra", 0) > 11:
        out.append(F("sound", "minor", f"Loudness range {lufs['lra']:.1f} LU: quiet and loud passages far apart.",
                     "Look for a section whose voice level differs from the rest."))
    # Dead air in the mix: nothing at all for 1.5 s or more, outside the sting and the end card.
    dead = [(s, e) for s, e in quiet_runs(mix, floor_db=-50.0, min_s=1.5) if outside(s, skip) and outside(e, skip)]
    m["dead_air"] = [[s, e] for s, e in dead]
    for s, e in dead:
        long_ = e - s >= 4.0
        out.append(F("sound", "major", f"Dead air {e - s:.1f} s: no voice and no music.",
                     "Find the missing chunk or cut the gap.", at=s, gate=long_))
    if voice is None or voice.size == 0:
        m["voice"] = "narration not in the folder: pauses, joins and the music bed were not measured"
        return out, m
    pauses = quiet_runs(voice, floor_db=-40.0, min_s=0.3)
    lens = [e - s for s, e in pauses]
    m["pauses"] = {"count": len(lens), "median_s": round(float(np.median(lens)), 2) if lens else 0.0,
                   "longest_s": round(max(lens), 2) if lens else 0.0}
    voice_end = voice.size / RATE
    for s, e in pauses:
        if e - s > 1.6 and s > 1.0 and e < voice_end - 1.0:
            out.append(F("sound", "minor", f"A {e - s:.1f} s pause in the voice.",
                         "Shorten it unless it is a planned [Pause] before a reveal.", at=to_final(s, sting)))
    fine = quiet_runs(voice, floor_db=-40.0, min_s=0.05) if joins else []
    for j in joins:
        t, gap = float(j.get("at", 0)), float(j.get("gap", 0.25))
        if t <= 0 or t >= voice_end:
            continue
        around = [(s, e) for s, e in fine if s <= t + gap + 0.05 and e >= t - 0.05]
        silent = sum(min(e, t + 3) - max(s, t - 3) for s, e in around)
        before, after = speech_db(voice, t - 3, t), speech_db(voice, t + gap, t + gap + 3)
        where = f"join after chunk {j.get('after', '?')}"
        if silent > 1.4:
            out.append(F("sound", "minor", f"{where}: {silent:.1f} s of silence where two voice chunks meet.",
                         "Trim the chunk's trailing silence (voice.yaml) or lower voicefirst.gap_seconds.",
                         at=to_final(t, sting)))
        elif silent < 0.12:
            out.append(F("sound", "minor", f"{where}: no breath between the chunks ({silent:.2f} s); words may run together.",
                         "Listen; a clipped word needs the chunk voiced again (phase voicelisten first).",
                         at=to_final(t, sting)))
        if before is not None and after is not None and abs(before - after) > 4.0:
            out.append(F("sound", "major" if abs(before - after) > 6 else "minor",
                         f"{where}: the voice jumps {after - before:+.1f} dB from one chunk to the next.",
                         "Level the two chunks (the master's loudnorm does not even out a jump inside the voice).",
                         at=to_final(t, sting)))
    # The music bed: the mix's level inside the voice's pauses against the voice's own level.
    v_level = speech_db(voice, 0, voice_end)
    beds = []
    for s, e in pauses:
        if e - s < 0.6:
            continue
        fs, fe = to_final(s + 0.15, sting), to_final(e - 0.15, sting)
        if not (outside(fs, skip) and outside(fe, skip)):
            continue
        seg = mix[int(fs * RATE): int(fe * RATE)]
        if seg.size:
            beds.append(float(np.mean(frame_db(seg))))
    music = str(a.get("music", "generated")) != "none"
    if v_level is not None and beds:
        bed = float(np.median(beds)) - v_level
        m["music_bed_db"] = round(bed, 1)
        if music and bed > -12:
            out.append(F("sound", "minor", f"The music bed sits only {-bed:.0f} dB under the voice (aim about "
                         f"{abs(float(a.get('music_db', -24))):g} dB): it competes with the words.",
                         "Lower post.audio.music_db or check the ducking."))
        elif music and bed < -45:
            out.append(F("sound", "minor", "No music bed is heard in the voice's pauses.",
                         "Check that the generated bed was mixed in (post.audio.music)."))
    return out, m


# ── picture ──────────────────────────────────────────────────────────────────
def ahash(img: np.ndarray) -> np.ndarray:
    """A 16x9 average hash (bool array): the same picture re-encoded gives (nearly) the same bits."""
    h, w = img.shape
    small = img[: h - h % 9, : w - w % 16].reshape(9, (h - h % 9) // 9, 16, (w - w % 16) // 16).mean(axis=(1, 3))
    return (small > small.mean()).ravel()


SAME_BACKGROUND_S = 10.0     # seconds on one background before it is said (five sampled frames)
CELL_STEP = 8                # grey levels a cell of the 16x9 grid must move to count as changed
CELL_SHARE = 0.5             # at most this share of the cells changed: the background is the same one


def same_background(fr: np.ndarray) -> np.ndarray:
    """For each pair of neighbouring frames: is it the same background (bool array, one shorter than `fr`)?

    A card whose words change moves the cells under the words and leaves the plate; a cut to another picture moves
    nearly all of them. Measured on 7 finished edits (2026-12-20, 73 minutes) against a cut detector: all 66 of its
    stretches over 12 s were found, plus 8 of 10 to 12 s."""
    n = len(fr)
    if n < 2:
        return np.zeros(0, dtype=bool)
    h, w = fr.shape[1:]
    cells = fr[:, : h - h % 9, : w - w % 16].reshape(n, 9, (h - h % 9) // 9, 16, (w - w % 16) // 16).mean(axis=(2, 4))
    changed = (np.abs(np.diff(cells, axis=0)) > CELL_STEP).reshape(n - 1, -1).mean(axis=1)
    return changed <= CELL_SHARE


def picture(fr: np.ndarray, recs: list[dict[str, Any]], skip: list[tuple[float, float]],
            sting: tuple[float, float] | None, every: float = EVERY) -> tuple[list[dict], dict]:
    """Black stretches, a picture standing still, and two shots showing the same picture."""
    from pipeline.post.packaging import to_final
    out: list[dict] = []
    n = len(fr)
    m: dict[str, Any] = {"frames": n, "every_s": every}
    if n == 0:
        return [F("picture", "major", "No frame could be read from the video.", "Open the file: it may be broken.",
                  gate=True)], m
    means = fr.reshape(n, -1).mean(axis=1)

    def runs(flags: np.ndarray) -> list[tuple[int, int]]:
        got, start = [], None
        for i, f in enumerate(list(flags) + [False]):
            if f and start is None:
                start = i
            elif not f and start is not None:
                got.append((start, i))
                start = None
        return got
    for i, j in runs(means < 10):
        a, b = i * every, (j - 1) * every
        if j - i < 2 or not (outside(a, skip) or outside(b, skip)):
            continue
        out.append(F("picture", "major", f"Black picture for about {b - a + every:.0f} s.",
                     "A shot failed to render: find it in shots.json and render it again.", at=a, gate=j - i >= 3))
    diff = np.abs(np.diff(fr.astype(np.int16), axis=0)).reshape(max(n - 1, 0), -1).mean(axis=1) if n > 1 else np.zeros(0)
    for i, j in runs(diff < 1.0):
        # diff[i] compares frame i and i+1: a run i..j-1 is frames i..j standing still
        a, b = i * every, j * every
        if (j - i) * every < 12.5 or means[i] < 10 or not (outside(a, skip) and outside(b, skip)):
            continue
        out.append(F("picture", "minor", f"The picture stands still for about {b - a:.0f} s.",
                     "Cards hold 5 s, then motion: give this stretch a moving shot.", at=a))
    # One background, only what is written on it changes (2026-12-20). A run of cards on one plate, or a photo
    # and a stock shot that both fell back to a name card, reads as one long card: no frame stands still, so the
    # check above passes it. Sampled every 2.5 s, five frames in a row on one background are at least 10 s.
    still = [(f["at"], f["at"] + float(f["problem"].split("about ")[1].split(" s")[0]))
             for f in out if "stands still" in f["problem"]]
    faces = [(to_final(r["start"], sting), to_final(r["end"], sting)) for r in recs if r.get("mode") == "face"]
    same = same_background(fr)
    # the presenter on camera keeps one background on purpose; the sting and the end card are their own pictures.
    # The opening counts: the first second is skipped for black, not for this (the episode this was written for
    # opened with 24 s of cards)
    apart = faces + [w for w in skip if w[0] > 0]
    for k in range(len(same)):
        if same[k] and not outside((k + 0.5) * every, apart):
            same[k] = False
    total = 0.0
    for i, j in runs(same):
        a, b = i * every, j * every
        if b - a < SAME_BACKGROUND_S or means[i] < 10:
            continue
        if any(min(b, y) - max(a, x) >= (b - a) / 2 for x, y in still):
            continue                                # already reported as a picture standing still
        inside = sum(1 for r in recs if a - 0.5 <= to_final(r["start"], sting) < b)
        total += b - a
        out.append(F("picture", "minor", f"One background for about {b - a:.0f} s"
                     + (f": {inside} shots change only what is written on it." if inside > 1 else "."),
                     "Put a different or moving picture inside this stretch: cards on one plate read as one long card.",
                     at=a))
    m["same_background_s"] = round(total, 1)
    # The same picture in two shots (footage and photos only; the house animation is the filler check's job)
    looks = []
    for r in recs:
        if r.get("mode") == "face" or r.get("kind") in CARDS or r.get("seconds", 0) < 2.0:
            continue
        if r.get("kind") == "motion" and "house" in str(r.get("payload", "")):
            continue
        k = int(round(to_final((r["start"] + r["end"]) / 2, sting) / every))
        if 0 <= k < n:
            looks.append((r, ahash(fr[k]), k))
    seen: set[int] = set()
    for x in range(len(looks)):
        r1, h1, k1 = looks[x]
        for y in range(x + 1, len(looks)):
            r2, h2, k2 = looks[y]
            if r2["n"] in seen or r2["n"] - r1["n"] <= 1 or abs(k2 - k1) <= 1:
                continue
            same_file = r1.get("asset") and r1.get("asset") == r2.get("asset")
            if same_file or (int(np.sum(h1 != h2)) <= 6 and means[k1] >= 10):
                seen.add(r2["n"])
                out.append(F("picture", "minor", f"Shot {r2['n']} shows the same picture as shot {r1['n']} "
                             f"({ts(to_final(r1['start'], sting))})" + (f": {r2.get('asset')}" if same_file else "") + ".",
                             "Give the later line its own clip.", at=to_final(r2["start"], sting)))
    return out, m


def card_time(recs: list[dict[str, Any]], sting: tuple[float, float] | None) -> list[dict]:
    """A card on screen too briefly to read: 1.5 s plus a second for every three words (a source card: 2 s)."""
    from pipeline.post.packaging import to_final
    out = []
    for r in recs:
        if r.get("mode") == "face" or r.get("kind") not in CARDS:
            continue
        text = str(r.get("payload") or "")
        words = 0 if r["kind"] == "source" else len(re.findall(r"\S+", text.replace("|", " ")))
        need = 2.0 if r["kind"] == "source" else 1.5 + words / 3.0
        if r.get("seconds", 0) + 0.05 < need:
            out.append(F("picture", "minor", f"Shot {r['n']}, a {r['kind']} card, is on screen {r['seconds']:.1f} s for "
                         f"{words or 'its'} words: about {need:.1f} s is needed to read it.",
                         "Shorten the card's words or let it hold longer.", at=to_final(r["start"], sting)))
    return out


# ── words ────────────────────────────────────────────────────────────────────
def caption_diff(script_words: list[str], caption_words: list[str]) -> tuple[float, list[str]]:
    """How close the captions are to the approved script (0..1), and the first differences in words."""
    from pipeline.post.subtitles import norm_word
    a = [norm_word(w) for w in script_words]
    b = [norm_word(w) for w in caption_words]
    a_keep = [(w, x) for w, x in zip(script_words, a) if x]
    b_keep = [(w, x) for w, x in zip(caption_words, b) if x]
    sm = SequenceMatcher(None, [x for _, x in a_keep], [x for _, x in b_keep], autojunk=False)
    diffs = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            continue
        s = " ".join(w for w, _ in a_keep[i1:i2])
        c = " ".join(w for w, _ in b_keep[j1:j2])
        diffs.append({"replace": f"script «{s}» → captions «{c}»", "delete": f"captions leave out «{s}»",
                      "insert": f"captions add «{c}»"}[op])
    return sm.ratio(), diffs


def pace(sections: list[dict[str, Any]], captions: list[tuple[float, float, str]], end: float) -> list[dict[str, Any]]:
    """Words a minute in each section of the final video (sections from timeline.json, captions on its timeline)."""
    out = []
    for i, s in enumerate(sections):
        a = float(s["start"])
        b = float(sections[i + 1]["start"]) if i + 1 < len(sections) else end
        if b - a < 5:
            continue
        words = sum(len(t.split()) for x, y, t in captions if a <= (x + y) / 2 < b)
        out.append({"title": s.get("title", ""), "start": a, "seconds": round(b - a, 1), "words": words,
                    "wpm": round(words / (b - a) * 60, 1)})
    return out


def pace_findings(rows: list[dict[str, Any]]) -> list[dict]:
    rates = [r["wpm"] for r in rows if r["words"] >= 20]
    if len(rates) < 3:
        return []
    med = float(np.median(rates))
    out = []
    for r in rows:
        if r["words"] < 20 or r["seconds"] < 20:
            continue
        if r["wpm"] < 0.85 * med:
            out.append(F("words", "minor", f"«{r['title']}» drags: {r['wpm']:.0f} words a minute against the episode's "
                         f"{med:.0f} ({r['seconds']:.0f} s).", "Look for long pauses, a slow chunk or a section that "
                         "says one thing twice; cut there.", at=r["start"]))
        elif r["wpm"] > 1.2 * med:
            out.append(F("words", "minor", f"«{r['title']}» is rushed: {r['wpm']:.0f} words a minute against "
                         f"{med:.0f}.", "Give it a [Pause] before its key line, or a slower chunk tempo.", at=r["start"]))
    return out


def F(area: str, severity: str, problem: str, fix: str, at: float | None = None, kind: str = "fix now",
      gate: bool = False, where: str = "") -> dict[str, Any]:
    """One finding of the review (see pipeline/review/x10.py for how they are ranked)."""
    return {"area": area, "severity": severity, "problem": problem, "fix": fix, "at": None if at is None else round(at, 2),
            "kind": kind, "gate": gate, "where": where}
