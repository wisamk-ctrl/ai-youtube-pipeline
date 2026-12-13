"""One-off: move the preview media still on the `previews` branch to the `preview-media` release and drop the
branch's history (2026-12-13).

Since 2026-12-11 new previews put their media on the release (scripts/preview_media.py), but the branch still held
every older video, Short and voice read, and its history held every version ever pushed. This, run from a checkout
of `previews`:
  1. uploads each .mp4/.mp3/.m4a/.wav outside lab/ to the release under the same asset name preview_media uses,
     skipping a name the release already holds (a newer preview of that week put it there);
  2. makes ONE commit with no parent of the current tree minus those files (lab/, text and pictures stay);
  3. pushes it with --force-with-lease against the head it read, so a preview pushed meanwhile is never lost.

    python scripts/previews_cleanup.py <checkout of previews> [--apply]   without --apply it only lists
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import preview_media as pm  # noqa: E402


def to_move(root: Path) -> list[str]:
    """The media paths (relative to the checkout) that leave the branch: every media file outside lab/ and .git/."""
    return [r for r in pm.media_files(root) if not r.startswith(("lab/", ".git/"))]


def plan(rels: list[str], on_release: set[str]) -> tuple[list[str], list[str]]:
    """(to upload, already on the release), by asset name."""
    up = [r for r in rels if pm.asset_name(r) not in on_release]
    return up, [r for r in rels if r not in up]


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout.strip()


def main(argv: list[str]) -> int:
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    root, apply = Path(argv[0]).resolve(), "--apply" in argv
    head = _git(root, "rev-parse", "HEAD")
    rels = to_move(root)
    rid = pm.release_id()
    up, there = plan(rels, {a["name"] for a in pm.assets(rid)})
    size = sum((root / r).stat().st_size for r in rels)
    for r in up:
        print(f"UPLOAD {r} -> {pm.asset_name(r)} ({(root / r).stat().st_size / 1e6:.1f} MB)")
    for r in there:
        print(f"ON RELEASE ALREADY {r}")
    print(f"{len(rels)} media files ({size / 1e9:.2f} GB) leave the branch: {len(up)} to upload, {len(there)} already "
          f"on the release. Branch head read: {head}")
    if not apply:
        print("Dry run: nothing uploaded, committed or pushed.")
        return 0
    for i in range(0, len(up), 20):   # in batches, so one failure names a small set
        batch = up[i:i + 20]
        staged = []
        for r in batch:
            dst = root.parent / "_stage" / pm.asset_name(r)
            dst.parent.mkdir(exist_ok=True)
            shutil.copyfile(root / r, dst)
            staged.append(str(dst))
        pm._gh(["release", "upload", pm.TAG, "--repo", pm.repo(), *staged])
        for s in staged:
            Path(s).unlink()
    names = {a["name"] for a in pm.assets(rid)}
    missing = [r for r in rels if pm.asset_name(r) not in names]
    if missing:
        print(f"Not on the release after the upload, so the branch is left as it was: {missing[:10]}")
        return 1
    _git(root, "rm", "-q", "--cached", *rels)
    tree = _git(root, "write-tree")
    commit = _git(root, "commit-tree", tree, "-m",
                  "Previews: media moved to the preview-media release; history dropped (scripts/previews_cleanup.py)")
    _git(root, "push", f"--force-with-lease=previews:{head}", "origin", f"{commit}:refs/heads/previews")
    print(f"Pushed {commit} (no parent) over {head}: {len(rels)} media files moved, tree {tree}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
