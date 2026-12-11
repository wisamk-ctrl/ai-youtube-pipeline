"""Face clips straight from HeyGen's API, so an episode renders with the presenter and no chat session
(founder 2026-11-23). Until now each face clip was made by hand through the HeyGen connector.

POST https://api.heygen.com/v3/videos   {"type": "image", "image": {"type": "url", "url"}, "audio_url", ...}
GET  https://api.heygen.com/v3/videos/{id}  → data.status (pending | processing | completed | failed), data.video_url
GET  https://api.heygen.com/v3/users/me     → data.wallet.remaining_balance (USD, prepaid, apart from the plan credits)

Each clip costs money by the second (measured 2026-11-23: $0.40 for 10.06 s). So: a clip is asked for once (the
Idempotency-Key is the picture and the sound), every finished clip is written to voice.yaml at once, and nothing
is started when the wallet cannot cover the whole episode. `video_url` is a signed link that expires: since
2026-12-09 each clip is copied once to the week's voice-<week> release and listed in faces.yaml (face_week), so it is
never bought twice; only a clip from before that, whose link is older than `face_link_days`, is made again.
"""
from __future__ import annotations

import hashlib
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import requests
from pipeline import spend

log = logging.getLogger(__name__)
BASE = "https://api.heygen.com"


class WalletShort(RuntimeError):
    """The API wallet cannot cover the episode's face clips: nothing was started."""


def balance(key: str, http=requests) -> float | None:
    """The API wallet in USD, or None when it cannot be read (another billing type, a refused key)."""
    r = http.get(f"{BASE}/v3/users/me", timeout=60, headers={"X-Api-Key": key, "Accept": "application/json"})
    if r.status_code != 200:
        return None
    w = ((r.json() or {}).get("data") or {}).get("wallet") or {}
    return float(w["remaining_balance"]) if w.get("currency") == "usd" and w.get("remaining_balance") is not None else None


def cost(seconds: float, cfg: dict[str, Any]) -> float:
    return seconds * float(cfg["video"]["heygen"].get("face_usd_per_second", 0.10))


