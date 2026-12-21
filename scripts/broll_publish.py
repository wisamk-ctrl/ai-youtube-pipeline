#!/usr/bin/env python3
"""Put finished B-roll masters on their GitHub release and record them in the catalogue.

    python scripts/broll_publish.py --version v2 [--out DIR] [--clips DIR] [--dry-run]
    python scripts/broll_publish.py --version v1 --out DIR
    python scripts/broll_publish.py --heygen

--version v2: every finished 4K master in --out (default broll/out) that the `broll-v2` release does not hold yet is
  uploaded as <slug>.mp4; its catalogue entry takes the new url, size, length, version and, from the clip's
  meta.json, its key, words, topics, avoid note and colours (the key describes what the master shows). A master is
  finished only when its contact sheet (<slug>.sheet.jpg, written after the mp4) is there and not older than the mp4,
  no render is still writing it, and ffprobe reads it. Unfinished ones are listed and left for the next run.
--version v1: the same for the 1080p first pass (`broll-v1`); the catalogue keeps it as `url_1080` (and as `url`
  while there is no 4K master).
--heygen: downloads each HeyGen clip in the catalogue (`source_url`) and uploads it to `broll-heygen`, so the link no
  longer depends on HeyGen keeping it; `url` then points at our copy. An expired link is reported, not fatal.
--from-release v1|v2: records in the catalogue what the release already holds (the broll-render workflow runs this).
--from-release v3 [--checks DIR]: the same for the Blender clips (broll3d/<slug>/scene.py, origin `blender`) on
  `broll-v3`, which .github/workflows/broll-blender.yml renders; their notes come from broll3d/<slug>/meta.json and
  their loop seam from the assembly's <slug>.check.json files in --checks.
--clips DIR: also copies each published clip's sources (clip.html, extra .js/.html, meta.json, package.json and
  package-lock.json; never node_modules or files over 1 MB, which `npm run build` makes) into broll/<slug>/.

Then config/clip_library.yaml is written again from the catalogue (scripts/broll_catalog.py). Needs `gh` signed in
with permission to create releases and upload assets; run it again at any time, it only does what is missing.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import broll_catalog as cat  # noqa: E402

ROOT = cat.ROOT
BROLL = ROOT / "broll"
BROLL3D = ROOT / "broll3d"
TAGS = {"v1": "broll-v1", "v2": "broll-v2", "v3": "broll-v3", "heygen": "broll-heygen"}
TITLES = {"v1": "B-roll library v1 (1080p)", "v2": "B-roll library v2 (4K)", "v3": "B-roll library v3 (Blender, 4K)",
          "heygen": "B-roll library: HeyGen clips (our copies)"}
NOTES = {
    "v1": "The first pass of the show's own code-made B-roll clips: 1920x1080, 30 fps, 12 s seamless loops, violet and gold.",
    "v2": "The show's own code-made B-roll clips, second pass: 3840x2160, 30 fps, 12 s seamless loops, more colour. "
          "Re-rendered by .github/workflows/broll-render.yml.",
    "v3": "The show's production B-roll, rendered in Blender Cycles from broll3d/<slug>/scene.py: 30 fps, 10 s seamless "
          "loops, 3840x2160 unless the run kept its render size. Rendered by .github/workflows/broll-blender.yml.",
    "heygen": "Copies of the HeyGen-generated library clips, so they no longer depend on HeyGen's links.",
}
SOURCE_SUFFIXES = {".html", ".js", ".mjs", ".css", ".json", ".glsl", ".frag", ".vert", ".svg"}
MAX_SOURCE = 1_000_000
CATALOG_FIELDS = ("key", "says", "topics", "avoid", "colours")


def gh(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["gh", *args], capture_output=True, text=True, check=check)


def release_assets(tag: str, repo: str = cat.REPO) -> set[str] | None:
    """The asset names a release holds; None when there is no such release."""
    r = gh("api", f"repos/{repo}/releases/tags/{tag}", "-q", "[.assets[].name] | join(\"\\n\")", check=False)
    if r.returncode != 0:
        if "Not Found" in (r.stderr + r.stdout) or "404" in r.stderr:
            return None
        raise RuntimeError(f"gh api releases/tags/{tag}: {r.stderr.strip()}")
    return {x for x in r.stdout.split("\n") if x}


def ensure_release(kind: str, repo: str = cat.REPO) -> set[str]:
    have = release_assets(TAGS[kind], repo)
    if have is None:
        gh("release", "create", TAGS[kind], "-R", repo, "--title", TITLES[kind], "--notes", NOTES[kind])
        have = set()
    return have


def upload(kind: str, files: list[Path], repo: str = cat.REPO) -> None:
    for f in files:   # one at a time: a 90 MB upload that fails is retried alone
        gh("release", "upload", TAGS[kind], str(f), "-R", repo, "--clobber")


def rendering(mp4: Path) -> bool:
    """Whether a process is still writing this mp4 (its path is on a running command line)."""
    target = str(mp4.resolve())
    for p in Path("/proc").glob("[0-9]*"):
        try:
            args = (p / "cmdline").read_bytes().split(b"\0")
            cwd = os.readlink(p / "cwd")
        except OSError:
            continue
        for a in args:
            s = a.decode("utf-8", "replace")
            if s.endswith(mp4.name) and str((Path(cwd) / s).resolve()) == target:
                return True
    return False


def probe(mp4: Path | str) -> dict | None:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:format=duration", "-of", "json", str(mp4)], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    d = json.loads(r.stdout or "{}")
    s = (d.get("streams") or [{}])[0]
    if not s.get("width"):
        return None
    return {"width": int(s["width"]), "height": int(s["height"]),
            "seconds": round(float((d.get("format") or {}).get("duration") or 0), 2)}


def finished(out: Path, slug: str, version: str) -> tuple[dict | None, str]:
    """(probe, "") for a finished master, else (None, why not)."""
    mp4, sheet = out / f"{slug}.mp4", out / f"{slug}.sheet.jpg"
    if not mp4.exists():
        return None, "no master yet"
    if not sheet.exists() or sheet.stat().st_mtime < mp4.stat().st_mtime:
        return None, "still rendering (no contact sheet newer than the mp4)"
    if rendering(mp4):
        return None, "still rendering (a render is writing it)"
    p = probe(mp4)
    if not p:
        return None, "ffprobe cannot read it"
    if version == "v2" and (p["width"], p["height"]) != (3840, 2160):
        return None, f"not 4K ({p['width']}x{p['height']})"
    return p, ""


def superseded(entries: list[dict], slug: str) -> bool:
    """A code clip whose catalogue entry is now the Blender clip of the same slug (entry_for, founder 2026-12-12)."""
    return any(e.get("slug") == slug and e.get("origin") == "blender" for e in entries)


def entry_for(entries: list[dict], slug: str, origin: str = "code") -> dict:
    for e in entries:
        if e.get("slug") == slug:
            if e.get("origin") == "code" and origin == "blender":
                # the production clip of the same subject replaces the code-drawn one (founder 2026-12-12); its
                # earlier link stays on the entry as url_v2 / url_1080
                if e.get("url") and "/broll-v2/" in str(e["url"]):
                    e["url_v2"] = e["url"]
                e["origin"] = origin
            if e.get("origin") != origin:
                raise SystemExit(f"{slug}: the catalogue already has a {e.get('origin')} clip of that name; "
                                 f"a {origin} clip needs a slug of its own")
            return e
    e = {"slug": slug, "origin": origin}
    entries.append(e)
    return e


def apply_meta(e: dict, meta: dict) -> None:
    """The clip's own notes (meta.json) on its catalogue entry. Episodes and best windows are curated in the
    catalogue: meta's are added only when the catalogue has none."""
    for f in CATALOG_FIELDS:
        if meta.get(f):
            e[f] = meta[f]
    for f in ("episodes", "best_window", "also"):   # `also` (2026-12-21): the other searches the clip answers
        if not e.get(f) and meta.get(f):
            e[f] = meta[f]
    if meta.get("loop_score") is not None:
        e["loop_score"] = meta["loop_score"]


