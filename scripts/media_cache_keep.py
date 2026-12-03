"""One stock-clip cache on GitHub, not one per run (2026-12-03). The render job saved ~2.9 GB under a new key every
run; three of them filled the repository's 10 GB and pushed out the Whisper model, Chromium and the packages.
weekly.yml now saves the cache only when `fingerprint` changed, then deletes the saves `stale` names.

  python -m scripts.media_cache_keep fingerprint <dir>
  python -m scripts.media_cache_keep stale <gh-cache-list.json> --key K --ref R --started ISO
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path


def fingerprint(root: Path) -> str:
    """Names and sizes of every file under root. Dates are left out: a restore sets new ones."""
    h = hashlib.sha256()
    if root.is_dir():
        for f in sorted(p for p in root.rglob("*") if p.is_file()):
            h.update(f"{f.relative_to(root).as_posix()}\0{f.stat().st_size}\n".encode())
    return h.hexdigest()


def _when(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def stale(caches: list[dict], key: str, ref: str, started: str) -> list[int]:
    """Ids of the stock caches this run's save replaces: same branch, same kind (a container run and a plain run
    cannot read each other's), saved before this run began. Nothing unless this run's own save is in the list, and
    a save another render made while this one ran is left for the next run."""
    mine = [c for c in caches if c["key"] == key and c["ref"] == ref]
    if not mine:
        return []
    return [c["id"] for c in caches
            if c["key"].startswith("media-") and c["key"] != key and c["ref"] == ref
            and c["version"] == mine[0]["version"] and _when(c["createdAt"]) < _when(started)]


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fingerprint").add_argument("dir", type=Path)
    s = sub.add_parser("stale")
    s.add_argument("listing", type=Path)
    for name in ("--key", "--ref", "--started"):
        s.add_argument(name, required=True)
    a = ap.parse_args()
    if a.cmd == "fingerprint":
        print(fingerprint(a.dir))
    else:
        for i in stale(json.loads(a.listing.read_text(encoding="utf-8")), a.key, a.ref, a.started):
            print(i)


if __name__ == "__main__":
    main()
