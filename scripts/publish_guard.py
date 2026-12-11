"""One episode, one upload: a publish run refuses when the week is already on YouTube from another render.

    python scripts/publish_guard.py <week>          exit 0: go ahead · 1: refused (already published) · 2: cannot tell

Why (founder 2026-12-11): the 4K final can now be made on the founder's Mac (scripts/render_local.py, published from
the draft release final4k-<week>) or on GitHub (the final4k chain), the backup. Whichever publishes second must not
upload the episode again. Every publish queues the upload in data/releases.json (scripts/release.py add, saved to
main by weekly.yml); this reads that file from main as it is NOW (a queued run's checkout is older than the run that
went before it), and refuses when the week has a live upload that this run's own folder does not already carry (its
youtube.json or the reviewed youtube_video_id: then run_publish does not upload again, it only finishes announcing).

PUBLISH_AGAIN=1 (weekly.yml publish_again) is the founder's deliberate second upload and is never refused."""
from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GONE = {"deleted", "removed", "private_again"}


def live_uploads(entries: list[dict], week: str) -> list[dict]:
    """The week's uploads in the release queue that still stand (exactly this week: W50 is not W50-en)."""
    return [e for e in entries if isinstance(e, dict) and e.get("week") == week
            and str(e.get("status", "")).lower() not in GONE and e.get("video_id")]


def own_video_ids(week_dir: Path) -> set[str]:
    """The upload this run's folder already records: publishing it again uploads nothing new."""
    ids = set()
    yt = week_dir / "youtube.json"
    if yt.exists():
        try:
            ids.add(str(json.loads(yt.read_text(encoding="utf-8")).get("video_id") or ""))
        except ValueError:
            pass
    plan = week_dir / "plan.json"
    if plan.exists():
        try:
            ids.add(str(json.loads(plan.read_text(encoding="utf-8")).get("youtube_video_id") or ""))
        except ValueError:
            pass
    return {i for i in ids if i}


def verdict(entries: list[dict], week: str, own: set[str], again: bool) -> tuple[bool, str]:
    """(may this run publish, why)."""
    live = live_uploads(entries, week)
    if not live:
        return True, f"{week} has no upload yet"
    if again:
        return True, f"{week} was uploaded before ({', '.join(e['video_id'] for e in live)}); publish_again asked for a new upload"
    if own & {e["video_id"] for e in live}:
        return True, f"{week} is already uploaded as {', '.join(sorted(own))}: this run only finishes what is left"
    where = "; ".join(f"https://youtu.be/{e['video_id']} (queued {e.get('release_at', '?')}, {e.get('status', '?')})"
                      for e in live)
    return False, (f"Refusing to publish {week} again: it is already uploaded ({where}), from another render (the Mac's "
                   f"or GitHub's). One episode is published once. To upload a corrected episode on purpose, run "
                   f"publish with publish_again; the earlier video stays as it is.")


def main_releases(repo: str, run=subprocess.run) -> list[dict]:
    """data/releases.json as it is on main now (the REST contents API); raises when GitHub cannot be asked."""
    res = run(["gh", "api", f"repos/{repo}/contents/data/releases.json?ref=main", "--jq", ".content"],
              capture_output=True, text=True)
    if res.returncode != 0:
        if "Not Found" in (res.stderr or ""):
            return []
        raise RuntimeError((res.stderr or "").strip()[:300] or "gh api failed")
    return json.loads(base64.b64decode(res.stdout.strip() or "W10=").decode("utf-8") or "[]")


def main(week: str) -> int:
    repo = os.environ.get("GITHUB_REPOSITORY", "wisamk-ctrl/ai-youtube-pipeline")
    try:
        entries = main_releases(repo)
    except (RuntimeError, ValueError) as exc:
        print(f"::error::publish_guard: data/releases.json could not be read from main ({exc}); not publishing on a "
              "guess. Run publish again in a few minutes.")
        return 2
    ok, why = verdict(entries, week, own_video_ids(ROOT / "output" / week), bool(os.environ.get("PUBLISH_AGAIN")))
    print(why if ok else f"::error::{why}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
