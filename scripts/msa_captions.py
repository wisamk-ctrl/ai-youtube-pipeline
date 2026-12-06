"""Arabic captions in Modern Standard Arabic (founder 2026-12-06: "the transcription needs to be in classical Arabic").

The voice stays Ammani; only the written words change. reviewed/<week>/captions_msa.txt holds one MSA line for each
spoken line of reviewed/<week>/script.md, in order. The video's current Arabic caption track (made from the script)
gives the timing: its cues are grouped back into the script's lines by their text, and each line's MSA wording takes
that line's time, cut into cues of about two lines on screen.

    python scripts/msa_captions.py <week> <video id>          replaces the video's Arabic track
    python scripts/msa_captions.py <week> <video id> --dry    prints the new SRT only"""
from __future__ import annotations

import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))   # `python scripts/msa_captions.py` must find the pipeline package
MAX_CHARS = 42


def _norm(text: str) -> str:
    text = re.sub(r"\([^)]*\)|\{[^}]*\}", "", text)          # (Claude) in captions, {Claude} in the script
    text = re.sub(r"[ً-ْٰ]", "", text)          # vowel marks
    return re.sub(r"[^\w]", "", text)


def spoken_lines(script: str) -> list[str]:
    return [ln.strip() for ln in script.splitlines() if ln.strip() and not ln.startswith("[")]


def parse_srt(text: str) -> list[tuple[float, float, str]]:
    def sec(t: str) -> float:
        h, m, r = t.split(":")
        s, ms = r.replace(".", ",").split(",")
        return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.strip().splitlines()
        i = next((k for k, ln in enumerate(lines) if "-->" in ln), None)
        if i is None:
            continue
        a, b = [x.strip() for x in lines[i].split("-->")]
        out.append((sec(a), sec(b.split()[0]), " ".join(lines[i + 1:]).strip()))
    return out


def group(cues: list[tuple[float, float, str]], lines: list[str]) -> list[tuple[float, float]]:
    """(start, end) of each script line. The cues and the lines spell the same text, so each line is a range of
    characters; its times are read off the cues at those characters (linear inside a cue)."""
    marks, pos = [], 0
    for a, b, t in cues:
        n = len(_norm(t))
        marks.append((pos, pos + n, a, b))
        pos += n
    total = pos or 1

    def at(c: float) -> float:
        for lo, hi, a, b in marks:
            if c <= hi:
                return a + (b - a) * ((c - lo) / (hi - lo) if hi > lo else 0)
        return marks[-1][3] if marks else 0.0

    sizes = [len(_norm(ln)) for ln in lines]
    scale = total / (sum(sizes) or 1)       # tolerate small differences between the script and the cues
    spans, c = [], 0.0
    for n in sizes:
        spans.append((at(c), at(c + n * scale)))
        c += n * scale
    return spans


def split_text(text: str, limit: int = MAX_CHARS) -> list[str]:
    words, out, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > limit:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return out + ([cur] if cur else [])


def ts(x: float) -> str:
    ms = int(round(x * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def build(srt_text: str, script: str, msa: list[str]) -> str:
    lines = spoken_lines(script)
    if len(lines) != len(msa):
        raise SystemExit(f"captions_msa.txt has {len(msa)} lines; the script speaks {len(lines)}")
    spans = group(parse_srt(srt_text), lines)
    out, n = [], 0
    for (a, b), text in zip(spans, msa):
        parts = split_text(text)
        total = sum(len(p) for p in parts) or 1
        t = a
        for p in parts:
            d = (b - a) * len(p) / total
            n += 1
            out.append(f"{n}\n{ts(t)} --> {ts(t + d)}\n{p}\n")
            t += d
    return "\n".join(out)


def main(week: str, video_id: str, dry: bool = False) -> int:
    from googleapiclient.http import MediaIoBaseUpload

    from pipeline.google_auth import client
    script = (ROOT / "reviewed" / week / "script.md").read_text(encoding="utf-8")
    msa = [x.strip() for x in (ROOT / "reviewed" / week / "captions_msa.txt").read_text(encoding="utf-8").splitlines()
           if x.strip()]
    yt = client("youtube")
    tracks = yt.captions().list(part="snippet", videoId=video_id).execute().get("items", [])
    ar = [t for t in tracks if t["snippet"]["language"] == "ar" and t["snippet"].get("trackKind") != "asr"]
    if not ar:
        raise SystemExit(f"no Arabic caption track on {video_id} to take the timing from")
    srt = yt.captions().download(id=ar[0]["id"], tfmt="srt").execute()
    new = build(srt.decode("utf-8") if isinstance(srt, bytes) else srt, script, msa)
    if dry:
        print(new)
        return 0
    for t in ar:
        yt.captions().delete(id=t["id"]).execute()
    body = {"snippet": {"videoId": video_id, "language": "ar", "name": "العربية", "isDraft": False}}
    media = MediaIoBaseUpload(io.BytesIO(new.encode("utf-8")), mimetype="application/octet-stream", resumable=False)
    res = yt.captions().insert(part="snippet", body=body, media_body=media).execute()
    print(f"MSA caption track {res.get('id')} on {video_id}: {new.count(' --> ')} cues (replaced {len(ar)})")
    return 0


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    sys.exit(main(a[0], a[1], "--dry" in sys.argv))
