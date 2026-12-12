#!/usr/bin/env python3
"""Production B-roll made in Blender Cycles (founder 2026-12-12): plan the chunks, encode a chunk, assemble a master.

    python scripts/broll3d.py plan --slugs "a b" --chunk 15 --res 2560x1440 --samples 64 --upscale 3840x2160
    python scripts/broll3d.py segment --frames DIR --start 1 --end 15 --out seg-<slug>-0001-0015.mp4
    python scripts/broll3d.py assemble <slug> --segs DIR --out broll3d/out [--upscale 3840x2160]

Each clip is `broll3d/<slug>/scene.py` (the scene contract, broll3d/README.md): 300 frames, 30 fps, a seamless loop,
rendered in chunks of frames side by side on GitHub runners (.github/workflows/broll-blender.yml) or on a machine
(scripts/broll3d_local.py). A chunk becomes a near-lossless segment (x264 crf 10, yuv420p, 30 fps); the segments of a
clip are joined in frame order, scaled up with lanczos when asked, and encoded once as the master (x264 crf 16 preset
slow, yuv420p, faststart). The assembly checks that the segments cover frames 1..300 exactly once, that the master
lasts 10 s, and how far frame 300 is from frame 1 (the loop seam), and draws an 8-frame contact sheet.

Segments a machine rendered (scripts/broll3d_local.py --upload) wait on the `broll-v3-parts` release, named
seg-<slug>-<start>-<end>-<WxH>-s<samples>.mp4; a run with the same size and samples skips those frames and joins them.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENES = ROOT / "broll3d"
OUT = SCENES / "out"
FRAMES = 300            # 10 s at 30 fps (the scene contract)
FPS = 30
MAX_JOBS = 256          # GitHub's limit on the jobs one matrix makes
MAX_PARALLEL = 20       # the account's concurrent-job limit
PARTS_TAG = "broll-v3-parts"
REPO = os.environ.get("GITHUB_REPOSITORY") or "wisamk-ctrl/ai-youtube-pipeline"
SEG_RE = re.compile(r"^seg-(?P<slug>[a-z0-9][a-z0-9-]*?)-(?P<start>\d{4})-(?P<end>\d{4})(?:-(?P<res>\d+x\d+)-s(?P<samples>\d+))?\.mp4$")


# --- the plan ---------------------------------------------------------------------------------------------------
def scene_slugs(root: Path = SCENES) -> list[str]:
    return sorted(p.parent.name for p in root.glob("*/scene.py"))


def pick_slugs(asked: str, have: list[str]) -> list[str]:
    """`all`, empty, or slugs separated by spaces or commas; an unknown slug stops the run."""
    names = [s for s in re.split(r"[\s,]+", (asked or "").strip()) if s]
    slugs = have if names in ([], ["all"]) else list(dict.fromkeys(names))
    bad = [s for s in slugs if s not in have]
    if bad:
        raise SystemExit(f"no broll3d/<slug>/scene.py for: {', '.join(bad)}")
    if not slugs:
        raise SystemExit("no clips: broll3d/ holds no <slug>/scene.py yet")
    return slugs


def size(text: str, allow_empty: bool = False) -> tuple[int, int] | None:
    """WxH (both even, for yuv420p); empty is None when allowed."""
    text = (text or "").strip().lower()
    if not text and allow_empty:
        return None
    m = re.fullmatch(r"(\d{2,5})x(\d{2,5})", text)
    if not m or int(m[1]) % 2 or int(m[2]) % 2:
        raise SystemExit(f"a size is WxH with even numbers, e.g. 2560x1440, not «{text}»")
    return int(m[1]), int(m[2])


def frames_of(slug: str, root: Path = SCENES) -> int:
    """The clip's length in frames: meta.json's seconds x fps when given, else the contract's 300."""
    meta = root / slug / "meta.json"
    try:
        d = json.loads(meta.read_text(encoding="utf-8"))
        return int(round(float(d["seconds"]) * int(d.get("fps", FPS))))
    except (OSError, ValueError, KeyError, TypeError):
        return FRAMES


