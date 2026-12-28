"""Presenter clips paid from HeyGen's PLAN credits instead of the prepaid API wallet (founder 2026-12-28).

Only HeyGen's connector inside a Claude session can spend plan credits; the API key on GitHub cannot. So the render
orders its clips and a scheduled Claude task makes them (docs/FACE_ORDERS.md):

1. The render (faces.face_week) writes orders/<week>.json on the branch `face-orders`: one entry a missing clip.
2. The task runs `python scripts/face_orders.py claim`, makes each clip through the connector, and records its HeyGen
   video id with `made`. delivered/<week>.json holds it.
3. The render, which has been waiting, reads the finished clip with the API key (both are the same HeyGen account) and
   keeps it like any clip it bought itself. What is not delivered in time is bought from the wallet, as before.

Every write names the version it replaces (GitHub's contents API refuses a stale one), so two tasks can never both claim
an order and pay for it twice. The branch is public: it holds public links and video ids, never a key or a signed link."""
from __future__ import annotations

import base64
import json
import logging
import os
import subprocess
import time
from datetime import datetime, timezone
from typing import Any, Callable

import requests

log = logging.getLogger(__name__)
BRANCH = "face-orders"
CLAIM_MINUTES = 30         # a clip taken by the task but not made within this is given up: the task died
MAX_SECONDS = 150.0        # one order: an episode has about 54 s of face, so more than this is a mistake
KINDS = ("orders", "delivered")


class Refused(RuntimeError):
    """GitHub refused the write: someone else changed the file first."""


def repo() -> str:
    return os.environ.get("GITHUB_REPOSITORY", "wisamk-ctrl/ai-youtube-pipeline")


def api(method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, Any]:
    """(status, JSON) from GitHub: with GH_TOKEN in a workflow, through the signed-in gh in a Claude session."""
    token = os.environ.get("GH_TOKEN", "")
    if os.environ.get("GITHUB_ACTIONS") and token:
        r = requests.request(method, f"https://api.github.com/{path}", json=body, timeout=60, headers={
            "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"})
        return r.status_code, r.json() if r.content else {}
    p = subprocess.run(["gh", "api", "-i", "-X", method, path, *(["--input", "-"] if body else [])],
                       input=json.dumps(body) if body else None, capture_output=True, text=True, timeout=90)
    head, _, rest = p.stdout.replace("\r\n", "\n").partition("\n\n")
    parts = head.split()
    if len(parts) < 2 or not parts[1].isdigit():
        raise RuntimeError(f"gh api {path}: {(p.stderr or p.stdout)[:200]}")
    return int(parts[1]), json.loads(rest) if rest.strip() else {}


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


# ---- the task's side (scripts/face_orders.py)

def claim(image: str, api_fn: Callable = api, now: datetime | None = None, max_age_min: float = 70) -> list[dict[str, Any]]:
    """The clips to make now, marked as taken before anything is paid. An order the render no longer waits for is left."""
    out = []
    for week in weeks(api_fn):
        order, _ = read("orders", week, api_fn)
        if not order.get("open") or age_minutes(order["at"], now) > max_age_min:
            continue
        clips = order.get("clips") or []
        if sum(float(c.get("seconds") or 0) for c in clips) > MAX_SECONDS:
            log.error("%s: the order is over %.0f s of face, refused", week, MAX_SECONDS)
            continue
        done, sha = read("delivered", week, api_fn)
        mine = []
        for c in clips:
            if c["key"] in done:       # made, failed or taken by another run: never twice
                continue
            why = fault(c, image)
            done[c["key"]] = {"failed": why, "at": stamp(now)} if why else {"claimed": stamp(now)}
            if not why:
                mine.append({**c, "week": week})
        if not mine and sha is None and not done:
            continue
        try:
            write("delivered", week, done, sha, api_fn)
        except Refused:
            log.warning("%s: another run took this order", week)
            continue
        out += mine
    return out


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

def enabled(cfg: dict[str, Any], week: str) -> bool:
    """Plan credits for this week's clips? Full episodes on GitHub only: a breaking Short cannot wait for the task."""
    return (cfg["video"]["heygen"].get("face_pay") == "plan" and bool(os.environ.get("GITHUB_ACTIONS"))
            and bool(os.environ.get("GH_TOKEN")) and "-brk-" not in week and "-short-" not in week)


def link(video_id: str, key: str, http=requests) -> tuple[str, str]:
    """(status, link or reason) of a HeyGen clip."""
    r = http.get(f"https://api.heygen.com/v3/videos/{video_id}", timeout=60, headers={"X-Api-Key": key, "Accept": "application/json"})
    d = ((r.json() or {}).get("data") or {}) if r.status_code == 200 else {}
    if d.get("status") == "completed" and d.get("video_url"):
        return "completed", str(d["video_url"])
    if d.get("status") == "failed" or r.status_code in (401, 403, 404):
        return "failed", str(d.get("failure_message") or f"HTTP {r.status_code}")
    return "waiting", ""


def fetch(week: str, clips: list[dict[str, Any]], key: str, keep: Callable[[str, str], None], wait_min: float = 75,
          api_fn: Callable = api, link_fn: Callable = link, sleep: Callable[[float], None] = time.sleep,
          clock: Callable[[], float] = time.monotonic) -> list[str]:
    """Orders `clips`, waits, and hands each finished one to keep(clip key, link). Returns the keys received. Never raises:
    whatever is missing at the end is the caller's to buy from the wallet."""
    got: list[str] = []
    try:
        old, sha = read("orders", week, api_fn)
        write("orders", week, {"week": week, "at": stamp(), "open": True, "clips": clips}, sha, api_fn)
        log.info("Face clips: %d ordered on HeyGen plan credits (%.0f s); waiting up to %.0f min for the Claude task",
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
                    state, value = "failed", "taken by the task but not made"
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
    except Exception as exc:  # noqa: BLE001 — the wallet is the way back
        log.warning("Face orders on plan credits stopped: %s", str(exc)[:200])
    log.info("Face clips from plan credits: %d of %d", len(got), len(clips))
    return got
