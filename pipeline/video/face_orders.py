"""Presenter clips paid from HeyGen's PLAN credits instead of the prepaid API wallet, asked for each time (founder
2026-12-28: "I want to be asked"). docs/FACE_ORDERS.md.

Only HeyGen's connector inside a Claude session can spend plan credits; the API key on GitHub cannot. Nothing here runs
by itself:

1. Claude tells the founder how many credits the missing clips need. After a yes the render is started with that number
   (weekly.yml input `face_credits`). Without it no order is written and the clips are paid from the wallet, as before.
2. The render writes orders/<week>.json on the branch `face-orders`: one entry a missing clip, and the approved credits.
3. The Claude session runs `python scripts/face_orders.py claim <week> <credits>`, makes each clip through the
   connector, and records its HeyGen video id with `made`. delivered/<week>.json holds it.
4. The render, which has been waiting, reads the finished clips with the API key (the same HeyGen account) and keeps
   them like any clip it bought itself. If one is missing at the end it stops: a yes for credits is no yes for the wallet.

Every write names the version it replaces (GitHub's contents API, or git in a session, refuses a stale one), so two
sessions can never both claim an order and pay for it twice. The branch is public: it holds public links and video ids,
never a key or a signed link."""
from __future__ import annotations

import base64
import json
import logging
import math
import os
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import requests

log = logging.getLogger(__name__)
BRANCH = "face-orders"
ROOT = Path(__file__).resolve().parents[2]
CLAIM_MINUTES = 30         # a clip taken by a session but not made within this is given up
MAX_SECONDS = 150.0        # one order: an episode has about 54 s of face, so more than this is a mistake
KINDS = ("orders", "delivered")


class Refused(RuntimeError):
    """GitHub refused the write: someone else changed the file first."""


def repo() -> str:
    return os.environ.get("GITHUB_REPOSITORY", "wisamk-ctrl/ai-youtube-pipeline")


def api(method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, Any]:
    """(status, JSON) from GitHub's contents API in a workflow; the same answers from git in a Claude session, which may
    push but not write through that API."""
    token = os.environ.get("GH_TOKEN", "")
    if not (os.environ.get("GITHUB_ACTIONS") and token):
        return git_api(method, path, body)
    r = requests.request(method, f"https://api.github.com/{path}", json=body, timeout=60, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
    return r.status_code, r.json() if r.content else {}


def git_api(method: str, path: str, body: dict[str, Any] | None = None, cwd: str | Path = ROOT) -> tuple[int, Any]:
    """The contents calls this module makes, done with git: a file's version is its blob, and a push that is not on top of
    the branch is refused, so a stale write fails here too. Never touches the checked-out files."""
    name = path.split("/contents/", 1)[1].split("?")[0]

    def git(*args: str, data: bytes | None = None, **env: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], cwd=cwd, input=data, capture_output=True, timeout=120, env={**os.environ, **env})

    def ok(p: subprocess.CompletedProcess) -> str:
        if p.returncode:
            raise RuntimeError(f"git {p.args[1]}: {p.stderr.decode()[:200]}")
        return p.stdout.decode().strip()

    for _ in range(4):
        ok(git("fetch", "-q", "origin", f"+refs/heads/{BRANCH}:refs/face-orders"))
        tip = ok(git("rev-parse", "refs/face-orders"))
        found = git("rev-parse", "-q", "--verify", f"{tip}:{name}")
        sha = found.stdout.decode().strip() if not found.returncode else None
        if method == "GET":
            if not sha:
                return 404, {}
            if ok(git("cat-file", "-t", sha)) == "tree":
                return 200, [{"name": n} for n in ok(git("ls-tree", "--name-only", sha)).splitlines()]
            return 200, {"sha": sha, "content": base64.b64encode(git("cat-file", "blob", sha).stdout).decode()}
        assert body
        if body.get("sha") != sha:
            return 409, {}
        who = {f"GIT_{r}_{k}": v for r in ("AUTHOR", "COMMITTER")
               for k, v in (("NAME", "face-orders"), ("EMAIL", "bot@users.noreply.github.com"))}
        with tempfile.TemporaryDirectory() as tmp:
            index = {"GIT_INDEX_FILE": f"{tmp}/index"}
            ok(git("read-tree", tip, **index))
            blob = ok(git("hash-object", "-w", "--stdin", data=base64.b64decode(body["content"])))
            ok(git("update-index", "--add", "--cacheinfo", f"100644,{blob},{name}", **index))
            commit = ok(git("commit-tree", ok(git("write-tree", **index)), "-p", tip, "-m", body["message"], **who))
        push = git("push", "-q", "origin", f"{commit}:refs/heads/{BRANCH}")
        if not push.returncode:
            return 200, {}
        why = push.stderr.decode()
        if not any(w in why for w in ("fetch first", "non-fast-forward", "cannot lock ref", "stale info")):
            raise RuntimeError(f"push to {BRANCH} refused: {why[:200]}")
    return 409, {}          # the branch kept moving: the next run tries again