def gaps(total: int, covered: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """The frame ranges of 1..total that no segment covers yet."""
    out, at = [], 1
    for s, e in sorted(covered):
        if s > at:
            out.append((at, min(s - 1, total)))
        at = max(at, e + 1)
    if at <= total:
        out.append((at, total))
    return out


def plan(slugs: list[str], chunk: int, frames: dict[str, int] | None = None,
         covered: dict[str, list[tuple[int, int]]] | None = None, max_jobs: int = MAX_JOBS) -> tuple[list[dict], int]:
    """(matrix rows {slug, start, end}, the chunk size used). Frames a machine already rendered are left out. When
    the rows would pass GitHub's 256-job matrix limit the chunk grows until they fit (the summary says so)."""
    if chunk < 1:
        raise SystemExit("chunks (frames per job) must be at least 1")
    frames = frames or {}
    covered = covered or {}
    while True:
        rows = []
        for slug in slugs:
            for a, b in gaps(frames.get(slug, FRAMES), covered.get(slug, [])):
                for s in range(a, b + 1, chunk):
                    rows.append({"slug": slug, "start": s, "end": min(s + chunk - 1, b)})
        if len(rows) <= max_jobs:
            return rows, chunk
        chunk += 1


def parse_parts(names: list[str], res: str, samples: int) -> dict[str, list[tuple[int, int]]]:
    """Machine-rendered segments on the parts release that match this run's size and samples, by clip."""
    out: dict[str, list[tuple[int, int]]] = {}
    for n in names:
        m = SEG_RE.match(n)
        if m and m["res"] == res and int(m["samples"]) == samples:
            out.setdefault(m["slug"], []).append((int(m["start"]), int(m["end"])))
    return out


def release_parts(tag: str = PARTS_TAG, repo: str = REPO) -> list[str]:
    r = subprocess.run(["gh", "api", f"repos/{repo}/releases/tags/{tag}", "-q", "[.assets[].name] | join(\"\\n\")"],
                       capture_output=True, text=True)
    return [x for x in r.stdout.split("\n") if x] if r.returncode == 0 else []


def seg_name(slug: str, start: int, end: int, res: str | None = None, samples: int | None = None) -> str:
    tail = f"-{res}-s{samples}" if res else ""
    return f"seg-{slug}-{start:04d}-{end:04d}{tail}.mp4"


# --- a chunk's segment ------------------------------------------------------------------------------------------
def segment_cmd(frames: Path, start: int, end: int, out: Path) -> list[str]:
    """Near-lossless: x264 crf 10, yuv420p, 30 fps, every chunk starts on a keyframe (it is its own file)."""
    return ["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-start_number", str(start),
            "-i", str(frames / "frame_%04d.png"), "-frames:v", str(end - start + 1),
            "-c:v", "libx264", "-preset", "medium", "-crf", "10", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-an", str(out)]


def segment(frames: Path, start: int, end: int, out: Path) -> Path:
    missing = [n for n in range(start, end + 1) if not (frames / f"frame_{n:04d}.png").exists()]
    if missing:
        raise SystemExit(f"{len(missing)} frames missing in {frames} (first: frame_{missing[0]:04d}.png)")
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(segment_cmd(frames, start, end, out), check=True)
    return out


# --- the master -------------------------------------------------------------------------------------------------
def order(files: list[Path], slug: str, total: int) -> list[Path]:
    """The clip's segments in frame order; they must cover 1..total exactly once."""
    segs = []
    for f in files:
        m = SEG_RE.match(f.name)
        if m and m["slug"] == slug:
            segs.append((int(m["start"]), int(m["end"]), f))
    segs.sort()
    at, problems = 1, []
    for s, e, f in segs:
        if s != at:
            problems.append(f"frames {at}..{s - 1} missing" if s > at else f"{f.name} overlaps frame {s}")
        at = max(at, e + 1)
    if at != total + 1:
        problems.append(f"frames {at}..{total} missing" if at <= total else f"segments run past frame {total}")
    if problems:
        raise SystemExit(f"{slug}: the segments do not make the clip: {'; '.join(problems)}")
    return [f for _, _, f in segs]


def master_cmd(listing: Path, out: Path, upscale: tuple[int, int] | None) -> list[str]:
    vf = [f"scale={upscale[0]}:{upscale[1]}:flags=lanczos"] if upscale else []
    return ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
            *(["-vf", ",".join(vf)] if vf else []),
            "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-movflags", "+faststart", "-an", str(out)]


def probe(mp4: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                        "stream=width,height,nb_read_frames:format=duration", "-of", "json", str(mp4)],
                       capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    s = d["streams"][0]
    return {"width": int(s["width"]), "height": int(s["height"]), "frames": int(s.get("nb_read_frames") or 0),
            "seconds": round(float(d["format"]["duration"]), 2)}


def grab(mp4: Path, picks: list[int], w: int = 480, h: int = 270):
    """Frames by index (0-based), small, as float arrays."""
    import numpy as np
    sel = "+".join(f"eq(n\\,{n})" for n in picks)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mp4), "-vf", f"select={sel},scale={w}:{h}",
                          "-vsync", "0", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3).astype(np.float32)


def seam(mp4: Path, total: int) -> dict:
    """How far the last frame is from the first (mean abs difference, 0-255), against the ordinary step between
    neighbouring frames at both ends. A clean loop's seam is an ordinary step: ratio near 1."""
    a, b, y, z = grab(mp4, [0, 1, total - 2, total - 1])
    step = max(float(abs(b - a).mean()), float(abs(z - y).mean()))
    jump = float(abs(a - z).mean())
    return {"seam": round(jump, 2), "step": round(step, 2), "ratio": round(jump / max(step, 0.25), 2)}


def seam_ok(s: dict) -> bool:
    return s["seam"] < 1.0 or s["ratio"] < 2.5


