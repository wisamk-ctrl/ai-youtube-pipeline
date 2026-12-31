"""Quality check of a finished Short before the founder sees it (founder 2026-11-19).

    python scripts/short_check.py <short.mp4> [<short.srt>]   → a Markdown report; exit 0 always

Checks: the file opens, is upright (9:16), has a sound track and no black picture (2026-12-31: a frozen, a black, a
soundless, a sideways and an unreadable file all passed, because a value that could not be read was no fault);
length (15 to 180 s), loudness (−16 to −12 LUFS) and true peak (≤ −1 dBTP), dead air (> 1.2 s of
silence before the end card), a frozen picture (> 11 s, the card limit), and captions: a word alone on
screen ("Face", 2026-11-18) and a caption held longer than 7 s."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

END_CARD = 5.0     # the closing card and outro: silence and stillness there are by design
MIN_LENGTH = 15.0  # the shortest span a Short is cut from is 20 s (post.shorts.min_seconds)
CARD_HOLD = 11.0   # a card may stand still this long


def _ffmpeg(path: Path, af: str = "", vf: str = "") -> str:
    args = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path)]
    args += ["-af", af] if af else ["-an"]
    args += ["-vf", vf] if vf else ["-vn"]
    return subprocess.run(args + ["-f", "null", "-"], capture_output=True, text=True).stderr


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    try:
        return float(out or 0)
    except ValueError:      # "N/A": no length in the file
        return 0.0


def streams(path: Path) -> tuple[tuple[int, int] | None, bool]:
    """((width, height) of the picture or None, whether there is a sound track)."""
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height", "-of", "json", str(path)],
                         capture_output=True, text=True).stdout
    try:
        found = json.loads(out or "{}").get("streams") or []
    except ValueError:
        found = []
    pic = next((x for x in found if x.get("codec_type") == "video" and x.get("width") and x.get("height")), None)
    return ((pic["width"], pic["height"]) if pic else None), any(x.get("codec_type") == "audio" for x in found)


def freezes(log: str, end: float) -> list[tuple[float, float]]:
    """(start, length) of each still picture. ffmpeg reports a freeze only when it ends, so one that lasts to the end
    of the file has a start and no length: it is counted up to `end`."""
    out = []
    for m in re.finditer(r"freeze_start: ([\d.]+)(?:(?!freeze_start)[\s\S])*", log):
        st, dur = float(m.group(1)), re.search(r"freeze_duration: ([\d.]+)", m.group(0))
        out.append((st, float(dur.group(1)) if dur else end - st))
    return out


def _ts(t: str) -> float:
    h, m, s = t.replace(",", ".").split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def caption_faults(srt_text: str) -> list[str]:
    bad = []
    for block in re.split(r"\n\s*\n", srt_text.strip()):
        lines = block.strip().splitlines()
        m = next((re.match(r"(\S+) --> (\S+)", ln) for ln in lines if "-->" in ln), None)
        if not m:
            continue
        text = " ".join(ln for ln in lines[lines.index(m.string) + 1:]).strip()
        a, b = _ts(m.group(1)), _ts(m.group(2))
        words = text.split()
        if len(words) == 1 and not text.endswith(("?", "!", "؟")):
            bad.append(f"a word alone on screen at {a:.1f} s: “{text}”")
        if b - a > 7.0:
            bad.append(f"a caption held {b - a:.1f} s at {a:.1f} s: “{text[:40]}”")
    return bad


def check(video: Path, srt: Path | None = None) -> tuple[list[str], list[str]]:
    """(faults, facts)."""
    faults, facts = [], []
    d = duration(video)
    size, sound = streams(video)
    if d <= 0 or size is None:
        return ["the file cannot be read as a video"], ["no length"]
    facts.append(f"length {d:.1f} s")
    if d < MIN_LENGTH:
        faults.append(f"only {d:.1f} s long: the render was cut short")
    if abs(size[0] / size[1] - 9 / 16) > 0.01:
        faults.append(f"not upright: {size[0]}×{size[1]} (a Short is 9:16)")
    if not sound:
        faults.append("no sound track")
    if d > 180:
        faults.append(f"longer than 3 minutes ({d:.0f} s): YouTube will not treat it as a Short")
    loud = _ffmpeg(video, af="ebur128=peak=true")
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", loud)
    if sound and not i:
        faults.append("the loudness could not be measured")
    pk = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", loud)
    if i:
        lufs = float(i[-1])
        facts.append(f"loudness {lufs:.1f} LUFS")
        if not -16.0 <= lufs <= -12.0:
            faults.append(f"loudness {lufs:.1f} LUFS (aim −14)")
    if pk:
        peak = float(pk[-1])
        facts.append(f"peak {peak:.1f} dB")
        if peak > -1.0:
            faults.append(f"true peak {peak:.1f} dB (could clip on phones)")
    for st, en in re.findall(r"silence_start: (-?[\d.]+)[\s\S]*?silence_end: ([\d.]+)",
                             _ffmpeg(video, af="silencedetect=n=-40dB:d=1.2")):
        if float(st) < d - END_CARD:
            faults.append(f"dead air {float(en) - float(st):.1f} s at {float(st):.1f} s")
    for st, dur in freezes(_ffmpeg(video, vf=f"freezedetect=n=0.003:d={CARD_HOLD:g}"), d):
        # Up to the end card, which is still by design; a file that never moves is a fault however short it is.
        if min(st + dur, d - END_CARD) - st > CARD_HOLD or (st < 0.5 and st + dur > d - 0.5):
            faults.append(f"picture frozen {dur:.1f} s at {st:.1f} s")
    for st, dur in re.findall(r"black_start:([\d.]+) black_end:[\d.]+ black_duration:([\d.]+)",
                              _ffmpeg(video, vf="blackdetect=d=2:pic_th=0.98")):
        faults.append(f"black picture {float(dur):.1f} s at {float(st):.1f} s")
    if srt and srt.exists():
        faults += caption_faults(srt.read_text(encoding="utf-8"))
    return faults, facts


def report(video: Path, srt: Path | None = None) -> str:
    faults, facts = check(video, srt)
    head = "✅ **Automatic check passed**" if not faults else f"⚠️ **Automatic check: {len(faults)} to look at**"
    return "\n".join([f"{head} ({', '.join(facts)})", *[f"- {f}" for f in faults]])


if __name__ == "__main__":
    v = Path(sys.argv[1])
    print(report(v, Path(sys.argv[2]) if len(sys.argv) > 2 else v.with_suffix(".srt")))
