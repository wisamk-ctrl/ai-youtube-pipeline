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

Since 2026-12-11 a clip is also shared across episodes (the `voice-shared` release, faces_shared.yaml): a recurring
face line, such as the standing host introduction, was bought again every week (text 8c244d0c, chunk 03-face, three
episodes). The shared key is the weekly one (the line's text_sha, the picture's link, the engine) plus the picture's
own bytes, the voice that spoke the line (`voice_sig`, written by the voice step) and the clip format, so only a truly
identical clip is reused; it is reused with the very audio it was made from, so the lips still match.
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
ROOT = Path(__file__).resolve().parents[2]
SHARED_TAG = "voice-shared"     # the face clips every episode can use (2026-12-11)
HD = "1080p"
FACE_FORMAT = f"{HD}|auto"      # resolution and aspect ratio of a clip in the shared store: another format is another clip


class WalletShort(RuntimeError):
    """The API wallet cannot cover the episode's face clips: nothing was started."""


def balance(key: str, http=requests) -> float | None:
    """The API wallet in USD, or None when it cannot be read (another billing type, a refused key)."""
    r = http.get(f"{BASE}/v3/users/me", timeout=60, headers={"X-Api-Key": key, "Accept": "application/json"})
    if r.status_code != 200:
        return None
    w = ((r.json() or {}).get("data") or {}).get("wallet") or {}
    return float(w["remaining_balance"]) if w.get("currency") == "usd" and w.get("remaining_balance") is not None else None


def resolution(cfg: dict[str, Any], week: str | None) -> str:
    """The size a NEW face clip is bought in (founder 2026-12-28, after a side-by-side test): `face_resolution` (2k) for a
    full episode, 1080p for a Short, where nobody sees the difference. A clip already bought is kept at its own size."""
    if not week or "-brk-" in week or "-short-" in week:
        return HD
    return str(cfg["video"]["heygen"].get("face_resolution") or HD)


def cost(seconds: float, cfg: dict[str, Any], week: str | None = None) -> float:
    """What new face clips cost: at the 1080p price, or for a `week` that buys 2K at the 2K price."""
    h = cfg["video"]["heygen"]
    hd = float(h.get("face_usd_per_second", 0.10))
    return seconds * (hd if resolution(cfg, week) == HD else float(h.get("face_usd_per_second_2k", hd * 1.45)))


def make_face(image_url: str, audio_url: str, key: str, http=requests, sleep: Callable[[float], None] = time.sleep,
              wait_s: int = 1800, every_s: int = 20, engine: str | None = None, usd: float | None = None,
              motion: str | None = None, size: str = HD) -> str:
    """One face clip: the still picture speaking the sound file. Returns the finished clip's link.
    `engine` names HeyGen's model (heygen-avatar-6); left out, HeyGen uses Avatar IV. `usd` is the clip's expected
    price, counted against the run's HeyGen cap (face_week counts it itself before calling). `motion` is HeyGen's
    motion_prompt: how the presenter moves (motion_notes). `size` is 1080p or 2k (resolution)."""
    spend.guard("HeyGen face clip")
    from pipeline import budget
    budget.heygen_spend(usd or 0.0, "HeyGen face clip")
    h = {"X-Api-Key": key, "Accept": "application/json"}
    once = "face-" + hashlib.sha256(f"{image_url}|{audio_url}{'|' + engine if engine else ''}{'|' + motion if motion else ''}{'|' + size if size != HD else ''}".encode("utf-8")).hexdigest()[:40]
    r = http.post(f"{BASE}/v3/videos", timeout=120, headers={**h, "Content-Type": "application/json", "Idempotency-Key": once},
                  json={"type": "image", "image": {"type": "url", "url": image_url}, "audio_url": audio_url,
                        "resolution": size, "aspect_ratio": "auto", "title": "AI This Week face clip",
                        **({"engine": {"type": engine}} if engine else {}),
                        **({"motion_prompt": motion} if motion else {})})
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
    motion = f"|{entry['motion']}" if entry.get("motion") else ""     # a new motion note is a new clip
    return hashlib.sha256(f"{what}|{image}|{engine or ''}{motion}".encode("utf-8")).hexdigest()[:20]


