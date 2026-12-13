#!/usr/bin/env python3
"""Render one chunk of a Blender B-roll clip on this machine and encode it as the workflow's segment.

    python scripts/broll3d_local.py <slug> --start 286 --end 300 [--res 2560x1440] [--samples 64] [--upload]

Runs `broll3d/<slug>/scene.py --out <frames> --start S --end E --res R --samples N` through the machine's shared
render lock (BROLL3D_LOCK, default /home/user/broll3d/cycles.lock: one Cycles render at a time, a waiting render is
normal), then encodes the PNGs exactly as a GitHub render job does (x264 crf 10, yuv420p, 30 fps) into
broll3d/out/parts/seg-<slug>-<start>-<end>-<WxH>-s<samples>.mp4. The PNG frames are deleted once encoded
(--keep-frames keeps them).

--upload puts the segment on the `broll-v3-parts` release (made when missing). A broll-blender run started later with
the same res and samples skips those frames and joins this segment into the master. A GitHub runner (4 vCPU) and the
4-core machine here are about equally fast, so a machine adds roughly one runner's worth: give it the last chunks of a
clip, upload them, then start the workflow for the rest.
"""
from __future__ import annotations

import argparse
import fcntl
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import broll3d  # noqa: E402

LOCK = Path(os.environ.get("BROLL3D_LOCK", "/home/user/broll3d/cycles.lock"))
PARTS_TITLE = "B-roll v3: segments rendered on a machine"
PARTS_NOTES = ("Chunks of Blender B-roll clips rendered outside GitHub (scripts/broll3d_local.py --upload). "
               "broll-blender.yml joins them into the masters on broll-v3. Working files, not masters.")


def render_cmd(scene: Path, frames: Path, start: int, end: int, res: str, samples: int) -> list[str]:
    return [sys.executable, str(scene), "--out", str(frames), "--start", str(start), "--end", str(end),
            "--res", res, "--samples", str(samples)]


def locked_run(cmd: list[str], lock: Path = LOCK) -> None:
    """Run cmd while holding the shared Cycles lock (the same file `flock` uses), waiting for it if needed."""
    lock.parent.mkdir(parents=True, exist_ok=True)
    with open(lock, "a") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print(f"waiting for the render lock {lock} (another render is running)", flush=True)
            fcntl.flock(fh, fcntl.LOCK_EX)
        subprocess.run(cmd, check=True)


def upload(seg: Path, repo: str = broll3d.REPO) -> None:
    if subprocess.run(["gh", "release", "view", broll3d.PARTS_TAG, "-R", repo], capture_output=True).returncode:
        subprocess.run(["gh", "release", "create", broll3d.PARTS_TAG, "-R", repo, "--title", PARTS_TITLE,
                        "--notes", PARTS_NOTES, "--prerelease"], check=True)
    subprocess.run(["gh", "release", "upload", broll3d.PARTS_TAG, str(seg), "-R", repo, "--clobber"], check=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("slug")
    ap.add_argument("--start", type=int, required=True, help="first frame, 1-based")
    ap.add_argument("--end", type=int, required=True, help="last frame, inclusive")
    ap.add_argument("--res", default="2560x1440")
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--scenes", type=Path, default=broll3d.SCENES, help="the folder of <slug>/scene.py")
    ap.add_argument("--out", type=Path, default=broll3d.OUT / "parts")
    ap.add_argument("--keep-frames", action="store_true")
    ap.add_argument("--upload", action="store_true", help=f"put the segment on the {broll3d.PARTS_TAG} release")
    a = ap.parse_args(argv)
    scene = a.scenes / a.slug / "scene.py"
    if not scene.exists():
        ap.error(f"no {scene}")
    total = broll3d.frames_of(a.slug, a.scenes)
    if not 1 <= a.start <= a.end <= total:
        ap.error(f"frames run 1..{total}; --start {a.start} --end {a.end} is outside")
    res = "x".join(map(str, broll3d.size(a.res)))
    frames = a.out / f"frames-{a.slug}-{a.start:04d}"
    seg = a.out / broll3d.seg_name(a.slug, a.start, a.end, res, a.samples)
    t0 = time.time()
    locked_run(render_cmd(scene, frames, a.start, a.end, res, a.samples))
    took = time.time() - t0
    broll3d.segment(frames, a.start, a.end, seg)
    if not a.keep_frames:
        shutil.rmtree(frames, ignore_errors=True)
    n = a.end - a.start + 1
    print(f"{seg}  {n} frames  {took:.0f}s ({took / n:.1f} s a frame, waiting for the lock included)")
    if a.upload:
        upload(seg)
        print(f"on the {broll3d.PARTS_TAG} release: a broll-blender run at {res}, {a.samples} samples skips these frames")
    return 0


if __name__ == "__main__":
    sys.exit(main())
