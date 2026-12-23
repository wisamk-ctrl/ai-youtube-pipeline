"""Segment render: the final pass in pieces, so a review change re-encodes only the sections it touches.

Founder 2026-11-22 (docs/LESSONS.md): "a review change re-makes only the segment it touches". The final pass
was one encode of the whole episode (12–14 min of a 21–38 min render on GitHub) whatever had changed.

The final cut is made as pieces: the programme cut at its section boundaries (and where the sting goes in),
the sting, and the end card. Each piece is a separate encode that starts on a key frame, so pieces join by
copy. Each piece has a key: a hash of everything that makes its picture (the edited cut's encoded frames over
the span, the captions and labels on the span's own clock, the sting or end-card file, the encoder settings).
`final_pieces.json` beside the final records where each piece sits. The next render of the week finds the
last final in the downloaded week artifact, takes every piece whose key is unchanged from it by copy, wherever
it now falls, and encodes only the rest. The sound is the full new mix, muxed once.

A key misses only in the safe direction: anything that changes the encoded frames of a span (another machine's
encoder, a re-made clip) makes it a new piece, never an old picture over new words."""
from __future__ import annotations

import dataclasses
import hashlib
import json
import logging
import re
import shutil
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)

VERSION = 3            # bump when a piece's picture would change for the same inputs (the graph, the style); 3: figures with a comma, colon or slash (2026-12-23)
MIN_SECONDS = 1.0      # no piece shorter than this; a closer cut is skipped
MANIFEST = "final_pieces.json"


# ── where the pieces fall ───────────────────────────────────────────────────────────────────────────

def spans(cuts: list[float], frames: int, fps: float) -> list[tuple[int, int]]:
    """Frame ranges [first, end) of the programme between the cuts (seconds), each at least MIN_SECONDS."""
    edges = [0]
    gap = MIN_SECONDS * fps
    for t in sorted(cuts):
        k = round(t * fps)
        if k - edges[-1] >= gap and frames - k >= gap:
            edges.append(k)
    edges.append(frames)
    return list(zip(edges, edges[1:]))


_TS = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")


def _secs(h: str, m: str, s: str, frac: str) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(frac) / 10 ** len(frac)


def _fmt(x: float) -> str:
    ms = round(x * 1000)
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _captions(text: str) -> list[tuple[float, float, list[str]]]:
    out = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n").strip()):
        lines = block.split("\n")
        at = next((i for i, ln in enumerate(lines) if _TS.search(ln)), None)
        if at is None:
            continue
        g = _TS.search(lines[at]).groups()
        out.append((_secs(*g[:4]), _secs(*g[4:]), [ln for ln in lines[at + 1:] if ln.strip()]))
    return out


def srt_window(text: str, a: float, b: float) -> str:
    """The captions shown in [a, b), cut to it, on the span's own clock ("" when none)."""
    kept = [(max(s, a) - a, min(e, b) - a, lines) for s, e, lines in _captions(text) if e > a and s < b]
    return "\n".join(f"{i}\n{_fmt(s)} --> {_fmt(e)}\n" + "\n".join(lines) + "\n" for i, (s, e, lines) in enumerate(kept, 1))


def cards_window(cards: list | None, a: float, b: float) -> list:
    """The labels shown in [a, b), cut to it, on the span's own clock (a label is a still: cutting is exact)."""
    out = []
    for c in cards or []:
        s, e = max(c.at, a), min(c.at + c.seconds, b)
        if e - s > 1e-3:
            out.append(dataclasses.replace(c, at=s - a, seconds=e - s))
    return out


# ── what makes a piece ──────────────────────────────────────────────────────────────────────────────

