#!/usr/bin/env python3
"""The 4K final of a week, rendered on the founder's Mac (founder 2026-12-11), with GitHub as the backup.

    python scripts/render_local.py <week>              render the 4K final, then put it on the draft release final4k-<week>
    python scripts/render_local.py <week> --draft      a 1280x720 draft to watch (no face clips, nothing uploaded)
    python scripts/render_local.py <week> --publish    after watching it: GitHub publishes the Mac's video
    python scripts/render_local.py <week> --upload-only    the upload again, without rendering (after a dropped upload)
    python scripts/render_local.py --self-check        the tools, the fonts and a 6-second test render (setup)

No API key is on the laptop. Before the first run of a week, GitHub must have prepared it: Actions → weekly-roundup →
Run workflow, phase `prepare`, the week (it voices the week and buys the face clips with the keys kept there, records
the stock answers, and renders nothing). This script then:
  1. keeps the Mac awake (caffeinate -i) for the whole run;
  2. updates this folder from GitHub (git pull), so reviewed/<week>/ is the approved one;
  3. downloads the week's kit (the artifact kit-week-<week>, a few MB: the week's folder without its media);
  4. runs the same assemble as GitHub's `final4k` render (same code, same encoder settings: libx264, the same preset
     and quality), with LOCAL_RENDER=1: anything that would have to be bought or asked stops the run with a plain
     message, nothing is quietly replaced;
  5. uploads the finished video and the week's files to the DRAFT release final4k-<week> (only people with write
     access see a draft, so the episode is not public before its slot), through GitHub's REST API;
  6. prints the one next step.
Everything made is kept in output/<week>/, so running the same command again carries on where it stopped.

There is no Apple hardware encoder option: measured 2026-11-30 at 4K it was slower than libx264 and scored lower
(VMAF 94.7 against 97.2), and the founder wants the same picture as GitHub's."""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import local_release as lr  # noqa: E402

WEEK_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,80}$")
# Keys this run must never use, whatever the shell holds (no purchases from the laptop; stock from the recorded
# answers so the clips are those GitHub's searches gave).
PAID_KEYS = ("HEYGEN_API_KEY", "ELEVENLABS_API_KEY", "DID_API_KEY", "PIXABAY_API_KEY", "PEXELS_API_KEY",
             "ANTHROPIC_API_KEY")   # 2026-12-11: no model is asked from the laptop either (the visual check included)
ENCODERS = ("libx264", "aac", "libmp3lame", "pcm_s16le")
FILTERS = ("ass", "subtitles", "drawtext", "loudnorm", "ebur128", "zoompan", "xfade", "overlay", "scale")
FONTS = ("Noto Naskh Arabic", "Noto Sans Arabic", "Lato")
SIZES = {"final": (3840, 2160), "draft": (1280, 720)}
WORK = ROOT / ".local-render"


def say(msg: str = "") -> None:
    print(msg, flush=True)


class Stop(Exception):
    """A plain message for the founder; the run ends with it."""


