"""Short-form posting from GitHub Actions (pipeline/publish/social.py).

    python scripts/social.py plan <week>        queue the week's clips; assets go to release social-<week>
    python scripts/social.py post [--id ID] [--report]
                                                read how posts Buffer was still sending ended, then post every
                                                approved, due entry (cron); --report says on the "Breaking Shorts"
                                                issue what happened to each breaking Short this run touched
    python scripts/social.py approve <week>     approve a week's entries
    python scripts/social.py status             print the queue

The queue is data/social_queue.json (committed by the workflow).
"""

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.config import load_settings  # noqa: E402
from pipeline.language import apply_language  # noqa: E402
from pipeline.publish import social  # noqa: E402

QUEUE = ROOT / "data" / "social_queue.json"


def gh(*args: str) -> str:
    r = subprocess.run(["gh", *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args[:3])}: {r.stderr.strip()[-400:]}")
    return r.stdout


def repo() -> str:
    return os.environ["GITHUB_REPOSITORY"]


def cover_jpeg(art: Path, jpg: Path) -> str | None:
    """A JPEG copy of a cover (Instagram takes nothing else). None when it was made, else why not. A machine
    with no ffmpeg is a reason like any other: the posting job has none, and on 2026-12-02 and 2026-12-03 that
    stopped two breaking Shorts from being posted at all (runs 46959530982 and 47014370813)."""
    try:
        made = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(art), "-q:v", "2", str(jpg)],
                              capture_output=True, text=True)
    except OSError as exc:
        return f"ffmpeg could not be run ({exc})"
    if made.returncode == 0 and jpg.exists():
        return None
    return made.stderr.strip()[-200:] or "ffmpeg made no file"


def plan(week: str, replan: bool = False) -> None:
    out = ROOT / "output" / week
    cfg = apply_language(load_settings(), week)
    queue = social.load_queue(QUEUE)
    if replan:   # rebuilt clips: drop the week's entries that have not gone out anywhere yet
        keep = [e for e in queue if e["week"] != week
                or any(r.get("status") in ("posted", "unconfirmed") for r in e["posts"].values())]
        print(f"replan: dropped {len(queue) - len(keep)} unposted entries of {week}")
        queue[:] = keep
    tag = f"social-{week}"
    base = f"https://github.com/{repo()}/releases/download/{tag}"
    new = social.plan_week(out, cfg, queue, lambda name: f"{base}/{name}")
    if not new:
        print("nothing new to queue")
        return
    files = []
    meta = json.loads((out / "shorts" / "shorts.json").read_text(encoding="utf-8"))
    for n, sh in enumerate(meta, 1):
        src, dst = out / "shorts" / sh["file"], out / "shorts" / f"{week}-short-{n:02d}.mp4"
        dst.write_bytes(src.read_bytes())
        files.append(str(dst))
        entry = next((e for e in new if e["id"] == f"{week}#{n}"), None)
        if entry and entry.get("cover"):                # the cover YouTube shows for the Short
            art = out / "shorts" / entry["cover"]
            art.write_bytes((out / "shorts" / sh["cover"]).read_bytes())
            files.append(str(art))
            jpg = out / "shorts" / entry["cover_jpg"]   # Instagram takes a JPEG only
            kept = (out / "shorts" / sh["cover"]).with_suffix(".jpg")    # made in the render, which has ffmpeg
            if kept.is_file() and kept.stat().st_size > 0:
                jpg.write_bytes(kept.read_bytes())
                why = None
            else:
                why = cover_jpeg(art, jpg)
            if why is None:
                files.append(str(jpg))
            else:                                       # no JPEG: say so and queue the Short without one
                print(f"cover JPEG not made for {entry['id']}: {why}")
                entry.pop("cover_jpg", None), entry.pop("cover_jpg_url", None)
    try:
        gh("release", "view", tag, "--repo", repo())
    except RuntimeError:
        gh("release", "create", tag, "--repo", repo(), "--title", f"Social clips {week}",
           "--notes", "Vertical clips for Shorts / Reels / TikTok (public URLs Instagram fetches from).", "--prerelease")
    gh("release", "upload", tag, *files, "--repo", repo(), "--clobber")
    social.save_queue(QUEUE, queue)
    for e in new:
        print(f"queued {e['id']} due {e['due']} approved={e['approved']} → {', '.join(e['posts'])}: {e['title']}")


REPORTED = ROOT / "output" / "reported.txt"   # the weeks this run has reported on the issue, one per line


def listing(e: dict) -> str:
    """One line per platform of an entry, as the issue comment shows it (same form as breaking-post.yml)."""
    return "\n".join(f"- {p}: {r.get('status')} {r.get('url', '')} {r.get('error', '')[:200]}"
                     + (f"\n\n{r['note']}\n" if r.get("note") else "") for p, r in e["posts"].items())


