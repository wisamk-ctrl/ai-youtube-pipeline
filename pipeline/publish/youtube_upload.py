"""
Phase 5 — upload to YouTube (Data API v3).

Takes the final MP4 (captioned if Phase 4 ran, else the raw render), the Arabic title from
plan.json and a description built by publish/description.py (Arabic hook, chapters on the final
video's times, sources, stock credits, disclosure), uploads it with the scheduled publish time,
then:
- thumbnail.png (phase post, post/packaging.py) via thumbnails().set
- the script-exact Arabic captions (subtitles.final.srt — shifted for the sting — else
  subtitles.srt) via captions().insert, language ar, name «العربية»
- English title/description through `localizations` when the plan has English fields
- the week's Shorts (shorts/shorts.json), each linking to the episode, only when
  publish.shorts.enabled is true (off until the founder turns it on)

Compliance: `containsSyntheticMedia: true` sets YouTube's required "altered or synthetic content"
disclosure for a cloned face and voice; the episode also shows it on screen (post overlays).

Scopes: videos.insert and thumbnails.set work with youtube.upload; captions.insert needs
youtube.force-ssl. A token without it gets a warning and the episode stays uploaded (re-run
scripts/google_authorize.py youtube with that scope added to upload captions).

Quota: an upload costs ~1,600 of the default 10,000 daily units, a caption track 400, a thumbnail
50; three Shorts add ~4,800 — still inside one day's quota.
"""

from __future__ import annotations

import json
import os
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from pipeline.publish import description as desc

log = logging.getLogger(__name__)

CATEGORY_SCIENCE_TECH = "28"
CAPTION_NAMES = {"ar": "العربية", "en": "English"}


def build_description(plan: dict[str, Any], sources: list[dict[str, Any]], cfg: dict[str, Any], **kw: Any) -> str:
    """Kept for callers of the old name; see publish/description.py."""
    return desc.build_description(plan, sources, cfg, **kw)


def next_publish_time(cfg: dict[str, Any], now: datetime | None = None) -> datetime:
    """Next occurrence of the configured weekday/hour, in UTC. On the publish day itself, after the slot, the
    episode goes out within minutes, not a week later (2026-11-24: with the slot at 07:00 Gulf, a `publish`
    sent on Sunday morning would otherwise have waited seven days)."""
    p = cfg["publish"]
    now = now or datetime.now(timezone.utc)
    target = now.replace(hour=p["publish_hour_utc"], minute=0, second=0, microsecond=0)
    days_ahead = (p["publish_weekday"] - now.weekday()) % 7
    if days_ahead == 0 and target <= now:
        return (now + timedelta(minutes=15)).replace(second=0, microsecond=0)
    return target + timedelta(days=days_ahead)


def _media(path: Path, mimetype: str | None = None, resumable: bool = False):
    from googleapiclient.http import MediaFileUpload
    if resumable:
        return MediaFileUpload(str(path), mimetype=mimetype, chunksize=8 * 1024 * 1024, resumable=True)
    return MediaFileUpload(str(path), mimetype=mimetype) if mimetype else MediaFileUpload(str(path))