# ── Tools ────────────────────────────────────────────────────────────────────
def _ffmpeg_lists(ffmpeg: str) -> tuple[str, str]:
    enc = subprocess.run([ffmpeg, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    fil = subprocess.run([ffmpeg, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    return enc, fil


def ffmpeg_missing(enc_list: str, filter_list: str) -> list[str]:
    """What the render uses that this ffmpeg lacks (from `ffmpeg -encoders` and `ffmpeg -filters`)."""
    names_e = {ln.split()[1] for ln in enc_list.splitlines() if len(ln.split()) > 1 and len(ln.split()[0]) == 6}
    names_f = {ln.split()[1] for ln in filter_list.splitlines() if len(ln.split()) > 2}
    return [f"encoder {e}" for e in ENCODERS if e not in names_e] + [f"filter {f}" for f in FILTERS if f not in names_f]


def ffmpeg_dir() -> str | None:
    """The folder of an ffmpeg with everything the render uses: Homebrew's ffmpeg-full first when it is there (the
    plain `ffmpeg` formula may lack libass/drawtext), then the one on PATH."""
    cands = []
    brew = shutil.which("brew")
    if brew:
        for formula in ("ffmpeg-full", "ffmpeg"):
            res = subprocess.run([brew, "--prefix", formula], capture_output=True, text=True)
            if res.returncode == 0 and (Path(res.stdout.strip()) / "bin" / "ffmpeg").exists():
                cands.append(str(Path(res.stdout.strip()) / "bin"))
    on_path = shutil.which("ffmpeg")
    if on_path:
        cands.append(str(Path(on_path).parent))
    for d in dict.fromkeys(cands):
        if not ffmpeg_missing(*_ffmpeg_lists(str(Path(d) / "ffmpeg"))):
            return d
    return None


def tool_problems() -> list[str]:
    probs = []
    if sys.version_info[:2] != (3, 12):
        probs.append(f"Python {sys.version_info[0]}.{sys.version_info[1]}; the render uses 3.12 (run setup_local_mac.sh)")
    for mod in ("faster_whisper", "playwright", "yaml", "numpy", "requests", "av"):
        try:
            __import__(mod)
        except Exception as exc:  # noqa: BLE001
            probs.append(f"Python package {mod} does not load ({str(exc)[:80]}): run setup_local_mac.sh")
    d = ffmpeg_dir()
    if not d:
        ff = shutil.which("ffmpeg")
        probs.append("no ffmpeg" if not ff else f"ffmpeg lacks {', '.join(ffmpeg_missing(*_ffmpeg_lists(ff)))} "
                     "(run setup_local_mac.sh: it installs ffmpeg-full)")
    fams = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True).stdout if shutil.which("fc-list") else ""
    for f in FONTS:
        if f not in fams:
            probs.append(f"font {f} not installed (run setup_local_mac.sh)")
    if not shutil.which("gh"):
        probs.append("the GitHub tool gh is not installed (brew install gh)")
    return probs


# ── GitHub ───────────────────────────────────────────────────────────────────
def repo_name() -> str:
    url = subprocess.run(["git", "-C", str(ROOT), "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
    m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$", url)
    if not m:
        raise Stop(f"this folder is not a clone of the GitHub repository (origin is {url or 'missing'})")
    import requests
    r = requests.get(f"{lr.API}/repos/{m.group(1)}", headers=lr._h(lr.token()), timeout=60)
    if r.status_code != 200:
        raise Stop(f"GitHub does not answer for {m.group(1)} (HTTP {r.status_code}): run `gh auth login`")
    data = r.json()
    if not (data.get("permissions") or {}).get("push"):
        raise Stop(f"the GitHub account signed in here cannot write to {data['full_name']}: run `gh auth login` "
                   "with the founder's account")
    return str(data["full_name"])        # GitHub's own spelling: the face clips' keys include it


def git_pull() -> None:
    dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"],
                           capture_output=True, text=True).stdout.strip()
    if dirty:
        raise Stop("files of this folder were changed on this Mac (git status shows them); this command only "
                   "renders what is on GitHub. Undo the changes (git stash) or ask for help.")
    res = subprocess.run(["git", "-C", str(ROOT), "pull", "--ff-only", "-q"], capture_output=True, text=True)
    if res.returncode != 0:
        raise Stop(f"git pull failed: {res.stderr.strip()[:300]}")


def newest_artifact(repo: str, name: str, http=None) -> dict | None:
    import requests
    http = http or requests
    r = http.get(f"{lr.API}/repos/{repo}/actions/artifacts", params={"name": name, "per_page": 20},
                 headers=lr._h(lr.token()), timeout=60)
    r.raise_for_status()
    live = [a for a in r.json().get("artifacts") or [] if not a.get("expired") and a.get("name") == name]
    return max(live, key=lambda a: a.get("updated_at") or "") if live else None


def safe_unzip(zpath: Path, dest: Path, week: str) -> int:
    """The kit's files into dest/<week>/ only; anything else in the archive is refused."""
    root = (dest / week).resolve()
    n = 0
    with zipfile.ZipFile(zpath) as z:
        for info in z.infolist():
            target = (dest / info.filename).resolve()
            if root != target and root not in target.parents:
                raise Stop(f"the kit holds {info.filename!r}, outside {week}/: refusing it")
        for info in z.infolist():
            if info.is_dir():
                continue
            target = dest / info.filename
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)
            n += 1
    return n


def fetch_kit(repo: str, week: str) -> None:
    from pipeline import local
    art = newest_artifact(repo, f"kit-week-{week}")
    if not art:
        raise Stop(f"GitHub has not prepared {week} for the Mac yet (no kit-week-{week}). {local.prepare_hint(week)}")
    week_art = newest_artifact(repo, f"week-{week}")
    if week_art and (week_art.get("created_at") or "") > (art.get("created_at") or ""):
        say(f"Note: a later GitHub run of {week} ({week_art.get('created_at')}) came after the kit "
            f"({art.get('created_at')}); the kit's script check below decides whether it still fits.")
    zpath = WORK / week / f"kit-{art['id']}.zip"
    zpath.parent.mkdir(parents=True, exist_ok=True)
    if not (zpath.exists() and zpath.stat().st_size == art.get("size_in_bytes")):
        import requests
        say(f"Downloading the kit ({art['size_in_bytes'] / 1e6:.1f} MB, made {art.get('created_at')})")
        with requests.get(f"{lr.API}/repos/{repo}/actions/artifacts/{art['id']}/zip", stream=True, timeout=600,
                          headers=lr._h(lr.token())) as r:
            r.raise_for_status()
            with open(zpath.with_suffix(".dl"), "wb") as out:
                for block in r.iter_content(1 << 20):
                    out.write(block)
        os.replace(zpath.with_suffix(".dl"), zpath)
    n = safe_unzip(zpath, ROOT / "output", week)
    say(f"Kit in output/{week}/ ({n} files)")
    why = local.kit_problem(ROOT / "output" / week, ROOT)
    if why:
        raise Stop(f"the kit cannot be used: {why}. {local.prepare_hint(week)}")


# ── The render ───────────────────────────────────────────────────────────────
def child_env(repo: str, mode: str, allow_fallbacks: bool, ff_dir: str | None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in PAID_KEYS and k not in ("FINAL_4K", "DRAFT", "NO_SPEND")}
    env.update(LOCAL_RENDER="1", GITHUB_REPOSITORY=repo, PYTHONUNBUFFERED="1",
               WHISPER_MODEL="medium", WHISPER_MODEL_EN="small.en")        # as weekly.yml's render job
    env["FINAL_4K" if mode == "final" else "DRAFT"] = "1"
    if allow_fallbacks:
        env["LOCAL_ALLOW_FALLBACKS"] = "1"
    if ff_dir:
        env["PATH"] = ff_dir + os.pathsep + env.get("PATH", "")
    return env


def run_logged(cmd: list[str], env: dict[str, str], log: Path) -> int:
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8") as fh:
        fh.write(f"\n=== {datetime.now(timezone.utc):%Y-%m-%d %H:%M:%SZ} {' '.join(cmd)}\n")
        p = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             bufsize=1)
        assert p.stdout is not None
        for line in p.stdout:
            sys.stdout.write(line)
            fh.write(line)
        return p.wait()


def probe_size(video: Path) -> tuple[int, int]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "csv=p=0:s=x", str(video)], capture_output=True, text=True).stdout.strip()
    try:
        w, h = out.split("x")
        return int(w), int(h)
    except ValueError:
        return 0, 0


