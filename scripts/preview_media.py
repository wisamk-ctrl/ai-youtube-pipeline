"""Preview media (the episode MP4, the Shorts, the voice checks) as assets of one rolling GitHub release.

Until 2026-12-11 every preview was a commit on the `previews` branch; a 30-90 MB video ten times a day made the repo
7.4 GB (GitHub warns at 5 GB), because the branch's size cap bounded its tree, not its history. Release assets are
not part of the repository, so the videos, Shorts and voice reads now go to the release `preview-media` and only
the small files (text, JSON, pictures) stay on the branch, where the session reads them with `git show`.

An asset is named after its path in the preview, with `/` as `.`:
    2026-W49-en.mp4                  -> 2026-W49-en.mp4
    2026-W49-en-files/short_01.mp4   -> 2026-W49-en-files.short_01.mp4
so a link is https://github.com/<repo>/releases/download/preview-media/<name>, and a new preview of the same week
replaces the asset under the same link. The tag is not `previews`: a tag of that name would shadow the branch in
`git fetch origin previews` (tags resolve before branches).

The oldest assets (by upload time) are deleted while the release holds more than PREVIEW_MEDIA_CAP_GB (default 20)
or more than PREVIEW_MEDIA_MAX_ASSETS (default 900; GitHub allows 1000 per release); never the ones just uploaded.

    python scripts/preview_media.py push <preview-out folder>   uploads its media, prunes, removes them from the folder
    python scripts/preview_media.py url <path in the preview>   the asset's public link
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

TAG = "preview-media"
MEDIA = (".mp4", ".mp3", ".m4a", ".wav")
CAP_GB = float(os.environ.get("PREVIEW_MEDIA_CAP_GB") or 20)
MAX_ASSETS = int(os.environ.get("PREVIEW_MEDIA_MAX_ASSETS") or 900)


def repo() -> str:
    return os.environ.get("GITHUB_REPOSITORY") or "wisamk-ctrl/ai-youtube-pipeline"


def asset_name(rel: str) -> str:
    """The asset's name for a path in the preview folder."""
    return rel.strip("/").replace("/", ".")


def url(rel: str, repository: str | None = None) -> str:
    """The public link of a preview file that lives on the release (video, Short, voice read)."""
    return f"https://github.com/{repository or repo()}/releases/download/{TAG}/{asset_name(rel)}"


def media_files(out: Path) -> list[str]:
    """The paths (relative to `out`) of the files that go to the release, sorted."""
    return sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file() and p.suffix.lower() in MEDIA)


def prune_plan(assets: list[dict[str, Any]], keep: set[str], cap_bytes: int, max_assets: int) -> list[dict[str, Any]]:
    """The assets to delete, oldest upload first, until the rest fit both bounds. `keep` is never deleted."""
    total, count = sum(int(a.get("size") or 0) for a in assets), len(assets)
    out = []
    for a in sorted(assets, key=lambda a: (str(a.get("updated_at") or a.get("created_at") or ""), a["name"])):
        if total <= cap_bytes and count <= max_assets:
            break
        if a["name"] in keep:
            continue
        out.append(a)
        total, count = total - int(a.get("size") or 0), count - 1
    return out


def _gh(args: list[str], run: Callable[..., Any] = subprocess.run, check: bool = True) -> str:
    r = run(["gh", *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args[:3])}: {(r.stderr or r.stdout or '').strip()[:300]}")
    return r.stdout if r.returncode == 0 else ""


def release_id(run: Callable[..., Any] = subprocess.run) -> int:
    """The id of the `preview-media` release, made (a prerelease) when missing. Two previews at once may both try
    to make it: the loser reads the winner's."""
    for _ in range(3):
        got = _gh(["api", f"repos/{repo()}/releases/tags/{TAG}"], run, check=False)
        if got:
            return int(json.loads(got)["id"])
        made = _gh(["api", "-X", "POST", f"repos/{repo()}/releases", "-f", f"tag_name={TAG}", "-f", f"name={TAG}",
                    "-F", "prerelease=true", "-f",
                    "body=Watchable previews (videos, Shorts, voice reads): scripts/preview_media.py. "
                    "Rolling: the oldest assets are deleted past the size cap."], run, check=False)
        if made:
            return int(json.loads(made)["id"])
    raise RuntimeError(f"could not read or make the release {TAG}")


def assets(rid: int, run: Callable[..., Any] = subprocess.run) -> list[dict[str, Any]]:
    got = _gh(["api", "--paginate", f"repos/{repo()}/releases/{rid}/assets?per_page=100",
               "--jq", ".[] | {id, name, size, updated_at, created_at}"], run)
    return [json.loads(line) for line in got.splitlines() if line.strip()]


def push(out: Path, run: Callable[..., Any] = subprocess.run) -> list[str]:
    """Uploads the media under `out` to the release (replacing a same-named asset), removes them from `out`,
    prunes the oldest assets, and returns the paths moved (relative to `out`)."""
    rels = media_files(out)
    if not rels:
        print("No preview media to upload")
        return []
    rid = release_id(run)
    with tempfile.TemporaryDirectory() as tmp:
        staged = []
        for rel in rels:   # the asset takes the file's name, so each is staged under its asset name
            dst = Path(tmp) / asset_name(rel)
            shutil.copyfile(out / rel, dst)
            staged.append(str(dst))
        _gh(["release", "upload", TAG, "--repo", repo(), "--clobber", *staged], run)
    for rel in rels:
        (out / rel).unlink()
        print(f"Preview media: {url(rel)}")
    keep = {asset_name(r) for r in rels}
    for a in prune_plan(assets(rid, run), keep, int(CAP_GB * 1e9), MAX_ASSETS):
        print(f"preview-media over the cap: deleting {a['name']} ({int(a.get('size') or 0) / 1e6:.0f} MB, {a.get('updated_at')})")
        _gh(["api", "-X", "DELETE", f"repos/{repo()}/releases/assets/{a['id']}"], run, check=False)
    return rels


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "push":
        for rel in push(Path(argv[1])):
            print(f"MOVED {rel}")
        return 0
    if len(argv) == 2 and argv[0] == "url":
        print(url(argv[1]))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
