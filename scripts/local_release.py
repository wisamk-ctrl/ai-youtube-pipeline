"""The finished local render on its way to GitHub, and back for the publish run (founder 2026-12-11).

The founder's Mac renders the 4K final (scripts/render_local.py) and puts it on a DRAFT release `final4k-<week>`:
a draft is seen only by people with write access to the repository, so the episode is not public before its slot
(the voice-<week> releases are public; this one must not be). GitHub refuses a release file of 2 GiB or more, so the
video is cut into parts of PART_BYTES and joined again on the other side, every part and the whole checked by SHA-256
against the manifest `local_final.json`, which is uploaded last (a release without it is an unfinished upload).

    python scripts/local_release.py fetch <tag> <week>     weekly.yml publish with local_video: parts → output/<week>/

Everything goes through GitHub's REST API (api.github.com, uploads.github.com) with the token of `gh` (GH_TOKEN on a
runner, `gh auth token` on the Mac); no GraphQL."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tarfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
API = "https://api.github.com"
PART_BYTES = 1_900 * 1024 * 1024      # GitHub's limit is 2 GiB a file
MANIFEST = "local_final.json"
VIDEO = "final_subtitled.mp4"
TARBALL = "week-files.tar.gz"
# Made again by any render and large: never sent with the week's files.
HEAVY_DIRS = {"card_cache", "eleven", "heygen", "faces", "size_test", "audio", "visuals", "segments", "endcard",
              "repair", "arabic_names", "pieces", "listen", "own"}
HEAVY_FILES = {VIDEO, "talking_head.mp4", "talking_head.repaired.mp4", "edited.mp4", "with_cards.mp4",
               "linkedin_episode.mp4", "final_audio.wav"}


def tag_for(week: str) -> str:
    return f"final4k-{week}"


# ── Files ────────────────────────────────────────────────────────────────────
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def week_files(week_dir: Path) -> list[Path]:
    """What the publish run needs from the week's folder besides the video (plan, sources, captions, thumbnail,
    chapters, Shorts, credits, the stock and photo records), relative to it."""
    out = []
    for p in sorted(week_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(week_dir)
        if rel.parts[0] in HEAVY_DIRS or rel.name in HEAVY_FILES or p.suffix in (".wav", ".part"):
            continue
        if rel.name.startswith("final_") and rel.name.endswith("p.mp4"):
            continue
        out.append(rel)
    return out


def make_tarball(week_dir: Path, dest: Path) -> Path:
    with tarfile.open(dest, "w:gz") as tar:
        for rel in week_files(week_dir):
            tar.add(week_dir / rel, arcname=str(rel))
    return dest


def split(path: Path, work: Path, part_bytes: int = PART_BYTES) -> list[dict[str, Any]]:
    """`path` cut into parts named <name>.partNNN in `work`: [{name, size, sha256}] in order."""
    work.mkdir(parents=True, exist_ok=True)
    parts, n = [], 0
    with open(path, "rb") as src:
        while True:
            name = f"{path.name}.part{n:03d}"
            dest = work / name
            h, size = hashlib.sha256(), 0
            with open(dest, "wb") as out:
                while size < part_bytes:
                    block = src.read(min(1 << 20, part_bytes - size))
                    if not block:
                        break
                    out.write(block)
                    h.update(block)
                    size += len(block)
            if size == 0:
                dest.unlink()
                break
            parts.append({"name": name, "size": size, "sha256": h.hexdigest()})
            n += 1
    return parts


def join(parts: list[dict[str, Any]], work: Path, dest: Path, whole_sha: str) -> Path:
    """The parts in `work` joined into `dest`, each part and the whole checked; raises on any mismatch."""
    h = hashlib.sha256()
    tmp = dest.with_name(dest.name + ".joining")
    with open(tmp, "wb") as out:
        for p in parts:
            f = work / p["name"]
            if f.stat().st_size != p["size"] or sha256(f) != p["sha256"]:
                raise ValueError(f"{p['name']} is damaged (size or SHA-256 differs from {MANIFEST})")
            with open(f, "rb") as fh:
                for block in iter(lambda: fh.read(1 << 20), b""):
                    out.write(block)
                    h.update(block)
    if h.hexdigest() != whole_sha:
        tmp.unlink(missing_ok=True)
        raise ValueError(f"{dest.name}: the joined file's SHA-256 differs from {MANIFEST}")
    os.replace(tmp, dest)
    return dest


def safe_extract(tarball: Path, dest: Path) -> list[str]:
    """Extracts only plain files and folders that stay inside `dest` (the archive is checked before trusting it)."""
    dest.mkdir(parents=True, exist_ok=True)
    root = dest.resolve()
    names = []
    with tarfile.open(tarball, "r:gz") as tar:
        for m in tar.getmembers():
            target = (dest / m.name).resolve()
            if not (m.isfile() or m.isdir()) or (root != target and root not in target.parents):
                raise ValueError(f"{tarball.name}: refusing the entry {m.name!r}")
        for m in tar.getmembers():
            if m.isdir():
                (dest / m.name).mkdir(parents=True, exist_ok=True)
                continue
            (dest / m.name).parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(m) as src, open(dest / m.name, "wb") as out:   # type: ignore[union-attr]
                for block in iter(lambda: src.read(1 << 20), b""):
                    out.write(block)
            names.append(m.name)
    return names


# ── GitHub REST ──────────────────────────────────────────────────────────────
def token() -> str:
    t = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if t:
        return t
    res = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
    if res.returncode != 0 or not res.stdout.strip():
        raise RuntimeError("GitHub is not signed in on this machine: run `gh auth login` first")
    return res.stdout.strip()


def _h(tok: str, **extra: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", **extra}


def find_release(repo: str, tag: str, tok: str, http=None) -> dict[str, Any] | None:
    """The release (draft or not) whose tag is `tag`. Drafts are not served by /releases/tags/<tag>, so the list."""
    import requests
    http = http or requests
    for page in range(1, 6):
        r = http.get(f"{API}/repos/{repo}/releases", params={"per_page": 100, "page": page}, headers=_h(tok), timeout=60)
        r.raise_for_status()
        rows = r.json()
        for rel in rows:
            if rel.get("tag_name") == tag:
                return rel
        if len(rows) < 100:
            return None
    return None


def draft_release(repo: str, tag: str, tok: str, body: str, http=None) -> dict[str, Any]:
    """The week's draft release, made when missing. Refuses a published (public) release of that tag."""
    import requests
    http = http or requests
    rel = find_release(repo, tag, tok, http)
    if rel and not rel.get("draft"):
        raise RuntimeError(f"the release {tag} is already public; a local final goes only on a draft release")
    if rel:
        return rel
    r = http.post(f"{API}/repos/{repo}/releases", headers=_h(tok), timeout=60,
                  json={"tag_name": tag, "target_commitish": "main", "name": tag, "body": body, "draft": True,
                        "prerelease": True})
    r.raise_for_status()
    return r.json()