def copy_sources(src: Path, slug: str, entry: dict) -> Path:
    """broll/<slug>/ from a clip folder: the page and its sources, meta.json (with the catalogue's episodes and
    best windows), and package.json made private, with a build script when the clip builds data (build-*.js)."""
    dest = BROLL / slug
    dest.mkdir(parents=True, exist_ok=True)
    for f in sorted(src.iterdir()):
        if f.is_dir() or f.suffix not in SOURCE_SUFFIXES or f.name in ("meta.json", "package.json"):
            continue
        if f.stat().st_size > MAX_SOURCE:
            print(f"  {slug}: {f.name} is generated data over 1 MB, not committed (npm run build makes it)")
            continue
        shutil.copyfile(f, dest / f.name)
    meta = json.loads((src / "meta.json").read_text(encoding="utf-8"))
    for f in ("episodes", "best_window"):
        if entry.get(f):
            meta[f] = entry[f]
    (dest / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if (src / "package.json").exists():
        pkg = json.loads((src / "package.json").read_text(encoding="utf-8"))
        builds = sorted(p.name for p in src.glob("build*.js"))
        pkg = {"name": slug, "version": pkg.get("version", "1.0.0"), "private": True,
               "description": f"B-roll clip {slug}: the npm packages its page loads from ./node_modules",
               **({"scripts": {"build": " && ".join(f"node {b}" for b in builds)}} if builds else {}),
               "dependencies": pkg.get("dependencies", {})}
        (dest / "package.json").write_text(json.dumps(pkg, indent=2) + "\n", encoding="utf-8")
    return dest


def publish_masters(version: str, out: Path, clips: Path | None, dry: bool, repo: str = cat.REPO) -> int:
    entries = cat.load()
    slugs = sorted({p.stem for p in out.glob("*.mp4")} | ({p.name for p in clips.iterdir() if (p / "meta.json").exists()}
                                                           if clips else set()) |
                   {e["slug"] for e in entries if e.get("origin") == "code"})
    ready, waiting = [], []
    for slug in slugs:
        p, why = finished(out, slug, version)
        (ready if p else waiting).append((slug, p or why))
    have, blocked = set(), ""
    if not dry:
        try:
            have = ensure_release(version, repo)
        except (subprocess.CalledProcessError, RuntimeError) as exc:
            blocked = (getattr(exc, "stderr", "") or str(exc)).strip()[:300]
            print(f"  the {TAGS[version]} release cannot be made or read here: {blocked}")
    todo = [s for s, _ in ready if f"{s}.mp4" not in have]
    print(f"{version}: {len(ready)} finished, {len(todo)} to upload, {len(waiting)} not finished")
    for slug, why in waiting:
        print(f"  waiting: {slug}: {why}")
    failed = 0
    for slug, p in ready:
        if superseded(entries, slug):
            # 2026-12-21: «chip-export-gate: the catalogue already has a blender clip of that name» stopped the whole
            # recording, so two new masters on the release never reached the catalogue. The code master of a clip
            # Blender has since replaced stays where it is (the entry keeps it as url_v2).
            print(f"  {slug}: a Blender clip of that name has replaced it; its {version} master is left as it is")
            continue
        e = entry_for(entries, slug)
        uploaded = f"{slug}.mp4" in have
        if not uploaded and not dry and not blocked:
            try:
                upload(version, [out / f"{slug}.mp4"], repo)
                uploaded = True
            except subprocess.CalledProcessError as exc:
                print(f"  upload failed: {slug}: {exc.stderr.strip()[:300]}")
        failed += not uploaded and not dry
        url = cat.release_url(TAGS[version], f"{slug}.mp4", repo) if uploaded else None
        meta_dir = clips / slug if clips and (clips / slug / "meta.json").exists() else BROLL / slug
        meta = json.loads((meta_dir / "meta.json").read_text(encoding="utf-8")) if (meta_dir / "meta.json").exists() else {}
        # The entry describes the best master it has a link to; without one, the newest finished master.
        if version == "v2":
            if url or not e.get("url"):
                apply_meta(e, meta)
                e.update(version=2, **p)
            if url:
                e["url"] = url
        else:
            if url:
                e["url_1080"] = url
            if e.get("version", 1) < 2 and not (e.get("url") and not url):
                if not e.get("key"):
                    apply_meta(e, meta)
                e.update(version=1, **p)
                if url:
                    e["url"] = url
        e.setdefault("loop", True)
        e.setdefault("ground", "violet")
        if clips and (clips / slug).is_dir() and not dry:
            copy_sources(clips / slug, slug, e)
    if not dry:
        cat.save(entries)
        if not cat.problems(entries):
            cat.write_library(entries)
    return 1 if failed else 0


def read_checks(folder: Path | None) -> dict[str, dict]:
    """The assembly's <slug>.check.json files (scripts/broll3d.py assemble), by clip."""
    out: dict[str, dict] = {}
    for f in sorted(folder.rglob("*.check.json")) if folder and folder.is_dir() else []:
        d = json.loads(f.read_text(encoding="utf-8"))
        out[d.get("slug") or f.name.removesuffix(".check.json")] = d
    return out


def record_v3(entries: list[dict], have: set[str], checks: dict[str, dict], repo: str = cat.REPO,
              probe_fn=None, luma_fn=None) -> int:
    """Every Blender clip with <slug>.mp4 on broll-v3: its link, size and length (read from the file itself), its
    notes from broll3d/<slug>/meta.json, the seam the assembly measured and, when the catalogue has none, its mean
    brightness (`luma`: a dark clip plays full-screen on the paper theme, founder 2026-12-16). Never on the violet
    ground. `luma_fn` defaults to measuring the master on a real run (probe_fn unset) and to nothing in a test."""
    luma_fn = luma_fn or (cat.measure_luma if probe_fn is None else (lambda url: None))
    probe_fn = probe_fn or probe
    n = 0
    for slug in sorted(p.parent.name for p in BROLL3D.glob("*/scene.py")):
        if f"{slug}.mp4" not in have:
            continue
        e = entry_for(entries, slug, "blender")
        url = cat.release_url(TAGS["v3"], f"{slug}.mp4", repo)
        meta_f = BROLL3D / slug / "meta.json"
        meta = json.loads(meta_f.read_text(encoding="utf-8")) if meta_f.exists() else {}
        apply_meta(e, meta)
        p = probe_fn(url) or {}
        c = checks.get(slug) or {}
        p = p or {k: c[k] for k in ("width", "height", "seconds") if k in c}
        e.update(url=url, version=3, **p)
        if "seam" in c:
            e["loop_score"] = c["seam"]
        e["loop"] = bool(meta.get("loop", True))
        e.pop("ground", None)
        if e.get("luma") is None:
            luma = luma_fn(url)
            if luma is not None:
                e["luma"] = luma
        n += 1
    return n


def record_release(version: str, repo: str = cat.REPO, checks: Path | None = None) -> int:
    """The catalogue catches up with what a release already holds (after .github/workflows/broll-render.yml, or an
    upload made elsewhere): every code clip with <slug>.mp4 on the release gets its link, and its size and length
    read from the file itself."""
    have = release_assets(TAGS[version], repo)
    if have is None:
        print(f"no {TAGS[version]} release")
        return 1
    entries = cat.load()
    if version == "v3":
        n = record_v3(entries, have, read_checks(checks), repo)
        cat.save(entries)
        if not cat.problems(entries):
            cat.write_library(entries)
        print(f"{n} clips recorded from {TAGS[version]}")
        return 0
    n = 0
    for slug in sorted(p.parent.name for p in BROLL.glob("*/clip.html")):
        if f"{slug}.mp4" not in have:
            continue
        if superseded(entries, slug):       # the release still holds its code master; the Blender clip has the entry
            print(f"  {slug}: a Blender clip of that name has replaced it; its {version} master is left as it is")
            continue
        e = entry_for(entries, slug)
        url = cat.release_url(TAGS[version], f"{slug}.mp4", repo)
        p = probe(url) or {}     # type: ignore[arg-type] — ffprobe reads a link as well as a file
        meta_f = BROLL / slug / "meta.json"
        meta = json.loads(meta_f.read_text(encoding="utf-8")) if meta_f.exists() else {}
        if version == "v2":
            apply_meta(e, meta)
            e.update(url=url, version=2, **p)
        else:
            e["url_1080"] = url
            if e.get("version", 1) < 2 or not e.get("url"):
                if not e.get("key"):
                    apply_meta(e, meta)
                e.update(url=url, version=1, **p)
        e.setdefault("loop", True)
        e.setdefault("ground", "violet")
        n += 1
    cat.save(entries)
    if not cat.problems(entries):
        cat.write_library(entries)
    print(f"{n} clips recorded from {TAGS[version]}")
    return 0


def publish_heygen(dry: bool, repo: str = cat.REPO) -> int:
    import requests
    entries = cat.load()
    have = set()
    if not dry:
        try:
            have = ensure_release("heygen", repo)
        except (subprocess.CalledProcessError, RuntimeError) as exc:
            print(f"the broll-heygen release cannot be made or read here: {(getattr(exc, 'stderr', '') or str(exc)).strip()[:300]}")
            return 1
    expired, failed = [], 0
    with tempfile.TemporaryDirectory() as tmp:
        for e in entries:
            if e.get("origin") != "heygen" or not e.get("source_url"):
                continue
            name = f"{e['slug']}.mp4"
            if name not in have:
                f = Path(tmp) / name
                try:
                    r = requests.get(e["source_url"], timeout=300)
                except requests.RequestException as exc:
                    expired.append(f"{e['slug']} (not reached: {type(exc).__name__})")
                    continue
                if r.status_code >= 400 or not r.content:
                    expired.append(f"{e['slug']} ({r.status_code})")
                    continue
                f.write_bytes(r.content)
                p = probe(f)
                if p:
                    e.update(p)
                if dry:
                    continue
                try:
                    upload("heygen", [f], repo)
                except subprocess.CalledProcessError as exc:
                    print(f"  upload failed: {e['slug']}: {exc.stderr.strip()[:300]}")
                    failed += 1
                    continue
            e["url"] = cat.release_url(TAGS["heygen"], name, repo)
    if expired:
        print("HeyGen links that no longer answer (kept on their old url):", *expired, sep="\n  ")
    if not dry:
        cat.save(entries)
        if not cat.problems(entries):
            cat.write_library(entries)
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--version", choices=["v1", "v2"])
    ap.add_argument("--from-release", choices=["v1", "v2", "v3"], help="record what a release already holds; upload nothing")
    ap.add_argument("--checks", type=Path, help="v3: the folder of the assembly's <slug>.check.json files")
    ap.add_argument("--heygen", action="store_true", help="copy the HeyGen clips to the broll-heygen release")
    ap.add_argument("--out", type=Path, help="the folder of masters (default broll/out, or broll/out/v1 for v1)")
    ap.add_argument("--clips", type=Path, help="a folder of clip sources to copy into broll/<slug>/")
    ap.add_argument("--dry-run", action="store_true", help="say what would be uploaded; change nothing")
    a = ap.parse_args(argv)
    if not a.version and not a.heygen and not a.from_release:
        ap.error("give --version v1|v2, --from-release v1|v2|v3 and/or --heygen")
    rc = 0
    if a.from_release:
        rc |= record_release(a.from_release, checks=a.checks)
    if a.version:
        out = a.out or (BROLL / "out" / ("v1" if a.version == "v1" else ""))
        rc |= publish_masters(a.version, out, a.clips, a.dry_run)
    if a.heygen:
        rc |= publish_heygen(a.dry_run)
    return rc


if __name__ == "__main__":
    sys.exit(main())