def _status(cfg: dict[str, Any], publish_at: datetime) -> dict[str, Any]:
    privacy = cfg["publish"].get("privacy", "unlisted")
    if privacy == "private_gated":   # unlisted, no publish time: scripts/release.py makes it public
        # Unlisted, not private: the release check reads the watch page as a visitor, and a private video's page
        # shows nothing. Unlisted is reachable only by its link and is not shown to subscribers.
        return {"privacyStatus": "unlisted", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}
    out = {"privacyStatus": privacy, "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}
    if privacy == "private":     # YouTube takes a publish time only on a private video (it goes public then)
        out["publishAt"] = publish_at.strftime("%Y-%m-%dT%H:%M:%SZ")
    return out


def video_body(plan: dict[str, Any], description: str, cfg: dict[str, Any], publish_at: datetime,
               locs: dict[str, Any] | None = None, lang: str | None = None) -> dict[str, Any]:
    lang = lang or ("en" if plan.get("language") == "en" else "ar")     # an -en week (pipeline/scripting/translate.py)
    title = plan.get("episode_title_en") if lang == "en" else None
    body: dict[str, Any] = {
        "snippet": {
            "title": desc.clean(title or plan["episode_title_ar"])[: desc.TITLE_LIMIT],
            "description": description,
            "tags": list(dict.fromkeys([*(plan.get("tags") or []),
                                        *cfg["publish"].get("tags_en" if lang == "en" else "tags", [])]))[:30],
            "categoryId": CATEGORY_SCIENCE_TECH,
            "defaultLanguage": lang,
            "defaultAudioLanguage": lang,
        },
        "status": _status(cfg, publish_at),
    }
    locs = {k: v for k, v in (locs or {}).items() if k != lang}   # never the video's own language
    if locs:
        body["localizations"] = locs
    return body


def _insert(yt, body: dict[str, Any], video: Path, notify: bool = True) -> str:
    """notify=False: no subscriber alert, and the video stays out of the Subscriptions feed (YouTube ties the two)."""
    part = ",".join(k for k in ("snippet", "status", "localizations") if k in body)
    request = yt.videos().insert(part=part, body=body, media_body=_media(video, "video/mp4", resumable=True),
                                  **({} if notify else {"notifySubscribers": False}))
    response = None
    while response is None:  # resumable upload: loop until the final chunk is acknowledged
        status, response = request.next_chunk()
        if status:
            log.info("Upload %.0f%%", status.progress() * 100)
    return response["id"]


def upload_captions(yt, video_id: str, srt: Path, language: str = "ar") -> str | None:
    """The caption track. Returns its id, or None when YouTube refused it (logged, not fatal)."""
    body = {"snippet": {"videoId": video_id, "language": language,
                        "name": CAPTION_NAMES.get(language, language), "isDraft": False}}
    try:
        res = yt.captions().insert(part="snippet", body=body,
                                   media_body=_media(srt, "application/octet-stream")).execute()
    except Exception as e:  # noqa: BLE001 — usually a token without youtube.force-ssl
        log.warning("Caption track not uploaded (%s). captions.insert needs the youtube.force-ssl scope.", e)
        return None
    log.info("Caption track %s uploaded (%s)", srt.name, language)
    return res.get("id")


def caption_file(out_dir: Path) -> Path | None:
    return next((p for p in (out_dir / "subtitles.final.srt", out_dir / "subtitles.srt") if p.exists()), None)


ROOT = Path(__file__).resolve().parents[2]


def thumbnail_file(out_dir: Path) -> Path | None:
    """The founder's pick (reviewed/<week>/thumbnail.jpg|png, founder 2026-11-22) wins over the generated one."""
    for picked in (ROOT / "reviewed" / out_dir.name / "thumbnail.jpg", ROOT / "reviewed" / out_dir.name / "thumbnail.png"):
        if picked.exists() and picked.stat().st_size <= 2 * 1024 * 1024:
            return picked
    png, jpg = out_dir / "thumbnail.png", out_dir / "thumbnail.jpg"
    if png.exists() and png.stat().st_size <= 2 * 1024 * 1024:
        return png
    return jpg if jpg.exists() else (png if png.exists() else None)


def upload(video: Path, plan: dict[str, Any], sources: list[dict[str, Any]], cfg: dict[str, Any],
           thumbnail: Path | None = None, publish_at: datetime | None = None, description: str | None = None,
           captions: Path | None = None, language: str = "ar", yt=None) -> str:
    if yt is None:
        from pipeline.google_auth import client  # lazy
        yt = client("youtube")
    publish_at = publish_at or next_publish_time(cfg)
    text = description if description is not None else desc.build_description(plan, sources, cfg, lang=language)
    locs = desc.localizations(plan, sources, cfg, lang=language) if cfg["publish"].get("localizations", True) else {}
    body = video_body(plan, text, cfg, publish_at, locs, language)
    video_id = _insert(yt, body, video)
    log.info("Uploaded https://youtu.be/%s — %s%s", video_id, body["status"]["privacyStatus"],
             f", goes public {publish_at.isoformat()}" if "publishAt" in body["status"] else "")
    if thumbnail and thumbnail.exists():
        try:
            yt.thumbnails().set(videoId=video_id, media_body=_media(thumbnail)).execute()
        except Exception as e:  # noqa: BLE001 — custom thumbnails need a verified channel
            log.warning("Thumbnail not set (%s); the channel may need phone verification", e)
    if captions and cfg["publish"].get("caption_track", True):
        upload_captions(yt, video_id, captions, language)
    return video_id


THUMB_MAX = 2 * 1024 * 1024        # thumbnails().set refuses files over 2 MB


def set_short_cover(yt, video_id: str, cover: Path | None) -> str:
    """Send a Short's cover image (post/short_cover.py) and say how it went: "set", "no cover", "over 2 MB" or
    "refused: <why>". Never raises: the Short is already up, and a cover must not cost us the Short."""
    if not cover or not cover.exists():
        return "no cover"
    jpg = cover.with_suffix(".jpg")      # a footage cover is a photo: its PNG can pass 2 MB, its JPEG copy does not
    if cover.stat().st_size > THUMB_MAX and jpg.is_file() and jpg.stat().st_size <= THUMB_MAX:
        cover = jpg
    if cover.stat().st_size > THUMB_MAX:
        log.warning("Short cover %s is over 2 MB, not sent", cover.name)
        return "over 2 MB"
    try:
        yt.thumbnails().set(videoId=video_id, media_body=_media(cover)).execute()
    except Exception as e:  # noqa: BLE001
        log.warning("Short cover not set on %s (%s)", video_id, e)
        return f"refused: {e}"[:200]
    return "set"


def short_description(short: dict[str, Any], episode_id: str, cfg: dict[str, Any], lang: str = "ar",
                      extra: list[str] | None = None) -> str:
    t = int(short.get("episode_start") or 0)
    link = f"https://youtu.be/{episode_id}" + (f"?t={t}" if t else "")
    en = lang == "en"
    lines = [desc.clean(short["title"]), "", f"{'Full episode' if en else 'الحلقة الكاملة'}: {link}", "",
             desc.DISCLOSURE_EN if en else desc.DISCLOSURE_AR, "",
             " ".join(["#Shorts", *desc.hashtag_set([*(extra or []), *cfg["publish"].get("hashtags_en" if en else "hashtags", [])],
                                             "en" if en else "ar", cfg.get("social", {}).get("hashtag_limits", {}).get("youtube", 3))])]
    return "\n".join(lines)[: desc.DESC_LIMIT]


def upload_shorts(out_dir: Path, episode_id: str, cfg: dict[str, Any], publish_at: datetime, yt) -> list[dict[str, Any]]:
    """Each Short with its title + #Shorts and the full-episode link; off unless publish.shorts.enabled."""
    if not cfg["publish"].get("shorts", {}).get("enabled", False):
        return []
    plan_f = out_dir / "plan.json"
    plan = json.loads(plan_f.read_text(encoding="utf-8")) if plan_f.exists() else {}
    meta = out_dir / "shorts" / "shorts.json"
    if not meta.exists():
        return []
    done = []
    for s in json.loads(meta.read_text(encoding="utf-8")):
        f = out_dir / "shorts" / s["file"]
        if not f.exists():
            continue
        title = f"{desc.clean(s['title'])[:90]} #Shorts"
        body = {"snippet": {"title": title, "description": short_description(s, episode_id, cfg, _week_language(out_dir),
                                                                             plan.get("hashtags")),
                            "tags": list(dict.fromkeys([*(plan.get("tags") or []), *cfg["publish"].get(
                                "tags_en" if _week_language(out_dir) == "en" else "tags", [])]))[:30],
                            "categoryId": CATEGORY_SCIENCE_TECH,
                            "defaultLanguage": _week_language(out_dir), "defaultAudioLanguage": _week_language(out_dir)},
                "status": _status(cfg, publish_at)}
        vid = _insert(yt, body, f, notify=cfg.get("social", {}).get("youtube_shorts_notify", True))
        cover = set_short_cover(yt, vid, out_dir / "shorts" / s["cover"] if s.get("cover") else None)
        log.info("Short uploaded https://youtu.be/%s (%s), cover: %s", vid, s["file"], cover)
        done.append({"file": s["file"], "video_id": vid, "url": f"https://youtu.be/{vid}", "cover": cover})
    return done


def _week_language(out_dir: Path) -> str:
    try:
        from pipeline.language import week_language
        return week_language(out_dir.name)
    except Exception:  # noqa: BLE001
        return "ar"


def run_publish(out_dir: Path, cfg: dict[str, Any], yt=None) -> str:
    done = out_dir / "youtube.json"
    if done.exists() and not os.environ.get("PUBLISH_AGAIN"):   # one upload per week, whatever re-runs it
        vid = json.loads(done.read_text(encoding="utf-8"))["video_id"]
        log.info("Already uploaded: https://youtu.be/%s (PUBLISH_AGAIN=1 uploads again)", vid)
        return vid
    from pipeline.post.shot_gate import publish_faults   # founder 2026-12-12: no purple filler goes out unseen
    filler = publish_faults(out_dir, ROOT)
    if filler:
        raise RuntimeError("the render has shots that fell back to the house animation or the purple backdrop: "
                           + "; ".join(filler) + f". Fix them in reviewed/{out_dir.name}/script.md and render again, "
                           f"or write the founder's reason to keep them in reviewed/{out_dir.name}/visuals_ok.txt")
    masters = sorted(out_dir.glob("final_*p.mp4"), key=lambda p: int(p.stem.split("_")[1][:-1]), reverse=True)
    video = next((p for p in (*masters, out_dir / "final_subtitled.mp4", out_dir / "talking_head.mp4") if p.exists()), None)
    if not video:
        raise FileNotFoundError("no rendered video in " + str(out_dir))
    plan = json.loads((out_dir / "plan.json").read_text(encoding="utf-8"))
    items = json.loads((out_dir / "items.json").read_text(encoding="utf-8"))
    sources = desc.pick_sources(out_dir, plan, items)
    sections, duration = desc.load_sections(out_dir, cfg)
    script = (out_dir / "script.md").read_text(encoding="utf-8") if (out_dir / "script.md").exists() else None
    cred = out_dir / "credits.json"
    credits = json.loads(cred.read_text(encoding="utf-8")) if cred.exists() else []
    lang = _week_language(out_dir)
    text = desc.build_description(plan, sources, cfg, sections=sections, duration=duration, script=script,
                                  credits=credits, lang=lang)
    (out_dir / "description.txt").write_text(text, encoding="utf-8")   # what was sent, for review
    if yt is None:
        from pipeline.google_auth import client  # lazy
        yt = client("youtube")
    publish_at = next_publish_time(cfg)
    if plan.get("release_at"):   # reviewed/<week>/meta.yaml: this episode's own release time (founder 2026-12-06:
        # the Arabic edition an hour after the English one); an ISO time, e.g. 2026-12-06T14:00:00Z
        publish_at = datetime.fromisoformat(str(plan["release_at"]).replace("Z", "+00:00")).astimezone(timezone.utc)
        log.info("Release time from meta.yaml: %s", publish_at.isoformat())
    if str(plan.get("release", "")).lower() == "now":   # reviewed/<week>/meta.yaml: the founder's go-ahead to publish now
        cfg["publish"]["privacy"] = "public"
        publish_at = datetime.now(timezone.utc)
        log.info("Release now: the episode goes public on upload")
    gated = bool(cfg["publish"].get("chapter_gate", False))
    if gated:
        # Founder 2026-11-18: W46-en went public before YouTube had made its chapter pictures, and every chapter
        # showed the thumbnail. Now the episode stays unlisted until scripts/release.py sees each chapter with
        # its own picture (or the wait runs out), then makes it public at the release time.
        cfg["publish"]["privacy"] = "private_gated"
    # The raw render has no sting, so its captions are the unshifted ones.
    raw_srt = out_dir / "subtitles.srt"
    captions = caption_file(out_dir) if video.name.startswith("final_") else (raw_srt if raw_srt.exists() else None)
    video_id = upload(video, plan, sources, cfg, thumbnail=thumbnail_file(out_dir), publish_at=publish_at,
                      description=text, captions=captions, language=lang, yt=yt)
    shorts = upload_shorts(out_dir, video_id, cfg, publish_at, yt)
    (out_dir / "youtube.json").write_text(json.dumps({"video_id": video_id, "url": f"https://youtu.be/{video_id}",
                                                      "shorts": shorts}, ensure_ascii=False), encoding="utf-8")
    if gated:
        from scripts.release import add
        add(out_dir.name, video_id, publish_at)
    return video_id