def delete_asset(repo: str, asset_id: int, tok: str, http=None) -> None:
    import requests
    r = (http or requests).delete(f"{API}/repos/{repo}/releases/assets/{asset_id}", headers=_h(tok), timeout=60)
    if r.status_code not in (204, 404):
        r.raise_for_status()


def upload_asset(rel: dict[str, Any], path: Path, tok: str, name: str | None = None, tries: int = 3, http=None) -> dict:
    """One file onto the release, streamed from disk; an asset of the same name is replaced."""
    import requests
    http = http or requests
    name = name or path.name
    repo_url = rel["url"].split("/releases/")[0]          # https://api.github.com/repos/<o>/<r>
    repo = repo_url.split("/repos/", 1)[1]
    for a in rel.get("assets") or []:
        if a.get("name") == name:
            delete_asset(repo, a["id"], tok, http)
    url = rel["upload_url"].split("{", 1)[0]
    for n in range(1, tries + 1):
        try:
            with open(path, "rb") as fh:
                r = http.post(url, params={"name": name}, data=fh, timeout=3600,
                              headers=_h(tok, **{"Content-Type": "application/octet-stream",
                                                 "Content-Length": str(path.stat().st_size)}))
            if r.status_code == 422:      # a half-made asset of that name from a dropped try: remove it, try again
                fresh = find_release(repo, rel["tag_name"], tok, http) or rel
                for a in fresh.get("assets") or []:
                    if a.get("name") == name:
                        delete_asset(repo, a["id"], tok, http)
            r.raise_for_status()
            return r.json()
        except Exception as exc:  # noqa: BLE001 — a dropped upload is tried again, then reported
            if n == tries:
                raise RuntimeError(f"upload of {name} failed {tries} times: {str(exc)[:200]}") from exc
            print(f"  upload of {name} failed ({str(exc)[:120]}), trying again", flush=True)
            time.sleep(10 * n)
    raise RuntimeError("unreachable")


