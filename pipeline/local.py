"""The render on the founder's own Mac (founder 2026-12-11): the 4K final made at home, GitHub as the backup.

No API key goes on the laptop (founder rule). So a local render (LOCAL_RENDER=1, set by scripts/render_local.py) may
only use what is already bought and kept: the voiced sentences and face clips on the week's voice-<week> release, the
director's shots (director_cache.yaml) and the stock searches GitHub recorded (stock_index.json). Anything that would
have to be bought or asked for stops the run at once with a plain message naming what is missing and the one GitHub
step that makes it (phase `prepare`): nothing is bought, and nothing is silently swapped for a fallback.

`prepare` (run_pipeline.py, on GitHub with the keys) voices the week, buys the face clips, keeps the director's shots,
records the stock answers and leaves the kit: the week's folder without its media (`kit_files`), uploaded as the
artifact kit-week-<week>, a few MB. The local render downloads that kit, not the week's GB-sized artifact.

    python -m pipeline.local kit <week> <dest>     copy output/<week> to <dest>/<week> without media (weekly.yml)
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import NoReturn

ROOT = Path(__file__).resolve().parents[1]
ENV = "LOCAL_RENDER"
KIT_MANIFEST = "local_kit.json"
STOCK_INDEX = "stock_index.json"

# Media are never in the kit: they are made again on the Mac, or fetched from the links the stores hold.
MEDIA_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".m4a", ".mp3", ".wav", ".aac", ".flac", ".part"}
# Working folders a render makes and deletes; never part of the kit.
SKIP_DIRS = {"card_cache", "eleven", "heygen", "faces", "size_test", "audio", "visuals", "segments", "endcard",
             "repair", "arabic_names", "shorts", "pieces", "listen"}
# Records that only mean something beside a file the kit leaves out (the last final's pieces) or for one run.
SKIP_FILES = {"final_pieces.json", "error.txt", "timings.json"}


def on() -> bool:
    """True in a render on the founder's Mac (scripts/render_local.py sets LOCAL_RENDER=1)."""
    return os.environ.get(ENV, "").strip() not in ("", "0", "false", "no")


def allow_fallbacks() -> bool:
    """render_local.py --allow-fallbacks: a shot whose picture fails takes the house shot, as on GitHub."""
    return os.environ.get("LOCAL_ALLOW_FALLBACKS", "").strip() not in ("", "0", "false", "no")


def prepare_hint(week: str | None = None) -> str:
    w = week or "<week>"
    return (f"On GitHub: Actions → weekly-roundup → Run workflow, phase `prepare`, week `{w}` (it voices the week and "
            f"buys the face clips with the keys kept there, and renders nothing). When it is green, run "
            f"`python scripts/render_local.py {w}` again.")


class Stop(SystemExit):
    """A local render that would have to buy or ask for something. A SystemExit, so no catch-all that lets an
    episode go on (`except Exception`) can swallow it into a fallback."""


def stop(what: str, week: str | None = None, fix: str | None = None) -> NoReturn:
    raise Stop(f"Local render stopped: {what}. Nothing was bought and nothing was rendered past this point. "
               + (fix or prepare_hint(week)))


def needs_purchase(what: str, week: str | None = None) -> NoReturn:
    stop(f"{what} would have to be bought, and this machine has no key for it (no API keys on the laptop)", week)


# ── The kit ──────────────────────────────────────────────────────────────────
def kit_files(week_dir: Path) -> list[Path]:
    """The files of a week's folder that go in the kit, relative to it, sorted."""
    out = []
    for p in sorted(week_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(week_dir)
        if rel.parts[0] in SKIP_DIRS or rel.name in SKIP_FILES or p.suffix.lower() in MEDIA_SUFFIXES:
            continue
        out.append(rel)
    return out


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def script_sha(week: str, root: Path = ROOT) -> str:
    """The reviewed script the kit was made for ("" for a week without one)."""
    f = root / "reviewed" / week / "script.md"
    return sha256_file(f) if f.exists() else ""


def write_manifest(week_dir: Path, root: Path = ROOT) -> Path:
    """local_kit.json: what the kit was made from, so the Mac can tell a kit made for another script."""
    voice = week_dir / "voice.yaml"
    data = {"week": week_dir.name, "reviewed_script_sha": script_sha(week_dir.name, root),
            "voice_sha": sha256_file(voice) if voice.exists() else "",
            "made_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "run_id": os.environ.get("GITHUB_RUN_ID", ""), "commit": os.environ.get("GITHUB_SHA", "")}
    f = week_dir / KIT_MANIFEST
    f.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return f


def make_kit(week_dir: Path, dest: Path) -> list[Path]:
    """Copies the kit of `week_dir` to dest/<week>/. Returns the copied paths (relative to the week)."""
    if not (week_dir / KIT_MANIFEST).exists():
        raise FileNotFoundError(f"{week_dir / KIT_MANIFEST} not found: the kit is made after phase prepare")
    target = dest / week_dir.name
    files = kit_files(week_dir)
    for rel in files:
        (target / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(week_dir / rel, target / rel)
    return files


def kit_problem(week_dir: Path, root: Path = ROOT) -> str | None:
    """Why the kit in `week_dir` cannot be rendered on this machine, or None."""
    f = week_dir / KIT_MANIFEST
    if not f.exists():
        return f"no {KIT_MANIFEST} in {week_dir} (the week was never prepared for a local render)"
    try:
        kit = json.loads(f.read_text(encoding="utf-8"))
    except ValueError:
        return f"{f} cannot be read"
    if kit.get("week") != week_dir.name:
        return f"the kit is for {kit.get('week')}, not {week_dir.name}"
    now = script_sha(week_dir.name, root)
    if kit.get("reviewed_script_sha", "") != now:
        return (f"reviewed/{week_dir.name}/script.md changed after GitHub's prepare run "
                f"(run {kit.get('run_id') or '?'}, {kit.get('made_at') or '?'})")
    for name in ("voice_pack.json", "voice.yaml", STOCK_INDEX):
        if not (week_dir / name).exists():
            return f"the kit has no {name}"
    return None


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[0] == "kit":
        week, dest = argv[1], Path(argv[2])
        files = make_kit(ROOT / "output" / week, dest)
        size = sum((dest / week / f).stat().st_size for f in files)
        print(f"kit for {week}: {len(files)} files, {size / 1e6:.1f} MB → {dest / week}")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