def render(repo: str, week: str, mode: str, allow_fallbacks: bool) -> Path:
    out = ROOT / "output" / week
    ff = ffmpeg_dir()
    env = child_env(repo, mode, allow_fallbacks, ff)
    subprocess.run([sys.executable, "scripts/apply_reviewed.py", week], cwd=ROOT, env=env, check=True)
    started = time.time()
    say(f"Rendering {week} ({'4K final, 3840x2160' if mode == 'final' else 'draft, 1280x720'}) — this takes a while; "
        f"the Mac stays awake. Log: output/{week}/local_render.log")
    code = run_logged([sys.executable, "run_pipeline.py", "assemble", "--week", week], env, out / "local_render.log")
    mins = (time.time() - started) / 60
    if code != 0:
        err = out / "error.txt"
        why = err.read_text(encoding="utf-8").strip()[-1500:] if err.exists() else "see the log above"
        raise Stop(f"the render stopped after {mins:.0f} min:\n{why}")
    video = out / lr.VIDEO
    if not video.exists() or video.stat().st_mtime < started:
        raise Stop(f"the render ended without a new {lr.VIDEO}")
    if probe_size(video) != SIZES[mode]:
        raise Stop(f"{lr.VIDEO} is {probe_size(video)}, expected {SIZES[mode]}")
    (WORK / week).mkdir(parents=True, exist_ok=True)
    (WORK / week / "rendered.json").write_text(json.dumps({"mode": mode, "minutes": round(mins, 1),
                                                           "at": datetime.now(timezone.utc).isoformat()}))
    say(f"Rendered in {mins:.0f} min → {video} ({video.stat().st_size / 1e9:.2f} GB)")
    return video