def motion_notes(entries: dict[str, Any], voice: Path, root: Path | None = None) -> None:
    """Puts each line of reviewed/<week>/face_motion.yaml (chunk id: how the presenter moves) on its voice entry, and
    takes off one that is gone. A clip with a wrong gesture is remade alone this way (S2 ep 2, 2026-12-24: four
    fingers held up on "Three institutions"); the other clips keep their key and are not bought again."""
    import yaml
    f = (root or ROOT) / "reviewed" / voice.parent.name / "face_motion.yaml"
    notes = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}) if f.is_file() else {}
    for i, e in entries.items():
        if not isinstance(e, dict):
            continue
        note = " ".join(str(notes.get(i) or "").split())
        if note == str(e.get("motion") or ""):
            continue
        for k in ("motion", "video", "video_at"):     # the clip on the entry was made with the other motion
            e.pop(k, None)
        if note:
            e["motion"] = note


def store_path(voice: Path) -> Path:
    return voice.parent / "faces.yaml"


def shared_path(voice: Path) -> Path:
    """The local copy of the cross-episode face store (its release copy is on `voice-shared`)."""
    return voice.parent / "faces_shared.yaml"


def picture_id(cfg: dict[str, Any], root: Path | None = None) -> str | None:
    """The face picture's own bytes (sha256), so a new picture under the same file name is a new clip. None when the
    picture is not in the checkout, or sharing is turned off (`video.heygen.face_shared: false`): nothing is shared."""
    h = cfg["video"]["heygen"]
    rel = str(h.get("face_image") or "").lstrip("/")
    f = (root or ROOT) / rel
    if not rel or not h.get("face_shared", True) or not f.is_file():
        return None
    return hashlib.sha256(f.read_bytes()).hexdigest()[:16]


def shared_key(entry: dict[str, Any], image: str, engine: str | None, picture: str | None, size: str = HD) -> str | None:
    """A face clip across episodes: the weekly key (text_sha, picture link, engine) plus the picture's bytes, the voice
    that spoke the line and the clip format. None when any of them is unknown (a line voiced before 2026-12-11 names
    no voice): such a line is never shared. text_sha is taken from the text sent to the voice, after the
    pronunciation tables are applied (tts.plan, eleven_tts.voice_week), so a pronunciation fix is another clip."""
    vs, sha = entry.get("voice_sig"), entry.get("text_sha")
    if not (vs and sha and picture):
        return None
    what = f"{face_key(entry, image, engine)}|{picture}|{vs}|{size}|auto"
    return hashlib.sha256(what.encode("utf-8")).hexdigest()[:20]


def shared_clip(entry: dict[str, Any], image: str, engine: str | None, picture: str | None,
                shared: dict[str, Any]) -> dict[str, Any] | None:
    """The line's clip in the shared store, the sharper one first. A 1080p clip already paid for is used before a 2K one
    is bought (founder 2026-12-09, "never pay twice")."""
    for size in ("2k", HD):
        s = shared.get(shared_key(entry, image, engine, picture, size) or "")
        if isinstance(s, dict) and s.get("video") and s.get("audio"):
            return s
    return None


def adopt_shared(data: dict[str, Any], chunks: list[dict[str, Any]], image: str, engine: str | None,
                 picture: str | None, shared: dict[str, Any]) -> list[str]:
    """Face chunks whose clip is in the shared store take it with the audio it was made from (and that audio's
    length and word timings): the presenter's lips follow that take, not a new one. Returns the ids changed."""
    took = []
    for c in chunks:
        e = data.get(c["id"])
        if c["role"] != "face" or not isinstance(e, dict):
            continue
        s = shared_clip(e, image, engine, picture, shared)
        if not s:
            continue
        if e.get("audio") == s["audio"] and e.get("video") == s["video"]:
            continue
        e.update(audio=s["audio"], video=s["video"], video_at=s.get("at") or e.get("video_at") or "")
        if s.get("duration") is not None:
            e["duration"] = s["duration"]
        if s.get("words"):
            e["words"] = s["words"]
        else:
            e.pop("words", None)   # the week's own take's timings would not fit the shared take
        took.append(c["id"])
    return took


