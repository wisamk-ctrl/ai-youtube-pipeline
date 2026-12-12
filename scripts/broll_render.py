#!/usr/bin/env python3
"""Render one B-roll clip of our library (broll/<slug>/clip.html) with nothing but Chromium and ffmpeg.

    python scripts/broll_render.py <slug | path/to/clip.html> [out.mp4] [--uhd] [--preview] [--seconds 12] [--fps 30]

A slug means broll/<slug>/clip.html, written to broll/out/<slug>.mp4 (broll/out/ is git-ignored: masters live on
the broll-v1 / broll-v2 releases, never in git). Install the clip's npm packages first (`npm ci` in its folder,
then `npm run build --if-present`): the page loads them from its own node_modules by relative path.

The page must define   window.draw(t, T)   : draw the frame for time t (seconds, 0 <= t < T) and return nothing
(or a Promise). It must be a pure function of t: no Date.now(), no requestAnimationFrame clock, no Math.random()
without a fixed seed. For a seamless loop, draw(0) must equal draw(T).
Optional: window.ready (a Promise) is awaited once before the first frame (fonts, data, shaders).

  --preview : 480x270, 10 fps, fast: for checking motion before the full render.
  --uhd     : 3840x2160 master. The page is laid out at 1920x1080 and drawn at devicePixelRatio 2, so every canvas
              must size its backing store by window.devicePixelRatio (2D: canvas.width = 1920*dpr, ctx.scale(dpr,dpr);
              WebGL/three.js: renderer.setPixelRatio(dpr) or gl.viewport at the scaled size). A canvas fixed at 1920
              wide comes out blurry: check a full-size frame.
Writes beside the mp4: <name>.sheet.jpg (8 frames across the clip; written last, so a sheet means the master is
finished) and prints a loop score (mean abs difference between frame 0 and the frame at t=T; under 1.0 is a clean
loop).

Chromium: CHROMIUM_PATH when set, else the one Playwright installed (`python -m playwright install chromium`).
At most BROLL_SLOTS renders (default 2) run at once on one machine (a lock in BROLL_LOCK_DIR, default the temp
folder); a third waits its turn. On GitHub Actions each clip is its own job (.github/workflows/broll-render.yml).
Copied from the tool the first 20 clips were made with (2026-12-12), paths made repo-relative.
"""
import argparse
import fcntl
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BROLL = ROOT / "broll"
GL_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist",
           "--disable-web-security", "--allow-file-access-from-files"]


def locks() -> list[Path]:
    folder = Path(os.environ.get("BROLL_LOCK_DIR") or tempfile.gettempdir())
    folder.mkdir(parents=True, exist_ok=True)
    return [folder / f"broll-render.{i}.lock" for i in range(max(1, int(os.environ.get("BROLL_SLOTS", "2"))))]


def slot():
    paths = locks()
    while True:
        for p in paths:
            f = open(p, "w")
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return f
            except BlockingIOError:
                f.close()
        time.sleep(3)


def resolve(target: str, out: str | None) -> tuple[Path, Path]:
    """`<slug>` or a path to an HTML page → (page, mp4)."""
    page = Path(target)
    if not page.suffix and (BROLL / target / "clip.html").exists():
        page = BROLL / target / "clip.html"
    if not page.exists():
        sys.exit(f"{target}: no such page (give a slug from broll/ or a path to clip.html)")
    slug = page.parent.name
    return page, Path(out) if out else BROLL / "out" / f"{slug}.mp4"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("target", help="a slug (broll/<slug>/clip.html) or a path to the page")
    ap.add_argument("out", nargs="?", help="the mp4 (default broll/out/<slug>.mp4)")
    ap.add_argument("--seconds", type=float, default=12.0)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--uhd", action="store_true", help="3840x2160: the page keeps its 1920x1080 layout and is drawn at device pixel ratio 2")
    a = ap.parse_args()
    page_path, out = resolve(a.target, a.out)
    w, h = (int(x) for x in a.size.split("x"))
    fps, scale = a.fps, 1.0
    if a.preview:
        fps, scale = 10, 0.25
    if a.uhd:
        scale = 2.0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".sheet.jpg").unlink(missing_ok=True)     # a sheet beside the mp4 means "finished"
    n = int(round(a.seconds * fps))
    from playwright.sync_api import sync_playwright
    lock = slot()
    t0 = time.time()
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None, args=GL_ARGS)
        page = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=scale)
        # A heavy 4K frame on software WebGL can take longer than Playwright's 30 s default (data-residency-gates,
        # 2026-12-12): no time limit per frame; the job's own timeout still bounds the run.
        page.set_default_timeout(0)
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.goto(page_path.resolve().as_uri(), wait_until="load")
        page.evaluate("async () => { if (window.ready) await window.ready; if (document.fonts) await document.fonts.ready; }")
        if not page.evaluate("typeof window.draw === 'function'"):
            sys.exit("the page does not define window.draw(t, T)")
        ow, oh = int(w * scale) // 2 * 2, int(h * scale) // 2 * 2
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg",
                               "-i", "-", "-vf", f"scale={ow}:{oh}:flags=lanczos", "-c:v", "libx264", "-preset",
                               "veryfast" if a.preview else ("medium" if a.uhd else "slow"),
                               "-crf", "24" if a.preview else ("16" if a.uhd else "15"),
                               "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(out)], stdin=subprocess.PIPE)
        first = last = None
        sheet = []
        for i in range(n + 1):                     # one extra frame (t = T) only to score the loop
            t = i / fps
            page.evaluate("async ([t, T]) => { await window.draw(t, T); }", [t, a.seconds])
            shot = page.screenshot(type="jpeg", quality=97)
            if i == 0:
                first = shot
            if i == n:
                last = shot
                break
            ff.stdin.write(shot)
            if i % max(1, n // 8) == 0 and len(sheet) < 8:
                sheet.append(shot)
        ff.stdin.close()
        if ff.wait() != 0:
            sys.exit("ffmpeg failed")
        b.close()
    lock.close()
    from PIL import Image, ImageChops, ImageStat
    import io
    A, B = (Image.open(io.BytesIO(x)).convert("RGB").resize((480, 270)) for x in (first, last))
    loop = sum(ImageStat.Stat(ImageChops.difference(A, B)).mean) / 3
    ims = [Image.open(io.BytesIO(x)).convert("RGB").resize((480, 270)) for x in sheet]
    sh = Image.new("RGB", (480 * 4, 270 * 2))
    for k, im in enumerate(ims):
        sh.paste(im, ((k % 4) * 480, (k // 4) * 270))
    sh.save(out.with_suffix(".sheet.jpg"), quality=88)
    print(f"{out}  {n} frames  {time.time() - t0:.0f}s  loop score {loop:.2f}  ({out.stat().st_size / 1e6:.1f} MB)")
    if errs:
        print("page errors:", *errs[:8], sep="\n  ")


if __name__ == "__main__":
    main()