# ── Upload ───────────────────────────────────────────────────────────────────
def ffmpeg_version() -> str:
    out = subprocess.run(["ffmpeg", "-hide_banner", "-version"], capture_output=True, text=True).stdout
    return out.splitlines()[0] if out else "?"


def upload(repo: str, week: str) -> None:
    out = ROOT / "output" / week
    video = out / lr.VIDEO
    rendered = WORK / week / "rendered.json"
    if not video.exists() or not rendered.exists() or json.loads(rendered.read_text()).get("mode") != "final":
        raise Stop(f"no finished 4K final of {week} on this Mac yet: run `python scripts/render_local.py {week}`")
    if probe_size(video) != SIZES["final"]:
        raise Stop(f"{video} is not 3840x2160")
    work = WORK / week / "upload"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    say("Packing the week's files (captions, thumbnail, Shorts, sources) and cutting the video into parts")
    tarball = lr.make_tarball(out, work / lr.TARBALL)
    files = []
    for f in (video, tarball):
        parts = lr.split(f, work)
        files.append({"name": f.name, "size": f.stat().st_size, "sha256": lr.sha256(f), "parts": parts})
    man = {"week": week, "files": files, "rendered_at": datetime.fromtimestamp(video.stat().st_mtime, timezone.utc).isoformat(),
           "machine": f"{platform.system()} {platform.machine()} {platform.mac_ver()[0] or platform.release()}",
           "ffmpeg": ffmpeg_version(), "python": platform.python_version(),
           "commit": subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
           "kit": json.loads((out / "local_kit.json").read_text(encoding="utf-8")) if (out / "local_kit.json").exists() else {}}
    (work / lr.MANIFEST).write_text(json.dumps(man, indent=2), encoding="utf-8")
    tok, tag = lr.token(), lr.tag_for(week)
    rel = lr.draft_release(repo, tag, tok, body=(
        f"The 4K final of {week}, rendered on the founder's Mac (scripts/render_local.py). A draft: not public. "
        f"weekly.yml publishes it with phase publish and local_video={tag}."))
    for a in rel.get("assets") or []:      # an older upload's manifest goes first: a half-done upload never looks done
        if a["name"] == lr.MANIFEST:
            lr.delete_asset(repo, a["id"], tok)
    rel = lr.find_release(repo, tag, tok) or rel
    total = sum(p["size"] for f in files for p in f["parts"])
    say(f"Uploading {total / 1e9:.2f} GB to the draft release {tag} (at 50 Mbit/s about {total * 8 / 50e6 / 60:.0f} min)")
    for f in files:
        for p in f["parts"]:
            t0 = time.time()
            lr.upload_asset(rel, work / p["name"], tok)
            say(f"  {p['name']}: {p['size'] / 1e6:.0f} MB in {time.time() - t0:.0f} s")
    lr.upload_asset(rel, work / lr.MANIFEST, tok)
    shutil.rmtree(work, ignore_errors=True)
    say(f"Uploaded to the draft release {tag}.")


# ── Publish ──────────────────────────────────────────────────────────────────
def publish(repo: str, week: str) -> None:
    from scripts import publish_guard, queued_runs
    tok, tag = lr.token(), lr.tag_for(week)
    rel = lr.find_release(repo, tag, tok)
    if not rel or lr.MANIFEST not in {a["name"] for a in rel.get("assets") or []}:
        raise Stop(f"no finished upload on {tag}: run `python scripts/render_local.py {week}` (or --upload-only) first")
    ok, why = publish_guard.verdict(publish_guard.main_releases(repo), week,
                                    publish_guard.own_video_ids(ROOT / "output" / week), again=False)
    if not ok:
        raise Stop(why)
    runs = [r for s in queued_runs.STATUSES for r in queued_runs.fetch(repo, s)]
    pending = queued_runs.pending_for(runs, week, self_id="")
    if pending:
        raise Stop("GitHub is still running or holding a run of this week; starting publish now could cancel it or "
                   "publish twice. Wait for it to finish, then run this again:\n" +
                   "\n".join(f"  {r.get('html_url')} ({r.get('display_title')}, {r.get('status')})" for r in pending))
    import requests
    r = requests.post(f"{lr.API}/repos/{repo}/actions/workflows/weekly.yml/dispatches", headers=lr._h(tok), timeout=60,
                      json={"ref": "main", "inputs": {"phase": "publish", "week": week, "local_video": tag}})
    if r.status_code != 204:
        raise Stop(f"GitHub refused to start publish (HTTP {r.status_code}): {r.text[:300]}")
    say(f"Publish started on GitHub with the Mac's video. Follow it at https://github.com/{repo}/actions "
        f"(weekly-roundup, \"publish week={week} local\"); the review issue gets the usual messages.")