def _own_clip(e: Any, st: dict[str, Any], image: str, engine: str | None) -> bool:
    """This week bought its own clip for the line (made from its own audio): it is kept, never swapped for a shared
    one. A clip the week took from the shared store is taken again, audio included, if the line was re-voiced."""
    held = st.get(face_key(e, image, engine)) if isinstance(e, dict) else None
    return bool(held) and not held.get("shared")


def own_take(e: dict[str, Any], held: dict[str, Any], shared: dict[str, Any]) -> bool:
    """A kept clip plays with the recording its lips were made from. The store is keyed by the line's text (founder
    2026-12-09, never pay twice), so a line voiced again with the same words kept its clip under a NEW recording and
    the lips ran up to 0.18 s ahead (S2E6 Arabic 0:27, found 2026-12-31 after viewers' notes). The recording is taken
    from the shared store (same clip file, with its word timings), else from the clip's own entry when it is on a
    release (a HeyGen link expires). Unknown: nothing is changed and voicefirst.assemble listens. True = changed."""
    name = str(held.get("video") or "").rsplit("/", 1)[-1]
    take = next((s for s in shared.values() if isinstance(s, dict) and name and s.get("audio")
                 and str(s.get("video") or "").rsplit("/", 1)[-1] == name), None)
    if held.get("audio") and held["audio"] == e.get("audio"):
        return False
    if not take:
        if "/releases/download/" not in str(held.get("audio") or ""):
            return False
        take = {"audio": held["audio"], "duration": held.get("seconds")}
    if take["audio"] == e.get("audio"):
        return False
    e["audio"] = take["audio"]
    if take.get("duration") is not None:
        e["duration"] = take["duration"]
    if take.get("words"):
        e["words"] = take["words"]
    else:
        e.pop("words", None)       # the other recording's timings would not fit
    return True


def adopt_shared_file(voice: Path, chunks: list[dict[str, Any]], cfg: dict[str, Any], raw_base: str,
                      store_fn=None, shared_fn=None) -> list[str]:
    """adopt_shared on a voice.yaml (phase voicelisten: the listen file then plays the take the render will use)."""
    import yaml
    from pipeline.video import store
    h = cfg["video"]["heygen"]
    picture = picture_id(cfg)
    if not picture or not voice.exists():
        return []
    text = voice.read_text(encoding="utf-8")
    data = yaml.safe_load(text) or {}
    motion_notes(data, voice)
    image, engine = f"{raw_base.rstrip('/')}/{str(h['face_image']).lstrip('/')}", h.get("face_engine") or None
    st = (store_fn or store.load)(store_path(voice), f"voice-{voice.parent.name}")
    took = adopt_shared(data, [c for c in chunks if not _own_clip(data.get(c["id"]), st, image, engine)],
                        image, engine, picture, (shared_fn or store.load)(shared_path(voice), SHARED_TAG))
    if took:
        head = "".join(line + "\n" for line in text.splitlines() if line.startswith("#"))
        voice.write_text(head + yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
        log.info("Face clips from earlier episodes, with their audio: %s", ", ".join(took))
    return took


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
                    raw_base: str, voice: Path, now: datetime | None = None, store_fn=None, shared_fn=None) -> float:
    """Seconds of face clips this render would buy: face chunks whose clip is neither in the week's face store, nor
    in the shared one, nor a fresh link in voice.yaml. `entries` holds each chunk's voice entry (or its estimate:
    text_sha, duration)."""
    from pipeline.video import store
    h = cfg["video"]["heygen"]
    image = f"{raw_base.rstrip('/')}/{str(h.get('face_image') or '').lstrip('/')}"
    st = (store_fn or store.load)(store_path(voice), f"voice-{voice.parent.name}")
    picture = picture_id(cfg)
    sh = (shared_fn or store.load)(shared_path(voice), SHARED_TAG) if picture else {}
    now = now or datetime.now(timezone.utc)
    oldest = (now - timedelta(days=float(h.get("face_link_days", 5)))).strftime("%Y-%m-%dT%H:%M:%SZ")
    total = 0.0
    motion_notes(entries, voice)
    for c in chunks:
        e = entries.get(c["id"])
        if c["role"] != "face" or not isinstance(e, dict):
            continue
        if face_key(e, image, h.get("face_engine")) in st:
            continue
        if shared_clip(e, image, h.get("face_engine") or None, picture, sh):
            continue
        if e.get("video") and str(e.get("video_at") or "9") >= oldest:
            continue
        total += float(e.get("duration") or 0)
    return total