def report(queue: list[dict], lines: list[str], tell=None) -> list[str]:
    """Tell the founder, on the "Breaking Shorts" issue, about every breaking Short this run sent, tried, or read
    the state of at Buffer. 2026-12-11: a run posts every approved Short it finds, not only the one it was started
    for (the run started for a Short may have been cancelled in the queue), so the report follows what was done,
    not what was asked. Returns the weeks reported; a report that fails is said in the log and never stops the
    run, the queue is saved first."""
    if tell is None:
        from scripts import breaking_issue
        tell = breaking_issue.main
    touched = {x.split()[1] for x in lines if x.startswith(("✅", "❌", "⚠️", "⏳", "🔁")) and len(x.split()) > 1}
    said = []
    for e in queue:
        if e["id"] not in touched or not (ROOT / "reviewed" / e["week"] / "breaking.yaml").exists():
            continue
        bad = any(r.get("status") == "failed" or (r.get("status") == "skipped" and r.get("error"))
                  or (r.get("status") == "unconfirmed" and not social.lookup_due(r, datetime.now(timezone.utc)))
                  for r in e["posts"].values())
        try:
            tell("failed" if bad else "posted", e["week"], listing(e))
            said.append(e["week"])
        except Exception as exc:  # noqa: BLE001
            print(f"report not written for {e['week']}: {exc}")
    REPORTED.parent.mkdir(parents=True, exist_ok=True)
    REPORTED.write_text("".join(f"{w}\n" for w in said), encoding="utf-8")
    return said


def post(only: str | None, tell: bool = False) -> int:
    cfg = load_settings()
    queue = social.load_queue(QUEUE)
    work = ROOT / "output" / "social"
    work.mkdir(parents=True, exist_ok=True)

    def fetch(e):
        dest = work / e["file"]
        if not dest.exists():
            tag = f"social-{e['week']}"
            gh("release", "download", tag, "--repo", repo(), "--pattern", e["file"], "--dir", str(work), "--clobber")
        for name in (e.get("cover"), e.get("cover_jpg")):
            if name and not (work / name).exists():
                try:      # a missing cover must not hold back the Short
                    gh("release", "download", f"social-{e['week']}", "--repo", repo(), "--pattern", name,
                       "--dir", str(work), "--clobber")
                except RuntimeError as exc:
                    print(f"cover not fetched for {e['id']}: {exc}")
        return dest
    # First how the posts Buffer was still sending ended: one it reports as failed is sent again just below.
    lines = social.confirm_pending(queue, social.checkers(), cfg)
    social.save_queue(QUEUE, queue)
    lines += social.post_due(queue, cfg, fetch, social.posters(cfg), only=only)
    social.save_queue(QUEUE, queue)
    print("\n".join(lines) or "nothing due")
    if tell:
        report(queue, lines)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary and lines:
        Path(summary).write_text("## Social posts\n\n" + "\n".join(f"- {x}" for x in lines) + "\n", encoding="utf-8")
    # ⏳ (Buffer has the post and is still sending it) is not a failure: the next run reads how it ended.
    return 1 if any(x.startswith(("❌", "⚠️")) for x in lines) else 0


def merge(ours: str) -> None:
    """Lay this run's posting results (a saved copy of the queue) over the queue now on disk."""
    mine = json.loads(Path(ours).read_text(encoding="utf-8"))
    social.save_queue(QUEUE, social.merge_posts(social.load_queue(QUEUE), mine))
    print(f"merged posting results from {ours}")


def approve(week: str) -> None:
    queue = social.load_queue(QUEUE)
    n = 0
    for e in queue:
        if e["week"] == week and not e["approved"]:
            e["approved"] = True
            n += 1
    social.save_queue(QUEUE, queue)
    print(f"approved {n} entries of {week}")


def status() -> None:
    for e in social.load_queue(QUEUE):
        posts = ", ".join(f"{p}:{r.get('status')}" for p, r in e["posts"].items())
        print(f"{e['id']}  due {e['due']}  {'approved' if e['approved'] else 'WAITING FOR APPROVAL'}  {posts}  {e['title'][:60]}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["plan", "replan", "post", "approve", "status", "merge"])
    ap.add_argument("week", nargs="?")
    ap.add_argument("--id")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    if a.action in ("plan", "replan", "approve", "merge") and not a.week:
        sys.exit("week required" if a.action != "merge" else "path to this run's queue copy required")
    if a.action == "merge":
        merge(a.week)
        sys.exit(0)
    if a.action in ("plan", "replan"):
        plan(a.week, a.action == "replan")
    elif a.action == "post":
        sys.exit(post(a.id, a.report))
    elif a.action == "approve":
        approve(a.week)
    else:
        status()