def download_asset(repo: str, asset: dict[str, Any], dest: Path, tok: str, http=None) -> Path:
    """A release file to `dest` (streamed; skipped when a file of the right size is there)."""
    import requests
    http = http or requests
    if dest.exists() and dest.stat().st_size == asset.get("size"):
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".dl")
    with http.get(f"{API}/repos/{repo}/releases/assets/{asset['id']}", stream=True, timeout=3600,
                  headers=_h(tok, Accept="application/octet-stream")) as r:
        r.raise_for_status()
        with open(tmp, "wb") as out:
            for block in r.iter_content(1 << 20):
                out.write(block)
    os.replace(tmp, dest)
    return dest


# ── Publish side ─────────────────────────────────────────────────────────────
def parse_tag(tag: str, week: str) -> str:
    """The `local_video` input: the release tag, which must be this week's (final4k-<week>)."""
    tag = (tag or "").strip()
    if tag in ("1", "true", "yes", "local"):
        return tag_for(week)
    if tag != tag_for(week):
        raise ValueError(f"local_video must be {tag_for(week)} for week {week} (got {tag!r})")
    return tag


def fetch(tag: str, week: str, repo: str | None = None, out_root: Path | None = None, http=None) -> Path:
    """The Mac's final and the week's files from the draft release into output/<week>/ (weekly.yml publish)."""
    repo = repo or os.environ.get("GITHUB_REPOSITORY", "wisamk-ctrl/ai-youtube-pipeline")
    tag = parse_tag(tag, week)
    tok = token()
    rel = find_release(repo, tag, tok, http)
    if not rel:
        raise RuntimeError(f"no release {tag}: render the week on the Mac first (python scripts/render_local.py {week})")
    assets = {a["name"]: a for a in rel.get("assets") or []}
    if MANIFEST not in assets:
        raise RuntimeError(f"the release {tag} has no {MANIFEST}: the Mac's upload did not finish; run "
                           f"`python scripts/render_local.py {week} --upload-only` on the Mac")
    work = (out_root or ROOT / "output").parent / ".local-release" / week
    man = json.loads(download_asset(repo, assets[MANIFEST], work / MANIFEST, tok, http).read_text(encoding="utf-8"))
    if man.get("week") != week:
        raise RuntimeError(f"{MANIFEST} on {tag} is for {man.get('week')}, not {week}")
    week_dir = (out_root or ROOT / "output") / week
    for f in man["files"]:
        for p in f["parts"]:
            if p["name"] not in assets:
                raise RuntimeError(f"the release {tag} lacks {p['name']}")
            download_asset(repo, assets[p["name"]], work / p["name"], tok, http)
        target = work / f["name"]
        join(f["parts"], work, target, f["sha256"])
        for p in f["parts"]:                       # the runner's disk holds the video twice at most
            (work / p["name"]).unlink(missing_ok=True)
    safe_extract(work / TARBALL, week_dir)
    os.replace(work / VIDEO, week_dir / VIDEO)
    print(f"{tag}: {VIDEO} ({(week_dir / VIDEO).stat().st_size / 1e9:.2f} GB, rendered {man.get('rendered_at', '?')} "
          f"on {man.get('machine', '?')}) and the week's files are in {week_dir}")
    return week_dir / VIDEO


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[0] == "fetch":
        try:
            fetch(argv[1], argv[2])
        except (RuntimeError, ValueError) as exc:
            print(f"::error::{exc}")
            return 1
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