def clip_key(path: Path) -> str:
    """A sting or end card's key: the recipe in `<clip>.recipe` when its maker wrote one (the end card is drawn and
    encoded afresh every run, so its bytes differ although nothing on it changed, 2026-12-08), else its bytes."""
    k = path.with_suffix(".recipe")
    return k.read_text(encoding="utf-8").strip() if k.exists() else _sha(path)


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def piece_key(packets: str, srt: str, cards: list | None, settings: dict) -> str:
    return hashlib.sha256(json.dumps({
        "v": VERSION, "packets": packets, "srt": srt, "settings": settings,
        "cards": [[round(c.at, 3), round(c.seconds, 3), _sha(Path(c.png))] for c in cards or []],
    }, sort_keys=True).encode()).hexdigest()


def packets(video: Path) -> list[tuple[float, bool, str]]:
    """(time, key frame, MD5 of the bytes) of every encoded frame of the first video stream, in file order.
    Reads the bytes without decoding them."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time,flags,data_hash",
                        "-show_data_hash", "MD5", "-of", "json", str(video)], capture_output=True, text=True, check=True)
    return [(float(p.get("pts_time", "nan")), "K" in p.get("flags", ""), p["data_hash"])
            for p in json.loads(r.stdout).get("packets", [])]


def span_digest(pk: list[tuple[float, bool, str]], a: float, b: float) -> str:
    """The encoded frames that decode [a, b): from the last key frame at or before a to the first at or after b."""
    eps = 1e-4
    start = max((i for i, (t, key, _) in enumerate(pk) if key and t <= a + eps), default=0)
    end = next((i for i in range(start + 1, len(pk)) if pk[i][1] and pk[i][0] >= b - eps), len(pk))
    return hashlib.sha256("".join(h for _, _, h in pk[start:end]).encode()).hexdigest()


# ── making and joining pieces ───────────────────────────────────────────────────────────────────────

def _run(*args: str) -> None:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def _count(video: Path) -> tuple[int, bool]:
    """(encoded frames, first is a key frame)."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=flags", "-of", "csv=p=0",
                        str(video)], capture_output=True, text=True, check=True)
    flags = [ln for ln in r.stdout.splitlines() if ln.strip()]
    return len(flags), bool(flags) and "K" in flags[0]


def _to_ts(src: Path, dest: Path) -> Path:
    """Pieces join as MPEG-TS: each carries its own stream headers, so pieces from two encodes still join."""
    _run("-i", str(src), "-map", "0:v", "-c", "copy", "-bsf:v", "h264_mp4toannexb", "-f", "mpegts", str(dest))
    src.unlink(missing_ok=True)
    return dest


def _take(prev: Path, start: int, frames: int, fps: float, dest: Path) -> bool:
    """Copy a piece out of the last final: it starts on a key frame, so a seek a quarter frame past it lands there."""
    try:
        _run("-ss", f"{(start + 0.25) / fps:.6f}", "-i", str(prev), "-map", "0:v", "-c", "copy", "-frames:v", str(frames),
             "-bsf:v", "h264_mp4toannexb", "-f", "mpegts", str(dest))
        n, key = _count(dest)
        if n == frames and key:
            return True
        log.warning("Segment render: a kept piece came out as %d frames (key frame first: %s), not %d; encoding it", n, key, frames)
    except subprocess.CalledProcessError as e:
        log.warning("Segment render: could not copy a kept piece (%s); encoding it", e)
    dest.unlink(missing_ok=True)
    return False


def _clip_piece(src: Path, dest: Path, big: Path | None, w: int, h: int, fps: str, preset: str, crf: int,
                master: tuple[Path, int, str] | None) -> None:
    """The sting or the end card at the cut's size and rate, picture only, both outputs in one pass."""
    from pipeline.post.subtitles import master_encoder, video_encoder
    fit = f"[0:v]scale={w}:{h},fps={fps},format=yuv420p,setsar=1"
    if not master:
        _run("-i", str(src), "-filter_complex", fit + "[o]", "-map", "[o]", *video_encoder(preset, crf), str(dest))
        return
    _run("-i", str(src), "-filter_complex", f"{fit},split=2[o1][o2];[o2]scale=-2:{master[1]}:flags=lanczos[o4k]",
         "-map", "[o1]", *video_encoder(preset, crf), str(dest), "-map", "[o4k]", *master_encoder(master[2]), str(big))


