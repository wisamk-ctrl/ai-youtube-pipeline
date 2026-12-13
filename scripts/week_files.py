"""The week's small files, for the quick phases that never touch its videos (2026-12-11 savings).

The week's artifact holds every file of a render (W48-en: 5.5 GB). Phase `voicelisten` (123 runs so far) reads only
text files from it (the script, the voice pack, voice.yaml, items, the source map and legal notes: see
`tests/test_week_files.py` for the trace), and voicelisten, publish and announce change only text files. So:

- `pick <artifact id> <dest>`: the week's text files only, read straight out of the artifact's zip with HTTP range
  requests (its central directory, then each small file), never the videos. Any doubt fails it, and the workflow
  then downloads the whole artifact as before.
- `stage <output dir> <dest>`: the text files of output/ copied apart, uploaded as `light-week-<week>` instead of the
  whole output/ again. The next run lays the newest of them over the week's artifact when it is newer.

Text files are what any later run reads back from a light run: youtube.json (publish: "one upload per week"),
newsletter.md (announce), description.txt, voice.yaml, the voice pack, the director's cache, usage.json; plus the
voice_listen-*.mp3 a voicelisten keeps "in the artifact" when its link could not be made.
"""
from __future__ import annotations

import io
import os
import shutil
import sys
import zipfile
from pathlib import Path, PurePosixPath
from typing import Callable

TEXT = {".md", ".json", ".yaml", ".yml", ".src", ".txt", ".srt", ".vtt", ".csv", ".tsv", ".ass", ".log"}


def small(name: str) -> bool:
    """A file a light phase reads or writes: text, or the listen file of a voicelisten."""
    p = PurePosixPath(name)
    if name.endswith("/") or not p.name:
        return False
    return p.suffix.lower() in TEXT or (p.name.startswith("voice_listen-") and p.suffix.lower() == ".mp3")


class RangeRefused(RuntimeError):
    """The server answered a range request with something else (a whole file, an error): nothing is read further."""


class RangeFile(io.RawIOBase):
    """A remote file read with HTTP range requests: seekable, so zipfile reads only the parts it needs.

    `locate()` returns the current link (GitHub hands out a signed link that lasts about a minute: a refused request
    asks for a new one). `get(url, headers=..., stream=True, timeout=...)` is requests.get. Each read fetches at
    least `block` bytes, so the small headers zipfile reads one after another come from one request."""

    def __init__(self, locate: Callable[[], str], get: Callable | None = None, block: int = 1 << 18):
        super().__init__()
        import requests
        self._locate, self._get, self._block = locate, get or requests.get, block
        self._url = locate()
        self._pos, self._lo, self._buf = 0, 0, b""
        self.fetched = 0          # bytes asked for, for the log
        self.size = self._fetch_total()

    def _request(self, start: int, end: int):
        for _ in range(3):
            r = self._get(self._url, headers={"Range": f"bytes={start}-{end}"}, stream=True, timeout=120)
            if r.status_code == 206:
                return r
            close = getattr(r, "close", None)
            if close:
                close()           # never read a whole artifact by mistake
            if r.status_code in (401, 403):     # the signed link ran out: a fresh one
                self._url = self._locate()
                continue
            raise RangeRefused(f"HTTP {r.status_code} to a range request")
        raise RangeRefused("the link was refused three times")

    def _fetch_total(self) -> int:
        r = self._request(0, 0)
        total = str(r.headers.get("Content-Range", "")).rpartition("/")[2]
        if not total.isdigit():
            raise RangeRefused(f"no length in Content-Range: {r.headers.get('Content-Range')!r}")
        return int(total)

    def _fetch(self, start: int, end: int) -> bytes:
        r = self._request(start, end)
        data = r.content
        if len(data) != end - start + 1:
            raise RangeRefused(f"asked for {end - start + 1} bytes at {start}, got {len(data)}")
        self.fetched += len(data)
        return data

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._pos

    def seek(self, offset: int, whence: int = 0) -> int:
        base = {0: 0, 1: self._pos, 2: self.size}[whence]
        self._pos = max(0, base + offset)
        return self._pos

    def readinto(self, b) -> int:
        n = min(len(b), self.size - self._pos)
        if n <= 0:
            return 0
        if not (self._lo <= self._pos and self._pos + n <= self._lo + len(self._buf)):
            end = min(self.size, self._pos + max(n, self._block)) - 1
            self._buf, self._lo = self._fetch(self._pos, end), self._pos
        at = self._pos - self._lo
        b[:n] = self._buf[at:at + n]
        self._pos += n
        return n


def extract_small(fp, dest: Path, keep: Callable[[str], bool] = small) -> list[str]:
    """The members `keep` accepts, extracted under `dest` (zipfile refuses absolute and parent paths)."""
    done = []
    with zipfile.ZipFile(fp) as z:
        for info in z.infolist():
            if keep(info.filename):
                z.extract(info, dest)
                done.append(info.filename)
    return done


def artifact_locator(artifact_id: str, repo: str, token: str, get: Callable | None = None) -> Callable[[], str]:
    """The artifact's zip as GitHub hands it out: a redirect to a signed storage link, asked for afresh each call."""
    import requests
    get = get or requests.get

    def locate() -> str:
        r = get(f"https://api.github.com/repos/{repo}/actions/artifacts/{artifact_id}/zip", allow_redirects=False,
                timeout=60, headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
        where = r.headers.get("Location")
        if r.status_code not in (301, 302, 303, 307, 308) or not where:
            raise RangeRefused(f"no download link for artifact {artifact_id}: HTTP {r.status_code}")
        return where
    return locate


def pick(artifact_id: str, dest: Path, repo: str, token: str, get: Callable | None = None) -> list[str]:
    f = RangeFile(artifact_locator(artifact_id, repo, token, get), get)
    names = extract_small(f, dest)
    print(f"Picked {len(names)} small files from artifact {artifact_id}: {f.fetched / 1e6:.1f} MB read of "
          f"{f.size / 1e6:.0f} MB")
    return names


def stage(src: Path, dest: Path, keep: Callable[[str], bool] = small) -> list[str]:
    """The small files under `src`, copied to `dest` at the same relative paths."""
    done = []
    for f in sorted(src.rglob("*")):
        rel = f.relative_to(src).as_posix()
        if f.is_file() and not f.is_symlink() and keep(rel):
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest / rel)
            done.append(rel)
    return done


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[0] == "pick":
        try:
            pick(argv[1], Path(argv[2]), os.environ["GITHUB_REPOSITORY"], os.environ["GH_TOKEN"])
        except Exception as exc:  # noqa: BLE001 — the workflow downloads the whole artifact instead
            print(f"::warning::The week's small files could not be read from the artifact ({str(exc)[:200]}); "
                  "the whole artifact is downloaded instead")
            return 1
        return 0
    if len(argv) == 3 and argv[0] == "stage":
        dest = Path(argv[2])
        dest.mkdir(parents=True, exist_ok=True)
        names = stage(Path(argv[1]), dest)
        print(f"{len(names)} small files kept for the next run")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