def read(kind: str, week: str, api_fn: Callable = api) -> tuple[dict[str, Any], str | None]:
    """The file and its version; ({}, None) when there is none."""
    code, d = api_fn("GET", f"repos/{repo()}/contents/{kind}/{week}.json?ref={BRANCH}")
    if code == 404:
        return {}, None
    if code != 200:
        raise RuntimeError(f"{kind}/{week}.json: GitHub HTTP {code}")
    return json.loads(base64.b64decode(d["content"]).decode("utf-8")), d["sha"]


def write(kind: str, week: str, data: dict[str, Any], sha: str | None, api_fn: Callable = api) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    code, d = api_fn("PUT", f"repos/{repo()}/contents/{kind}/{week}.json", {
        "message": f"{kind}: {week}", "branch": BRANCH, "content": base64.b64encode(text.encode("utf-8")).decode(),
        **({"sha": sha} if sha else {})})
    if code in (409, 422):
        raise Refused(f"{kind}/{week}.json changed meanwhile")
    if code not in (200, 201):
        raise RuntimeError(f"{kind}/{week}.json not written: GitHub HTTP {code} {str(d)[:160]}")


def weeks(api_fn: Callable = api) -> list[str]:
    code, d = api_fn("GET", f"repos/{repo()}/contents/orders?ref={BRANCH}")
    return sorted(x["name"][:-5] for x in d if x["name"].endswith(".json")) if code == 200 else []


def fault(clip: dict[str, Any], image: str) -> str | None:
    """Why a clip must not be made: only our own picture, our own released audio and the known settings are paid for."""
    base = f"https://github.com/{repo()}/releases/download/"
    if clip.get("image") != image:
        return "not the presenter picture in the settings"
    if not str(clip.get("audio") or "").startswith(base) or ".." in str(clip["audio"]):
        return "the audio is not on this repository's releases"
    if clip.get("engine") not in ("heygen-avatar-6", "heygen-avatar-6-turbo") or clip.get("size") not in ("1080p", "2k"):
        return "unknown engine or size"
    if not 0 < float(clip.get("seconds") or 0) <= 60:
        return "no length, or over 60 s"
    return None