def _sound(programme: Path, seconds: float, tail: Path | None, tail_seconds: float, dest: Path) -> Path:
    """The final soundtrack: the programme's sound fitted to its picture, then the end card's."""
    fmt = "aformat=sample_rates=48000:channel_layouts=stereo,apad"
    if tail:
        graph = (f"[0:a]{fmt},atrim=end={seconds:.6f}[p];[1:a]{fmt},atrim=end={tail_seconds:.6f}[t];"
                 "[p][t]concat=n=2:v=0:a=1[o]")
        _run("-i", str(programme), "-i", str(tail), "-filter_complex", graph, "-map", "[o]",
             "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(dest))
    else:
        _run("-i", str(programme), "-map", "0:a", "-af", f"{fmt},atrim=end={seconds:.6f}",
             "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(dest))
    return dest


def _join(parts: list[tuple[Path, int]], fps: float, sound: Path, dest: Path) -> None:
    lst = dest.with_suffix(".pieces.txt")
    lst.write_text("".join(f"file '{p.resolve()}'\nduration {n / fps:.6f}\n" for p, n in parts), encoding="utf-8")
    _run("-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(sound), "-map", "0:v", "-map", "1:a",
         "-c", "copy", "-movflags", "+faststart", str(dest))
    lst.unlink(missing_ok=True)


def _previous(out: Path, main: Path, big: Path | None) -> dict[str, tuple[str, int, int]]:
    """key -> (file role, first frame, frames) from the last final of this week, its files moved aside."""
    try:
        m = json.loads((out / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    finally:   # read once: a render that fails from here leaves no record pointing at another file
        (out / MANIFEST).unlink(missing_ok=True)
    if m.get("version") != VERSION or not main.exists() or (big and not big.exists()) \
            or m.get("main") != main.name or m.get("master") != (big.name if big else None):
        return {}
    main.rename(main.with_suffix(".prev.mp4"))
    if big:
        big.rename(big.with_suffix(".prev.mp4"))
    return {p["key"]: (p["kind"], p["start"], p["frames"]) for p in m.get("pieces", [])}


def render(base: Path, srt: Path, dest: Path, *, cuts: list[float], audio: Path | None = None,
           insert: tuple[float, Path] | None = None, tail: Path | None = None,
           master: tuple[Path, int, str] | None = None, preset: str = "veryfast", crf: int = 16,
           cards: list | None = None, font_size: int = 54) -> dict:
    """The final cut (and the upload master) as pieces; returns {"final", "encoded", "reused"}.

    Same picture and sound as subtitles.burn_in with the same arguments, except that each piece's encode starts
    afresh at its boundary. `cuts` are programme times (the section starts) where a piece may end."""
    from pipeline.post.subtitles import _font, _geometry, burn_in
    from pipeline.timing import TIMER
    out = dest.parent
    rate, w, h = _geometry(base)
    num, _, den = rate.partition("/")
    fps = float(num) / float(den or 1)
    big = master[0] if master else None
    settings = {"w": w, "h": h, "rate": rate, "preset": preset, "crf": crf, "font": _font(), "font_size": font_size,
                "master": [master[1], master[2]] if master else None}
    with TIMER.detail("final pass: piece keys"):
        pk = packets(base)
        frames = len(pk)
        at = min(frames, max(0, round(insert[0] * fps))) if insert else frames
        # the sting's place is always a boundary; the section cuts fall either side of it
        programme = [s for s in spans([c for c in cuts if c * fps < at], at, fps) if at] + \
            [(k + at, m + at) for k, m in spans([c - at / fps for c in cuts if c * fps > at], frames - at, fps) if frames > at]
        caption_text = srt.read_text(encoding="utf-8") if srt and srt.exists() else ""
        plan = []      # (kind, key, how to make it)
        for k, m in programme:
            if insert and k == at:
                plan.append(("sting", piece_key(clip_key(insert[1]), "", None, {**settings, "kind": "sting"}), ("clip", insert[1])))
            a, b = k / fps, m / fps
            win_srt, win_cards = srt_window(caption_text, a, b), cards_window(cards, a, b)
            plan.append(("programme", piece_key(span_digest(pk, a, b), win_srt, win_cards, settings),
                         ("span", (k, m), win_srt, win_cards)))
        if insert and at == frames:       # a sting after the last frame
            plan.append(("sting", piece_key(clip_key(insert[1]), "", None, {**settings, "kind": "sting"}), ("clip", insert[1])))
        if tail:
            plan.append(("tail", piece_key(clip_key(tail), "", None, {**settings, "kind": "tail"}), ("clip", tail)))

    kept = _previous(out, dest, big)
    work = out / "pieces"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    made: list[dict] = []
    parts: list[tuple[Path, int]] = []
    big_parts: list[tuple[Path, int]] = []
    encoded = reused = 0
    try:
        for i, (kind, key, how) in enumerate(plan):
            ts, big_ts = work / f"{i:03d}.ts", work / f"{i:03d}.big.ts"
            n = 0
            if key in kept:
                _, start, n = kept[key]
                with TIMER.detail("final pass: kept pieces (copy)"):
                    ok = _take(dest.with_suffix(".prev.mp4"), start, n, fps, ts) and \
                        (not big or _take(big.with_suffix(".prev.mp4"), start, n, fps, big_ts))
                if ok:
                    reused += 1
                else:
                    n = 0
            if not n:
                with TIMER.detail("final pass: changed pieces (encode)"):
                    piece, piece_big = work / f"{i:03d}.mp4", work / f"{i:03d}.big.mp4"
                    pm = (piece_big, master[1], master[2]) if master else None
                    if how[0] == "span":
                        (k, m), win_srt, win_cards = how[1], how[2], how[3]
                        s = work / f"{i:03d}.srt"
                        s.write_text(win_srt, encoding="utf-8")
                        burn_in(base, s, piece, font_size=font_size, master=pm, preset=preset, crf=crf,
                                cards=win_cards or None, span=(k, m, fps))
                        want = m - k
                    else:
                        _clip_piece(how[1], piece, piece_big if master else None, w, h, rate, preset, crf, master)
                        want = None
                    n, key_first = _count(piece)
                    if (want is not None and n != want) or not key_first:
                        raise RuntimeError(f"piece {i} ({kind}) came out as {n} frames, expected {want}")
                    _to_ts(piece, ts)
                    if master:
                        _to_ts(piece_big, big_ts)
                encoded += 1
            made.append({"kind": kind, "key": key, "start": sum(p[1] for p in parts), "frames": n})
            parts.append((ts, n))
            if master:
                big_parts.append((big_ts, n))
        for f in (dest, big):          # the last final is no longer needed: free the disk before the join
            if f:
                f.with_suffix(".prev.mp4").unlink(missing_ok=True)
        with TIMER.detail("final pass: join pieces and sound"):
            prog_seconds = sum(n for (kind, *_), (_, n) in zip(plan, parts) if kind != "tail") / fps
            tail_seconds = parts[-1][1] / fps if tail else 0.0
            sound = _sound(audio or base, prog_seconds, tail, tail_seconds, work / "sound.m4a")
            _join(parts, fps, sound, dest)
            if master:
                _join(big_parts, fps, sound, big)
    finally:
        for f in (dest, big):
            if f:
                f.with_suffix(".prev.mp4").unlink(missing_ok=True)
        shutil.rmtree(work, ignore_errors=True)
    (out / MANIFEST).write_text(json.dumps({"version": VERSION, "main": dest.name, "master": big.name if big else None,
                                            "settings": settings, "reused": reused, "encoded": encoded,
                                            "pieces": made}, indent=1), encoding="utf-8")
    log.info("Segment render: %d of %d pieces kept from the last final, %d encoded", reused, len(plan), encoded)
    return {"final": dest, "encoded": encoded, "reused": reused}