# ── Self-check ───────────────────────────────────────────────────────────────
def self_check() -> int:
    probs = tool_problems()
    for p in probs:
        say(f"PROBLEM: {p}")
    if probs:
        return 1
    ff = ffmpeg_dir()
    if ff:
        os.environ["PATH"] = ff + os.pathsep + os.environ.get("PATH", "")
    say(f"ffmpeg: {ffmpeg_version()} ({ff})")
    import tempfile
    from pipeline.config import load_settings
    from pipeline.post import smoke
    cfg = load_settings()
    cfg.setdefault("visuals", {}).update(width=1280, height=720)
    t0 = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        try:
            smoke.run(cfg, Path(tmp) / "size_test")   # a card, an animation, the edit, labels, Arabic-capable captions
        except Exception as exc:  # noqa: BLE001
            say(f"PROBLEM: the test render failed: {exc}")
            return 1
    say(f"Test render (1280x720, 6 s through every pass): ok in {time.time() - t0:.0f} s")
    say("All set.")
    return 0


def keep_awake() -> None:
    """Runs this script again under `caffeinate -i` (macOS), so the Mac does not sleep during a long render."""
    if platform.system() == "Darwin" and not os.environ.get("RENDER_LOCAL_AWAKE") and shutil.which("caffeinate"):
        os.environ["RENDER_LOCAL_AWAKE"] = "1"
        os.execvp("caffeinate", ["caffeinate", "-i", sys.executable, *sys.argv])


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("week", nargs="?")
    ap.add_argument("--draft", action="store_true", help="1280x720 draft, no face clips, nothing uploaded")
    ap.add_argument("--publish", action="store_true", help="GitHub publishes the uploaded video")
    ap.add_argument("--upload-only", action="store_true", help="upload the finished final again, without rendering")
    ap.add_argument("--allow-fallbacks", action="store_true",
                    help="a shot that fails takes the house shot, as on GitHub, instead of stopping")
    ap.add_argument("--no-pull", action="store_true", help="do not update this folder from GitHub first")
    ap.add_argument("--self-check", action="store_true", help="check the tools and make a 6-second test render")
    a = ap.parse_args(argv)
    if a.self_check:
        return self_check()
    if not a.week or not WEEK_RE.match(a.week):
        ap.error("give the week's folder name, e.g. 2026-W50 or 2026-W50-en")
    week = a.week
    try:
        repo = repo_name()
        if a.publish:
            publish(repo, week)
            return 0
        if a.upload_only:
            upload(repo, week)
        else:
            keep_awake()
            probs = tool_problems()
            if probs:
                raise Stop("this Mac is not ready: " + "; ".join(probs))
            if not a.no_pull:
                git_pull()
            fetch_kit(repo, week)
            mode = "draft" if a.draft else "final"
            render(repo, week, mode, a.allow_fallbacks)
            if mode == "draft":
                say(f"\nNEXT: watch output/{week}/{lr.VIDEO}. The draft is not uploaded.")
                return 0
            upload(repo, week)
        say(f"\nNEXT: watch output/{week}/{lr.VIDEO} on this Mac. When it is right, run:\n"
            f"    python scripts/render_local.py {week} --publish")
        return 0
    except Stop as exc:
        say(f"\nSTOPPED: {exc}")
        return 1
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 — one plain line on top of the traceback
        say(f"\nSTOPPED by an unexpected error: {type(exc).__name__}: {str(exc)[:500]}")
        raise


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
