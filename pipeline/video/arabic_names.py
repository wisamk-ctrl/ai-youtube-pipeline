"""Arabic names in the English narration, said by the founder's ElevenLabs voice (founder 2026-12-05).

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
GAP = 0.06   # seconds of silence at each seam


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
    return f" |ar:{voice}:{model}:{'|'.join(ar)}" if ar else ""


def _clean(src: Path, dest: Path, run=subprocess.run) -> None:
    """Mono 44.1 kHz WAV with the silence at both ends trimmed, so the seams are tight."""
    trim = "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse"
    run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-af", trim, "-ac", "1", "-ar", "44100", str(dest)],
        check=True)


def splice(pieces: list[tuple[str, str]], work: Path, heygen_fn: Callable[[str], str],
           eleven_fn: Callable[[str], bytes], run=subprocess.run, fetch=requests.get) -> tuple[Path, float]:
    """Voice each piece (HeyGen → audio URL, ElevenLabs → MP3 bytes), join them, return (mp3, seconds)."""
    work.mkdir(parents=True, exist_ok=True)
    wavs = []
    for n, (kind, text) in enumerate(pieces):
        raw = work / f"p{n:02d}.{'mp3' if kind == 'ar' else 'src'}"
        if kind == "ar":
            raw.write_bytes(eleven_fn(text))
        else:
            r = fetch(heygen_fn(text), timeout=300)
            r.raise_for_status()
            raw.write_bytes(r.content)
        wav = work / f"p{n:02d}.wav"
        _clean(raw, wav, run)
        wavs.append(wav)
    gap = work / "gap.wav"
    run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", str(GAP),
         str(gap)], check=True)
    lst = work / "list.txt"
    seq = [w for wav in wavs for w in (wav, gap)][:-1]
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in seq), encoding="utf-8")
    out = work / "joined.mp3"
    run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-b:a", "192k", str(out)],
        check=True)
    secs = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
                     capture_output=True, text=True, check=True).stdout.strip() or 0)
    return out, secs