def stamp(now: datetime | None = None) -> str:
    return (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")


def age_minutes(at: str, now: datetime | None = None) -> float:
    then = datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return ((now or datetime.now(timezone.utc)) - then).total_seconds() / 60


# ---- the Claude session's side (scripts/face_orders.py)

def claim(week: str, approved: int, image: str, api_fn: Callable = api, now: datetime | None = None,
          max_age_min: float = 40) -> list[dict[str, Any]]:
    """The clips of this week's order to make now, marked as taken before anything is paid. `approved`: the credits the
    founder said yes to; it must be the number the render was started with, and must cover the order."""
    order, _ = read("orders", week, api_fn)
    if not order.get("open") or age_minutes(order["at"], now) > max_age_min:
        log.error("%s: no open order", week)
        return []
    clips = order.get("clips") or []
    secs = sum(float(c.get("seconds") or 0) for c in clips)
    if approved != order.get("approved") or credits(secs) > approved or secs > MAX_SECONDS:
        log.error("%s: the order needs %d credits, the render was started with %s, you gave %d: ask the founder", week,
                  credits(secs), order.get("approved"), approved)
        return []
    done, sha = read("delivered", week, api_fn)
    mine = []
    for c in clips:
        if c["key"] in done:       # made, failed or taken by another session: never twice
            continue
        why = fault(c, image)
        done[c["key"]] = {"failed": why, "at": stamp(now)} if why else {"claimed": stamp(now)}
        if not why:
            mine.append({**c, "week": week})
    try:
        write("delivered", week, done, sha, api_fn)
    except Refused:
        log.warning("%s: another session took this order", week)
        return []
    return mine


def report(week: str, key: str, entry: dict[str, Any], api_fn: Callable = api, tries: int = 4) -> None:
    """Records one clip's HeyGen video id (or why it failed) at once, before the next one is made."""
    for n in range(tries):
        done, sha = read("delivered", week, api_fn)
        done[key] = {**(done.get(key) or {}), **entry, "at": stamp()}
        try:
            return write("delivered", week, done, sha, api_fn)
        except Refused:
            if n == tries - 1:
                raise


# ---- the render's side (faces.face_week)

def credits(seconds: float) -> int:
    """Plan credits for `seconds` of face, rounded up (measured 2026-12-28 in 2K: 5 credits for 5.2 s and for 5.5 s)."""
    return math.ceil(seconds)


def approved() -> int:
    """The plan credits the founder said yes to for this run (weekly.yml input `face_credits`); 0 = none."""
    text = os.environ.get("FACE_APPROVED_CREDITS", "").strip()
    return int(text) if text.isdigit() else 0


def enabled(week: str) -> bool:
    """Order this week's clips on plan credits? Only a full episode on GitHub that was started with approved credits."""
    return (approved() > 0 and bool(os.environ.get("GITHUB_ACTIONS")) and bool(os.environ.get("GH_TOKEN"))
            and "-brk-" not in week and "-short-" not in week)


def too_few(seconds: float) -> str | None:
    """Why the approved credits do not cover the clips, or None."""
    need = credits(seconds)
    if need <= approved():
        return None
    return (f"the missing face clips need about {need} HeyGen plan credits and {approved()} were approved. Ask the founder, "
            f"then run it again with face_credits={need}")


def link(video_id: str, key: str, http=requests) -> tuple[str, str]:
    """(status, link or reason) of a HeyGen clip."""
    r = http.get(f"https://api.heygen.com/v3/videos/{video_id}", timeout=60, headers={"X-Api-Key": key, "Accept": "application/json"})
    d = ((r.json() or {}).get("data") or {}) if r.status_code == 200 else {}
    if d.get("status") == "completed" and d.get("video_url"):
        return "completed", str(d["video_url"])
    if d.get("status") == "failed" or r.status_code in (401, 403, 404):
        return "failed", str(d.get("failure_message") or f"HTTP {r.status_code}")
    return "waiting", ""


def fetch(week: str, clips: list[dict[str, Any]], key: str, keep: Callable[[str, str], None], wait_min: float = 45,
          api_fn: Callable = api, link_fn: Callable = link, sleep: Callable[[float], None] = time.sleep,
          clock: Callable[[], float] = time.monotonic) -> list[str]:
    """Orders `clips`, waits, and hands each finished one to keep(clip key, link). Returns the keys received. Never raises:
    whatever is missing at the end is the caller's to report."""
    got: list[str] = []
    try:
        old, sha = read("orders", week, api_fn)
        write("orders", week, {"week": week, "at": stamp(), "open": True, "approved": approved(), "clips": clips}, sha, api_fn)
        log.info("Face clips: %d ordered on HeyGen plan credits (%.0f s); waiting up to %.0f min for the Claude session",
                 len(clips), sum(float(c["seconds"]) for c in clips), wait_min)
        want, end = {c["key"] for c in clips}, clock() + wait_min * 60
        last = end + (CLAIM_MINUTES + 10) * 60
        while want and clock() < end:
            try:
                done, _ = read("delivered", week, api_fn)
            except Exception as exc:  # noqa: BLE001 — a hiccup in one look, not the end of the wait
                log.warning("Face orders not readable (%s); looking again", str(exc)[:120])
                done = {}
            busy = False           # being made right now: worth waiting past the limit, or it is paid twice
            for k in sorted(want):
                d = done.get(k) or {}
                if d.get("failed"):
                    state, value = "failed", str(d["failed"])
                elif d.get("video_id"):
                    state, value = link_fn(d["video_id"], key)
                elif d.get("claimed") and age_minutes(d["claimed"]) > CLAIM_MINUTES:
                    state, value = "failed", "taken by a session but not made"
                else:
                    state, value = "waiting", ""
                    busy = busy or bool(d.get("claimed"))
                busy = busy or (state == "waiting" and bool(d.get("video_id")))
                if state == "completed":
                    keep(k, value)
                    got.append(k)
                    want.discard(k)
                elif state == "failed":
                    log.warning("Face clip %s not made on plan credits: %s", k, value[:200])
                    want.discard(k)
            if busy:
                end = max(end, min(clock() + 120, last))
            if want:
                sleep(30)
        done_order, sha = read("orders", week, api_fn)
        write("orders", week, {**done_order, "open": False}, sha, api_fn)
    except Exception as exc:  # noqa: BLE001 — the caller says what is missing
        log.warning("Face orders on plan credits stopped: %s", str(exc)[:200])
    log.info("Face clips from plan credits: %d of %d", len(got), len(clips))
    return got