def face_week(voice: Path, chunks: list[dict[str, Any]], cfg: dict[str, Any], raw_base: str, key: str | None = None,
              balance_fn: Callable[[str], float | None] = balance, make_fn: Callable[[str, str, str], str] = make_face,
              now: datetime | None = None, keep_fn: Callable[[str, Path, str], str | None] | None = None,
              store_fn=None, upload_fn=None, shared_fn=None, order_fn=None) -> list[str]:
    """Add a presenter clip to every face chunk of an automatic voice.yaml that has none. Returns the ids it made.
    Raises WalletShort before spending when the wallet is too low.

    Founder 2026-12-09 ("never pay twice"): every clip bought is copied once to the week's voice-<week> release and
    listed in the week's face store (faces.yaml, also on the release), keyed by the line's text, the picture and the
    engine. A later run takes it from there, whatever happened to the audio link or to the signed HeyGen link, which
    expires: a clip is only bought again when its line, the picture or the engine changed. A clip from before the
    store with a fresh link is copied to the release now; only an expired one is bought again.

    2026-12-11: before buying, the shared store (voice-shared) is asked too: a clip bought in an earlier episode for
    the same words, picture, engine and voice is taken with its own audio (adopt_shared). Every clip this week holds
    on a release is then offered to the shared store, with a copy of its audio, so the next episode finds it."""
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
    motion_notes(data, voice)
    head = "".join(line + "\n" for line in text.splitlines() if line.startswith("#"))
    image = f"{raw_base.rstrip('/')}/{str(h['face_image']).lstrip('/')}"
    engine = h.get("face_engine") or None
    tag = f"voice-{voice.parent.name}"
    sf = store_path(voice)
    st = (store_fn or store.load)(sf, tag)
    work = voice.parent / "faces"
    picture = picture_id(cfg)
    sp = shared_path(voice)
    sh = (shared_fn or store.load)(sp, SHARED_TAG) if picture else {}

    def save() -> None:
        voice.write_text(head + yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
        store.save(sf, st, tag, upload_fn)

    def share() -> None:
        """Every clip this week holds on a release, offered to the other episodes with a copy of its audio."""
        new = False
        for c in chunks:
            e = data.get(c["id"])
            if c["role"] != "face" or not isinstance(e, dict):
                continue
            fk = face_key(e, image, engine)
            held = st.get(fk) or {}
            sk = shared_key(e, image, engine, picture, str(held.get("size") or HD))
            # only a clip known to be made from this very audio (recorded at purchase since 2026-12-11)
            if not sk or sk in sh or held.get("video") != e.get("video") or not e.get("audio") \
                    or held.get("audio") != e["audio"]:
                continue
            src = str(e["audio"])
            audio = keep_fn(src, work / f"voice-{sk}{Path(src.split('?')[0]).suffix or '.audio'}", SHARED_TAG)
            if not audio:
                continue
            sh[sk] = {"video": e["video"], "audio": audio, "duration": e.get("duration"), "text_sha": e["text_sha"],
                      "voice_sig": e["voice_sig"], "week": voice.parent.name, "at": stamp,
                      **({"words": e["words"]} if e.get("words") else {})}
            new = True
        if new:   # merged with the release copy first: another week's run may have added a line meanwhile
            store.save(sp, {**(shared_fn or store.load)(sp, SHARED_TAG), **sh}, SHARED_TAG, upload_fn)

    todo, changed = [], False
    took = adopt_shared(data, [c for c in chunks if not _own_clip(data.get(c["id"]), st, image, engine)],
                        image, engine, picture, sh)
    for i in took:   # bought in an earlier episode: listed in this week's store too, so nothing below buys it
        fk = face_key(data[i], image, engine)
        if st.get(fk, {}).get("video") != data[i]["video"]:
            st[fk] = {"video": data[i]["video"], "at": stamp, "text_sha": data[i].get("text_sha"),
                      "seconds": data[i].get("duration"), "shared": True}
        changed = True
        log.info("Face clip %s taken from an earlier episode, with its audio (not bought)", i)
    for c in chunks:
        e = data.get(c["id"])
        if c["role"] != "face" or not isinstance(e, dict):
            continue
        fk = face_key(e, image, engine)
        if fk in st:      # bought before (this run or an earlier one): never again
            if e.get("video") != st[fk]["video"]:
                e.update(video=st[fk]["video"], video_at=st[fk].get("at") or stamp)
                changed = True
            if own_take(e, st[fk], sh):
                log.warning("Face line %s plays the recording its kept clip was made from, not the newer one: the lips "
                            "follow that recording", c["id"])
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
        if picture:
            share()
        return []
    if not key:
        if local.on():
            secs = sum(float(data[i].get("duration") or 0) for i in todo)
            local.needs_purchase(f"{len(todo)} HeyGen face clip(s) ({', '.join(todo)}, about {secs:.0f} s, "
                                 f"${cost(secs, cfg, voice.parent.name):.2f})", voice.parent.name)
        raise RuntimeError("HEYGEN_API_KEY is not set: the face clips cannot be made automatically")
    week = voice.parent.name
    size = resolution(cfg, week)
    made: list[str] = []

    def keep(i: str, url: str) -> None:
        """A finished, paid clip: copied to the release, listed, saved at once."""
        fk = face_key(data[i], image, engine)
        kept = keep_fn(url, work / f"face-{fk}.mp4", tag)
        data[i].update(video=kept or url, video_at=stamp)
        if kept:
            st[fk] = {"video": kept, "at": stamp, "text_sha": data[i].get("text_sha"),
                      "seconds": float(data[i].get("duration") or 0),
                      **({"size": size} if size != HD else {}),
                      "audio": data[i]["audio"]}   # what the lips follow: a shared copy needs this very audio
        save()   # paid: keep it
        made.append(i)
        log.info("Face clip %s made (%.1f s)%s", i, float(data[i].get("duration") or 0),
                 "" if kept else " (not copied to the release: its link expires)")

    from pipeline.video import face_orders
    if face_orders.enabled(week):   # paid with the plan credits the founder approved for this run (2026-12-28)
        ids: dict[str, list[str]] = {}
        for i in todo:                       # two chunks saying the same words are one clip
            ids.setdefault(face_key(data[i], image, engine), []).append(i)
        (order_fn or face_orders.fetch)(week, [
            {"key": k, "chunk": same[0], "image": image, "audio": data[same[0]]["audio"], "engine": engine, "size": size,
             "seconds": float(data[same[0]].get("duration") or 0),
             **({"motion": data[same[0]]["motion"]} if data[same[0]].get("motion") else {})}
            for k, same in ids.items()], key, lambda k, url: [keep(i, url) for i in ids[k]],
            wait_min=float(h.get("face_wait_minutes", 45)))
        if picture:
            share()
        missing = [i for i in todo if i not in made]
        if missing:      # a yes for plan credits is no yes for the wallet: stop and say so
            raise WalletShort(f"{len(missing)} of {len(todo)} face clips were not made on plan credits ({', '.join(missing)}). "
                              "The others are kept. Ask the founder before trying again or paying from the wallet.")
        return made
    need = cost(sum(float(data[i].get("duration") or 0) for i in todo), cfg, week) * float(h.get("face_budget_margin", 1.25))
    have = balance_fn(key)
    if have is not None and have < need:
        raise WalletShort(f"HeyGen's API wallet holds ${have:.2f}; the {len(todo)} face clips need about ${need:.2f}. "
                          "Top it up at app.heygen.com (API), or make the face clips from chat.")
    how = {**({"engine": engine} if engine else {}), **({"size": size} if size != HD else {})}
    for i in todo:
        secs = float(data[i].get("duration") or 0)
        budget.heygen_spend(cost(secs, cfg, week), f"the face clip {i}")
        url = make_fn(image, data[i]["audio"], key, **how,
                      **({"motion": data[i]["motion"]} if data[i].get("motion") else {}))
        keep(i, url)
    if picture:
        share()
    return made