def sheet(mp4: Path, out: Path, total: int) -> Path:
    """8 frames across the clip, 4x2 at 480x270."""
    every = total // 8
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp4), "-vf",
                    f"select=not(mod(n\\,{every}))*lt(n\\,{every * 8}),scale=480:270,tile=4x2", "-frames:v", "1",
                    "-q:v", "3", str(out)], check=True)
    return out


def assemble(slug: str, segs: Path, out: Path, upscale: tuple[int, int] | None, total: int = FRAMES) -> dict:
    files = order(sorted(segs.rglob("seg-*.mp4")), slug, total)
    out.mkdir(parents=True, exist_ok=True)
    listing = out / f"{slug}.segments.txt"
    listing.write_text("".join(f"file '{f.resolve()}'\n" for f in files), encoding="utf-8")
    mp4 = out / f"{slug}.mp4"
    (out / f"{slug}.sheet.jpg").unlink(missing_ok=True)        # a sheet beside the mp4 means "finished"
    subprocess.run(master_cmd(listing, mp4, upscale), check=True)
    p = probe(mp4)
    check = {"slug": slug, **p, **seam(mp4, total), "segments": len(files)}
    check["seam_ok"] = seam_ok(check)
    check["length_ok"] = p["frames"] == total and abs(p["seconds"] - total / FPS) < 1.5 / FPS
    (out / f"{slug}.check.json").write_text(json.dumps(check, indent=2) + "\n", encoding="utf-8")
    sheet(mp4, out / f"{slug}.sheet.jpg", total)
    return check


# --- the command line -------------------------------------------------------------------------------------------
def cmd_plan(a) -> int:
    slugs = pick_slugs(a.slugs, scene_slugs())
    res = "x".join(map(str, size(a.res)))
    up = size(a.upscale, allow_empty=True)
    if not 1 <= a.samples <= 4096:
        raise SystemExit("samples must be between 1 and 4096")
    covered = parse_parts(release_parts(), res, a.samples) if a.parts else {}
    rows, chunk = plan(slugs, a.chunk, {s: frames_of(s) for s in slugs}, covered)
    parallel = max(1, min(int(a.max_parallel), MAX_PARALLEL))
    print("slugs=" + json.dumps(slugs))
    print("matrix=" + json.dumps({"include": rows}))
    print(f"chunks={len(rows)}")
    print(f"max_parallel={parallel}")
    print(f"res={res}")
    print("upscale=" + ("x".join(map(str, up)) if up else ""))
    note = [f"{len(slugs)} clips, {len(rows)} render jobs of up to {chunk} frames, {parallel} at a time, "
            f"rendered at {res}, {a.samples} samples, master " + ("x".join(map(str, up)) if up else res)]
    if chunk != a.chunk:
        note.append(f"chunks grew from {a.chunk} to {chunk} frames to stay under GitHub's {MAX_JOBS}-job matrix")
    for s, c in covered.items():
        if s in slugs:
            note.append(f"{s}: {sum(e - b + 1 for b, e in c)} frames already rendered on a machine ({PARTS_TAG})")
    print("\n".join(note), file=sys.stderr)
    return 0


def cmd_segment(a) -> int:
    segment(a.frames, a.start, a.end, a.out)
    print(a.out)
    return 0


def cmd_assemble(a) -> int:
    c = assemble(a.slug, a.segs, a.out, size(a.upscale, allow_empty=True), frames_of(a.slug))
    line = (f"{a.slug}: {c['width']}x{c['height']}, {c['frames']} frames, {c['seconds']} s, "
            f"seam {c['seam']} (ordinary step {c['step']}, ratio {c['ratio']})")
    print(line)
    if not c["seam_ok"]:
        print(f"::warning::{a.slug}: the loop seam (frame {frames_of(a.slug)} to frame 1) jumps {c['ratio']}x an ordinary "
              f"frame step; look at the scene's cyclic motion")
    if not c["length_ok"]:
        print(f"::error::{a.slug}: the master has {c['frames']} frames ({c['seconds']} s), not {frames_of(a.slug)}")
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="the render matrix, as GITHUB_OUTPUT lines")
    p.add_argument("--slugs", default="all")
    p.add_argument("--chunk", type=int, default=15)
    p.add_argument("--res", default="2560x1440")
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--upscale", default="3840x2160")
    p.add_argument("--max-parallel", default="12")
    p.add_argument("--no-parts", dest="parts", action="store_false", help=f"ignore segments on {PARTS_TAG}")
    p.set_defaults(fn=cmd_plan)
    p = sub.add_parser("segment", help="encode a chunk's PNG frames as a near-lossless segment")
    p.add_argument("--frames", type=Path, required=True)
    p.add_argument("--start", type=int, required=True)
    p.add_argument("--end", type=int, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.set_defaults(fn=cmd_segment)
    p = sub.add_parser("assemble", help="join a clip's segments into the master, check it, draw its contact sheet")
    p.add_argument("slug")
    p.add_argument("--segs", type=Path, required=True)
    p.add_argument("--out", type=Path, default=OUT)
    p.add_argument("--upscale", default="")
    p.set_defaults(fn=cmd_assemble)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
