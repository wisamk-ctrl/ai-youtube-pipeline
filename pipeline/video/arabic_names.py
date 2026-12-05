"""Arabic names in the English narration, said by the founder's ElevenLabs voice (founder 2026-12-05; the switch
softened the same day: the name is read inside its English context and cut out, levelled and faded).

HeyGen voices the English as before. A chunk that holds a listed name is voiced in pieces: HeyGen for the English
around the name, ElevenLabs (the trained "Wissam – AI This Week" voice, model eleven_v4) for the name in Arabic
script. The pieces are trimmed of edge silence, joined with a short gap, published on the week's voice-<week>
release and used as that chunk's audio. Without an ElevenLabs key the chunk is voiced whole by HeyGen, with the
pronunciation file as before."""
from __future__ import annotations

import logging
import re
import subprocess
from pathlib import Path
from typing import Any, Callable

import requests

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
GAP = 0.04   # seconds of silence at each seam (founder 2026-12-05: soften the switch)


def table(path: Path | None = None) -> dict[str, str]:
    import yaml
    path = path or ROOT / "config" / "arabic_names.yaml"
    if not path.exists():
        return {}
    return {str(k): str(v) for k, v in (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).items()}


def split(text: str, names: dict[str, str]) -> list[tuple[str, str]]:
    """[(kind, text)] with kind "en" (HeyGen) or "ar" (the Arabic script for a listed name), longest names first,
    whole words only. A text with no listed name is one "en" piece."""
    if not names:
        return [("en", text)]
    terms = sorted(names, key=len, reverse=True)
    rx = re.compile(r"(?<![\w-])(" + "|".join(re.escape(t) for t in terms) + r")(?![\w-])", re.I)
    lookup = {t.lower(): v for t, v in names.items()}
    out: list[tuple[str, str]] = []
    at = 0
    for m in rx.finditer(text):
        if text[at:m.start()].strip():
            out.append(("en", text[at:m.start()].strip()))
        out.append(("ar", lookup[m.group(1).lower()]))
        at = m.end()
    if text[at:].strip():
        out.append(("en", text[at:].strip()))
    return out or [("en", text)]


def signature(pieces: list[tuple[str, str]], voice: str, model: str) -> str:
    """What the Arabic pieces add to a chunk's cache key: a new name, voice or model voices the chunk again."""
    ar = [t for k, t in pieces if k == "ar"]
    return f" |ar2:{voice}:{model}:{'|'.join(ar)}" if ar else ""   # ar2: names read in context, levelled (2026-12-05)


CONTEXT_WORDS = 4   # English words read with a name on each side, so the name has its sentence's flow
TARGET_DB = -20.0   # every piece is brought to this mean loudness before joining
FADE = 0.015        # seconds of fade at each edge of every piece


def context(pieces: list[tuple[str, str]], n: int, words: int = CONTEXT_WORDS) -> tuple[str, str]:
    """The English just before and after the name at pieces[n] (up to `words` words each side)."""
    before = pieces[n - 1][1].split()[-words:] if n > 0 and pieces[n - 1][0] == "en" else []
    after = pieces[n + 1][1].split()[:words] if n + 1 < len(pieces) and pieces[n + 1][0] == "en" else []
    return " ".join(before), " ".join(after)


def name_span(words: list[dict[str, Any]], before: str, name: str) -> tuple[float, float] | None:
    """Where the name sits in an ElevenLabs read of "<before> <name> <after>": (start, end) seconds from its word
    timings, or None when the timings do not line up with the text (then the whole clip is used)."""
    i, k = len(before.split()), len(name.split())
    if len(words) < i + k:
        return None
    return float(words[i]["start"]), float(words[i + k - 1]["end"])


def _run(cmd: list[str], run=subprocess.run, **kw):
    return run(cmd, check=True, **kw)


def _secs(path: Path, run=subprocess.run) -> float:
    """A file's length in seconds (0 when ffprobe cannot tell)."""
    for entry in ("format=duration", "stream=duration"):
        out = run(["ffprobe", "-v", "error", "-show_entries", entry, "-of", "csv=p=0", str(path)],
                  capture_output=True, text=True).stdout.strip().splitlines()
        try:
            return float(out[0])
        except (IndexError, ValueError):
            continue
    return 0.0


def _mean_db(path: Path, run=subprocess.run) -> float | None:
    out = run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
              capture_output=True, text=True)
    m = re.search(r"mean_volume:\s*(-?[\d.]+) dB", out.stderr or "")
    return float(m.group(1)) if m else None


def _clean(src: Path, dest: Path, run=subprocess.run, span: tuple[float, float] | None = None) -> None:
    """Mono 44.1 kHz WAV, cut to `span` if given, silence trimmed at both ends, levelled to TARGET_DB and faded in
    and out, so the seams are tight and no piece is louder than its neighbours."""
    trim = ("silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
            "silenceremove=start_periods=1:start_threshold=-45dB,areverse")
    cut = ["-ss", f"{max(0.0, span[0] - 0.03):.3f}", "-to", f"{span[1] + 0.05:.3f}"] if span else []
    raw = dest.with_suffix(".raw.wav")
    _run(["ffmpeg", "-loglevel", "error", "-y", *cut, "-i", str(src), "-af", trim, "-ac", "1", "-ar", "44100",
          str(raw)], run)
    if _secs(raw, run) <= 0:   # all of it read as silence: keep the piece untrimmed rather than lose it
        _run(["ffmpeg", "-loglevel", "error", "-y", *cut, "-i", str(src), "-ac", "1", "-ar", "44100", str(raw)], run)
    db = _mean_db(raw, run)
    gain = 0.0 if db is None else max(-12.0, min(12.0, TARGET_DB - db))
    secs = _secs(raw, run)
    fade = min(FADE, secs / 4) if secs else FADE
    af = (f"volume={gain:.2f}dB,afade=t=in:d={fade:.3f},"
          f"afade=t=out:st={max(0.0, secs - fade):.3f}:d={fade:.3f}")
    _run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(raw), "-af", af, str(dest)], run)


def splice(pieces: list[tuple[str, str]], work: Path, heygen_fn: Callable[[str], str],
           eleven_fn: Callable[[str], tuple[bytes, list[dict[str, Any]]]], run=subprocess.run,
           fetch=requests.get) -> tuple[Path, float]:
    """Voice each piece (HeyGen → audio URL; ElevenLabs reads the name with a few English words on each side and
    only the name is cut out), level and fade them, join them, return (mp3, seconds)."""
    work.mkdir(parents=True, exist_ok=True)
    wavs = []
    for n, (kind, text) in enumerate(pieces):
        raw = work / f"p{n:02d}.{'mp3' if kind == 'ar' else 'src'}"
        span = None
        if kind == "ar":
            before, after = context(pieces, n)
            mp3, words = eleven_fn(" ".join(x for x in (before, text, after) if x))
            raw.write_bytes(mp3)
            span = name_span(words, before, text) if (before or after) else None
        else:
            r = fetch(heygen_fn(text), timeout=300)
            r.raise_for_status()
            raw.write_bytes(r.content)
        wav = work / f"p{n:02d}.wav"
        _clean(raw, wav, run, span)
        wavs.append(wav)
    gap = work / "gap.wav"
    _run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", str(GAP),
          str(gap)], run)
    lst = work / "list.txt"
    seq = [w for wav in wavs for w in (wav, gap)][:-1]
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in seq), encoding="utf-8")
    out = work / "joined.mp3"
    _run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-b:a", "192k",
          str(out)], run)
    return out, _secs(out, run)