def make_face(image_url: str, audio_url: str, key: str, http=requests, sleep: Callable[[float], None] = time.sleep,
              wait_s: int = 1800, every_s: int = 20, engine: str | None = None, usd: float | None = None) -> str:
    """One face clip: the still picture speaking the sound file. Returns the finished clip's link.
    `engine` names HeyGen's model (heygen-avatar-6); left out, HeyGen uses Avatar IV. `usd` is the clip's expected
    price, counted against the run's HeyGen cap (face_week counts it itself before calling)."""
    spend.guard("HeyGen face clip")
    from pipeline import budget
    budget.heygen_spend(usd or 0.0, "HeyGen face clip")
    h = {"X-Api-Key": key, "Accept": "application/json"}
    once = "face-" + hashlib.sha256(f"{image_url}|{audio_url}{'|' + engine if engine else ''}".encode("utf-8")).hexdigest()[:40]
    r = http.post(f"{BASE}/v3/videos", timeout=120, headers={**h, "Content-Type": "application/json", "Idempotency-Key": once},
                  json={"type": "image", "image": {"type": "url", "url": image_url}, "audio_url": audio_url,
                        "resolution": "1080p", "aspect_ratio": "auto", "title": "AI This Week face clip",
                        **({"engine": {"type": engine}} if engine else {})})
    if r.status_code != 200:
        raise RuntimeError(f"HeyGen face clip: HTTP {r.status_code}: {str(r.text)[:300]}")
    vid = ((r.json() or {}).get("data") or {}).get("video_id")
    if not vid:
        raise RuntimeError(f"HeyGen face clip: no video_id in the answer: {str(r.text)[:300]}")
    for _ in range(max(1, wait_s // every_s)):
        sleep(every_s)
        g = http.get(f"{BASE}/v3/videos/{vid}", timeout=60, headers=h)
        d = ((g.json() or {}).get("data") or {}) if g.status_code == 200 else {}
        if d.get("status") == "completed" and d.get("video_url"):
            return str(d["video_url"])
        if d.get("status") == "failed":
            raise RuntimeError(f"HeyGen face clip {vid}: failed ({d.get('failure_code')}: {d.get('failure_message')})")
    raise RuntimeError(f"HeyGen face clip {vid}: not ready after {wait_s} s")


def face_key(entry: dict[str, Any], image: str, engine: str | None) -> str:
    """What a face clip is: the line's text (its text_sha, the same key that keeps its audio), the picture and the
    engine. Founder 2026-12-09: keyed on the audio link, any re-voice of an unchanged line bought a new face."""
    what = str(entry.get("text_sha") or entry.get("audio") or "")
    return hashlib.sha256(f"{what}|{image}|{engine or ''}".encode("utf-8")).hexdigest()[:20]


def store_path(voice: Path) -> Path:
    return voice.parent / "faces.yaml"


def keep_clip(url: str, dest: Path, tag: str) -> str | None:
    """Downloads a finished clip once and puts it on the week's release, so it never expires and is never bought
    again. Returns the release link, or None when it could not be kept (the signed link is used as before)."""
    from pipeline.video import store
    try:
        r = requests.get(url, timeout=600)
        r.raise_for_status()
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(r.content)
        return store.upload([dest], tag)[dest.name]
    except Exception as exc:  # noqa: BLE001 — the clip is paid for and in voice.yaml; only its copy failed
        log.warning("Face clip %s not copied to the release: %s", dest.name, str(exc)[:200])
        return None


def pending_seconds(entries: dict[str, dict[str, Any]], chunks: list[dict[str, Any]], cfg: dict[str, Any],
                    raw_base: str, voice: Path, now: datetime | None = None, store_fn=None) -> float:
    """Seconds of face clips this render would buy: face chunks whose clip is neither in the week's face store
    nor a fresh link in voice.yaml. `entries` holds each chunk's voice entry (or its estimate: text_sha, duration)."""
    from pipeline.video import store
    h = cfg["video"]["heygen"]
    image = f"{raw_base.rstrip('/')}/{str(h.get('face_image') or '').lstrip('/')}"
    st = (store_fn or store.load)(store_path(voice), f"voice-{voice.parent.name}")
    now = now or datetime.now(timezone.utc)
    oldest = (now - timedelta(days=float(h.get("face_link_days", 5)))).strftime("%Y-%m-%dT%H:%M:%SZ")
    total = 0.0
    for c in chunks:
        e = entries.get(c["id"])
        if c["role"] != "face" or not isinstance(e, dict):
            continue
        if face_key(e, image, h.get("face_engine")) in st:
            continue
        if e.get("video") and str(e.get("video_at") or "9") >= oldest:
            continue
        total += float(e.get("duration") or 0)
    return total


def face_week(voice: Path, chunks: list[dict[str, Any]], cfg: dict[str, Any], raw_base: str, key: str | None = None,
              balance_fn: Callable[[str], float | None] = balance, make_fn: Callable[[str, str, str], str] = make_face,
              now: datetime | None = None, keep_fn: Callable[[str, Path, str], str | None] | None = None,
              store_fn=None, upload_fn=None) -> list[str]:
    """Add a presenter clip to every face chunk of an automatic voice.yaml that has none. Returns the ids it made.
    Raises WalletShort before spending when the wallet is too low.

    Founder 2026-12-09 ("never pay twice"): every clip bought is copied once to the week's voice-<week> release and
    listed in the week's face store (faces.yaml, also on the release), keyed by the line's text, the picture and the
    engine. A later run takes it from there, whatever happened to the audio link or to the signed HeyGen link, which
    expires: a clip is only bought again when its line, the picture or the engine changed. A clip from before the
    store with a fresh link is copied to the release now; only an expired one is bought again."""
    import yaml
    from pipeline import budget
    from pipeline.video import store
    from pipeline import local
    # Founder 2026-12-11: the key is asked for only when a clip must be bought (below); kept clips are attached
    # without one, which is how the founder's Mac renders (no keys there).
    key = key or os.environ.get("HEYGEN_API_KEY", "")
    h = cfg["video"]["heygen"]
    if not h.get("face_image"):
        raise RuntimeError("video.heygen.face_image is not set")
    keep_fn = keep_fn or (lambda url, dest, tag: keep_clip(url, dest, tag))
    now = now or datetime.now(timezone.utc)
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    oldest = (now - timedelta(days=float(h.get("face_link_days", 5)))).strftime("%Y-%m-%dT%H:%M:%SZ")
    text = voice.read_text(encoding="utf-8")
    data = yaml.safe_load(text) or {}
    head = "".join(line + "\n" for line in text.splitlines() if line.startswith("#"))
    image = f"{raw_base.rstrip('/')}/{str(h['face_image']).lstrip('/')}"
    engine = h.get("face_engine") or None
    tag = f"voice-{voice.parent.name}"
    sf = store_path(voice)
    st = (store_fn or store.load)(sf, tag)
    work = voice.parent / "faces"

    def save() -> None:
        voice.write_text(head + yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
        store.save(sf, st, tag, upload_fn)

    todo, changed = [], False
    for c in chunks:
        e = data.get(c["id"])
        if c["role"] != "face" or not isinstance(e, dict):
            continue
        fk = face_key(e, image, engine)
        if fk in st:      # bought before (this run or an earlier one): never again
            if e.get("video") != st[fk]["video"]:
                e.update(video=st[fk]["video"], video_at=st[fk].get("at") or stamp)
                changed = True
            continue
        if e.get("video") and str(e.get("video_at") or "9") >= oldest:
            kept = keep_fn(str(e["video"]), work / f"face-{fk}.mp4", tag)   # a fresh clip from before the store
            if kept:
                st[fk] = {"video": kept, "at": stamp, "text_sha": e.get("text_sha"), "seconds": e.get("duration")}
                e.update(video=kept, video_at=stamp)
                changed = True
            continue
        todo.append(c["id"])
    if changed:
        save()
    if not todo:
        return []
    if not key:
        if local.on():
            secs = sum(float(data[i].get("duration") or 0) for i in todo)
            local.needs_purchase(f"{len(todo)} HeyGen face clip(s) ({', '.join(todo)}, about {secs:.0f} s, "
                                 f"${cost(secs, cfg):.2f})", voice.parent.name)
        raise RuntimeError("HEYGEN_API_KEY is not set: the face clips cannot be made automatically")
    need = cost(sum(float(data[i].get("duration") or 0) for i in todo), cfg) * float(h.get("face_budget_margin", 1.25))
    have = balance_fn(key)
    if have is not None and have < need:
        raise WalletShort(f"HeyGen's API wallet holds ${have:.2f}; the {len(todo)} face clips need about ${need:.2f}. "
                          "Top it up at app.heygen.com (API), or make the face clips from chat.")
    made, how = [], {"engine": engine} if engine else {}
    for i in todo:
        secs = float(data[i].get("duration") or 0)
        budget.heygen_spend(cost(secs, cfg), f"the face clip {i}")
        url = make_fn(image, data[i]["audio"], key, **how)
        fk = face_key(data[i], image, engine)
        kept = keep_fn(url, work / f"face-{fk}.mp4", tag)
        data[i].update(video=kept or url, video_at=stamp)
        if kept:
            st[fk] = {"video": kept, "at": stamp, "text_sha": data[i].get("text_sha"), "seconds": secs}
        save()   # paid: keep it
        made.append(i)
        log.info("Face clip %s made (%.1f s)%s", i, secs, "" if kept else " (not copied to the release: its link expires)")
    return made
