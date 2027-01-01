"""
Short-form posting on the platforms' own APIs (founder 2026-11-13), except Instagram and the Facebook Page,
which go through Composio while Meta's developer sign-up is blocked (founder 2026-11-22: the account he
already has, so no new party; class `Composio`). `Buffer` is the fallback when only its key is set. With
their own tokens present (INSTAGRAM_TOKEN, FACEBOOK_PAGE_TOKEN) the direct route is used instead.

    YouTube Shorts   YouTube Data API (pipeline/google_auth.py)           posts public/unlisted at once
    Instagram Reels  Instagram API with Instagram Login (graph.instagram.com): container → publish
    Facebook Page    Graph API (graph.facebook.com): Reels for Pages (video_reels, hosted file_url) for
                     clips, /videos for the full episode; a Page token from a long-lived user token
                     does not expire
    TikTok           Content Posting API (open.tiktokapis.com), FILE_UPLOAD; an app TikTok has not
                     audited may only post SELF_ONLY (private), which the founder flips to public

None of the three schedules ahead through its API, so the pipeline keeps its own schedule:
data/social_queue.json, one entry per clip with a due time, an approval flag and each platform's
result. `plan_week` adds a week's clips (their files go to a public GitHub release, which also gives
Instagram the public URL it fetches from); `post_due` posts every approved entry whose time has come,
platform by platform, and records what happened, so a failed platform is retried on the next run
without posting twice on the others.

Tokens live in GitHub secrets. TikTok's access token lasts a day and Instagram's sixty, so each run
refreshes them and, with SECRETS_PAT set (a token allowed to write this repo's secrets), stores the
new ones back (`store_secret`).
"""

from __future__ import annotations

from urllib.parse import urlsplit
import json
import logging
import os
import re
import subprocess
import time
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import requests

log = logging.getLogger(__name__)

from pipeline.publish.release_status import NEEDS, PLATFORMS
LI = "https://api.linkedin.com"
IG = "https://graph.instagram.com"
FB_GRAPH = "https://graph.facebook.com"     # Instagram with a Facebook-login token (EAA…) is served here
TT = "https://open.tiktokapis.com"
BUFFER = "https://api.buffer.com"
COMPOSIO = "https://backend.composio.dev/api/v3.1/tools/execute"


# ── Secrets ──────────────────────────────────────────────────────────────────
def store_secret(name: str, value: str) -> bool:
    """Write a repository secret with the gh CLI (needs SECRETS_PAT and GITHUB_REPOSITORY in CI)."""
    pat, repo = os.environ.get("SECRETS_PAT"), os.environ.get("GITHUB_REPOSITORY")
    if not (pat and repo and value):
        log.warning("Cannot store %s: SECRETS_PAT or GITHUB_REPOSITORY missing", name)
        return False
    r = subprocess.run(["gh", "secret", "set", name, "--repo", repo, "--body", value],
                       env={**os.environ, "GH_TOKEN": pat}, capture_output=True, text=True)
    if r.returncode != 0:
        log.warning("Storing %s failed: %s", name, r.stderr.strip()[-300:])
        return False
    log.info("Secret %s updated", name)
    return True


# ── The queue ────────────────────────────────────────────────────────────────
def load_queue(path: Path) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


_SECRET_NAME = re.compile(r"(TOKEN|KEY|SECRET|PAT)$")
_IN_TEXT = [(re.compile(r"(access_token=)[^&\s'\"()]+"), r"\1***"),
            (re.compile(r"\b(OAuth|Bearer)\s+[A-Za-z0-9._~+/=|\-]{8,}"), r"\1 ***")]


def scrub(text: str) -> str:
    """Text without tokens. Instagram and Facebook reads carry the token in the query string, and requests quotes
    the whole URL when a connection fails; that text was stored in the public queue (2026-12-12 review, H1).
    Removes every secret-looking environment value and any `access_token=` / OAuth / Bearer value."""
    if not isinstance(text, str) or not text:
        return text
    for name, value in os.environ.items():
        if len(value) >= 12 and _SECRET_NAME.search(name) and value in text:
            text = text.replace(value, "***")
    for rx, sub in _IN_TEXT:
        text = rx.sub(sub, text)
    return text


def _scrubbed(x: Any) -> Any:
    if isinstance(x, str):
        return scrub(x)
    if isinstance(x, dict):
        return {k: _scrubbed(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_scrubbed(v) for v in x]
    return x


def save_queue(path: Path, queue: list[dict[str, Any]]) -> None:
    """Written to the public repo, so every posting record is scrubbed of tokens on the way out."""
    path.parent.mkdir(parents=True, exist_ok=True)
    clean = [{**e, "posts": _scrubbed(e["posts"])} if isinstance(e.get("posts"), dict) else e for e in queue]
    tmp = path.with_name(path.name + ".tmp")     # written whole, then swapped in: a killed run never leaves half a file
    tmp.write_text(json.dumps(clean, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


# 2026-12-17: one TikTok Short went out four times. The job was killed at its 15-minute limit while Buffer.post
# waited for "sent", so nothing was recorded and every next hourly run posted it again. A service that has taken the
# post calls `created(ref, via)` at once; `post_due` then writes the id to the record and saves the queue to disk,
# before any waiting. A run killed after that leaves a record a later run can settle instead of posting again.
_CREATED: ContextVar[Callable[[str, str], None] | None] = ContextVar("social_created", default=None)


def created(ref: str, via: str) -> None:
    """Called by a poster the moment the platform (or Buffer) holds the post and has given it an id."""
    hook = _CREATED.get()
    if hook:
        try:
            hook(str(ref), via)
        except Exception as exc:  # noqa: BLE001 — a failed save must not turn a live post into a failure
            log.warning("could not record post %s right away: %s", ref, exc)

# What a record says while a post is on its way. A run that dies here leaves it so: never posted again
# automatically, settled by the next run (settle_unconfirmed) instead.
IN_FLIGHT = ("sending", "unconfirmed")
DONE = ("posted", "skipped") + IN_FLIGHT
OUT = ("posted",) + IN_FLIGHT   # what the gaps count: a post still being confirmed may be live. 2026-12-28: TikTok was slow
#                                 to confirm one Short, so the next went out in the same minute (founder 2026-12-29)


class Unconfirmed(RuntimeError):
    """The platform already has the video but did not confirm it went live. Never retried automatically:
    2026-11-17 a retry after such an error posted the same Short to TikTok twice."""

    def __init__(self, message: str, ref: str = "", via: str = ""):
        super().__init__(message)
        self.ref, self.via = ref, via       # via "buffer": a later run can ask Buffer again (settle_unconfirmed)


def merge_posts(remote: list[dict[str, Any]], ours: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The queue as committed by someone else (`remote`) with this run's posting results laid over it.

    A platform record from `ours` wins only when it has more attempts, so a newer result is never undone;
    everything else (new entries, approvals) comes from `remote`. An entry only this run has (it planned and
    posted it) is kept: dropping it loses the record of a live post (2026-11-24, a second breaking Short)."""
    mine = {e["id"]: e for e in ours}
    for e in remote:
        o = mine.get(e["id"])
        if not o:
            continue
        for p, r in o.get("posts", {}).items():
            theirs = e["posts"].get(p, {})
            if int(r.get("attempts", 0)) > int(theirs.get("attempts", 0)):
                e["posts"][p] = r
                if r.get("hashtags") and (o.get("captions") or {}).get(p):     # the text that went out goes with its record
                    e.setdefault("captions", {})[p] = o["captions"][p]
    have = {e["id"] for e in remote}
    return remote + [e for e in ours if e["id"] not in have]


def due_times(first: datetime, count: int, days: list[int], hour_utc: int,
              taken: set[str] | None = None) -> list[datetime]:
    """`count` slots on the given weekdays (0 = Monday) at hour_utc, the first after `first`."""
    out, d = [], first.replace(minute=0, second=0, microsecond=0)
    d = d.replace(hour=hour_utc)
    if d <= first:
        d += timedelta(days=1)
    while len(out) < count:
        if d.weekday() in days and f"{d:%Y-%m-%d}" not in (taken or set()):
            out.append(d)
        d += timedelta(days=1)
    return out


ASK_EN, ASK_AR = "Answer in the comments.", "شاركونا رأيكم في التعليقات."


def first_comment_line(entry: dict[str, Any]) -> str:
    """The Short's question (and the channel's own answer, when it has one) as the channel's first comment."""
    q = str(entry.get("question") or "").strip()
    if not q:
        return ""
    text = f"{q} {ASK_EN if entry.get('lang', 'en') == 'en' else ASK_AR}"
    a = str(entry.get("answer") or "").strip()
    return f"{text}\n\n{a}" if a else text


def ask_first(yt, video_id: str, entry: dict[str, Any]) -> str:
    """The channel asks the Short's question as its first comment (founder 2026-11-27): people answer a comment that
    is already there more readily than they start one. The API cannot pin it; pin it in Studio. Never fails a post."""
    q = str(entry.get("question") or "").strip()
    if not q:
        return ""
    try:
        from pipeline.publish.playlists import post_comment
        return post_comment(yt, video_id, first_comment_line(entry))
    except Exception as exc:  # noqa: BLE001 — the Short is already live
        log.warning("First comment on %s not posted: %s", video_id, exc)
        return ""


def photo_credits(credits: list[dict[str, Any]] | None, lang: str) -> str:
    """CC BY / BY-SA photos need attribution where they are shown: the Short's own caption (founder 2026-11-27)."""
    names = []
    for c in credits or []:
        if "wikimedia" in str(c.get("provider") or "").lower():
            name = ", ".join(x for x in (str(c.get("author") or "").strip(), str(c.get("license") or "").strip()) if x)
            if name and name not in names:
                names.append(name)
    if not names:
        return ""
    return ("Photo: " if lang == "en" else "صورة: ") + "; ".join(names) + (
        ", via Wikimedia Commons" if lang == "en" else "، عبر ويكيميديا كومنز")


# Platform caps (research 2026-12-07): Instagram and TikTok take at most 5 hashtags, YouTube shows 3,
# 1-3 is the advice for LinkedIn and Facebook. config social.hashtag_limits overrides.
HASHTAG_LIMITS = {"youtube": 3, "instagram": 5, "tiktok": 5, "facebook": 3, "linkedin": 3}


def caption(short: dict[str, Any], cfg: dict[str, Any], lang: str, platform: str,
            credits: list[dict[str, Any]] | None = None, extra: list[str] | None = None) -> str:
    """`extra`: the week's own hashtags (reviewed/<week>/meta.yaml), placed first (founder 2026-11-29)."""
    from pipeline.publish import description as desc
    s = cfg.get("social", {})
    pp = (s.get("per_platform") or {}).get(platform) or {}   # one platform's own rules (TikTok review 2026-12-14)
    tags = (pp.get(f"hashtags_{lang}") or s.get(f"hashtags_{lang}")
            or cfg["publish"].get("hashtags_en" if lang == "en" else "hashtags", []))
    # The Short's own tags (its place, company or regulator) first, then the week's, then the defaults; a tag on
    # social.topic_only only when the Short names it (Instagram review 2026-12-13: #ChatGPT on a G42 story).
    tags = [*(short.get("hashtags") or []), *(extra or []), *tags]
    told = f"{short.get('title', '')} {short.get('question', '')}".lower()
    only = {str(t).lower() for t in s.get("topic_only") or []}
    tags = [t for t in tags if str(t).lower() not in only or str(t).lstrip("#").lower() in told]
    more = s.get(f"more_{lang}", "Full episode on YouTube: link in bio" if lang == "en" else "الحلقة الكاملة على يوتيوب")
    # social.link_free (off by default): platforms whose captions carry no link at all. A feed that ranks a post
    # with a link lower still gets the clip, and is told where the episode is by name (channel strategy 2026-12-06).
    links = platform in ("linkedin", "youtube", "facebook") and platform not in (s.get("link_free") or [])
    if not links and platform in ("linkedin", "facebook") and f"more_{lang}" not in s:   # no "bio" on these two
        handle = "@" + str(s.get("channel_url") or "").rsplit("@", 1)[-1] if "@" in str(s.get("channel_url") or "") else ""
        more = (f"Full episode on YouTube: {handle}".rstrip(": ") if lang == "en"
                else f"الحلقة الكاملة على يوتيوب: {handle}".rstrip(": "))
    if links and s.get("channel_url"):   # these show links: give the real one
        more = (f"Full episode: {s['channel_url']}" if lang == "en" else f"الحلقة الكاملة: {s['channel_url']}")
        from pipeline.publish.playlists import latest_episode_url
        ep = latest_episode_url(lang=lang)   # one tap to the newest episode, not the channel page (founder 2026-11-26)
        if ep:
            more = (f"Latest full episode: {ep}\nChannel: {s['channel_url']}" if lang == "en"
                    else f"آخر حلقة كاملة: {ep}\nالقناة: {s['channel_url']}")
    if "more" in pp:   # TikTok review 2026-12-14: launch posts naming the YouTube episode drew 0-2 views; link in bio only
        more = str((pp.get("more") or {}).get(lang, more) or "")
    if platform == "linkedin":   # its own short list (founder 2026-11-18; 3 tags from 2026-12-07)
        tags = [*(extra or []), *s.get(f"linkedin_hashtags_{lang}", tags)]
    limits = {**HASHTAG_LIMITS, **(s.get("hashtag_limits") or {})}
    tags = desc.hashtag_set([t for t in tags if t != "#Shorts"], lang, limits.get(platform))
    if platform == "youtube":
        tags = ["#Shorts", *tags]
    if links:   # these show links (founder 2026-11-28: not WhatsApp)
        more += follow_line(s, lang)
    if platform == "youtube" and cfg.get("publish", {}).get("partnerships_email"):
        more += f"\nPartnerships: {cfg['publish']['partnerships_email']}"
    note = desc.DISCLOSURE_EN if lang == "en" else desc.DISCLOSURE_AR
    ask = str(short.get("question") or "").strip()   # founder 2026-11-27: the question comes first, on every platform
    ask = f"{ask} {ASK_EN if lang == 'en' else ASK_AR}" if ask else ""
    # social.send_prompt (empty by default): one fixed line asking viewers to pass the clip on, where shares are the
    # ranking signal (Instagram unless social.send_prompt_platforms says otherwise). The founder's own words, per language.
    send = str((s.get("send_prompt") or {}).get(lang) or "").strip()
    send = send if platform in (s.get("send_prompt_platforms") or ["instagram"]) else ""
    return "\n\n".join(x for x in (ask, desc.clean(short.get("title", "")), send, more, note,
                                    photo_credits(credits, lang), " ".join(tags)) if x)


def plan_week(out_dir: Path, cfg: dict[str, Any], queue: list[dict[str, Any]], asset_url: Callable[[str], str],
              start: datetime | None = None) -> list[dict[str, Any]]:
    """Queue a week's vertical clips (shorts/shorts.json); returns the new entries. A week already queued is
    left alone, so a re-run of the edit never posts its clips twice."""
    from pipeline.language import week_language
    week, lang = out_dir.name, week_language(out_dir.name)
    if any(e["week"] == week for e in queue):
        log.info("Social: %s already queued", week)
        return []
    meta = out_dir / "shorts" / "shorts.json"
    shorts = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else []
    s = cfg.get("social", {})
    taken = {str(e.get("due", ""))[:10] for e in queue}   # one clip a day across both editions (2026-12-13)
    slots = due_times(start or datetime.now(timezone.utc), len(shorts), list(s.get("days", [0, 2, 4])),
                      int(s.get("hour_utc", 15)), taken)
    platforms = [p for p in s.get("platforms", PLATFORMS) if p in PLATFORMS]
    cred = out_dir / "credits.json"
    credits = json.loads(cred.read_text(encoding="utf-8")) if cred.exists() else []
    plan_f = out_dir / "plan.json"
    extra = list((json.loads(plan_f.read_text(encoding="utf-8")) if plan_f.exists() else {}).get("hashtags") or [])
    new = []
    for n, (sh, due) in enumerate(zip(shorts, slots), 1):
        name = f"{week}-short-{n:02d}.mp4"
        art = out_dir / "shorts" / str(sh.get("cover") or "-")
        cover = f"{week}-short-{n:02d}-cover{art.suffix}" if art.is_file() else ""
        new.append({
            "id": f"{week}#{n}", "week": week, "lang": lang, "file": name, "url": asset_url(name),
            # TikTok's own cut (post/tiktok_cut.py, founder 2026-12-31); every other platform keeps `file`
            **({"tiktok_file": f"{week}-short-{n:02d}-tiktok.mp4", "tiktok_url": asset_url(f"{week}-short-{n:02d}-tiktok.mp4"),
                "tiktok_variant": sh.get("tiktok_variant", "D")} if (out_dir / "shorts" / str(sh.get("tiktok") or "-")).is_file() else {}),
            **({"hook": sh["hook"]} if sh.get("hook") else {}),      # the YouTube title during its test (youtube_title)
            "title": sh.get("title", ""), "due": due.strftime("%Y-%m-%dT%H:%M:%SZ"),
            **({"question": sh["question"]} if sh.get("question") else {}),
            **({"answer": sh["answer"]} if sh.get("answer") else {}),
            **({"variant": sh["hook_variant"]} if sh.get("hook_variant") else {}),   # the opening tested (TikTok review 2026-12-14)
            **({"topic": sh["topic"]} if sh.get("topic") else {}),
            **({"cover": cover, "cover_url": asset_url(cover)} if cover else {}),
            **({"cover_jpg": Path(cover).stem + ".jpg", "cover_jpg_url": asset_url(Path(cover).stem + ".jpg")}
               if cover else {}),          # Instagram takes a JPEG only (scripts/social.py makes it)
            "approved": not s.get("require_approval", True),
            "captions": {p: caption(sh, cfg, lang, p, credits, extra) for p in platforms},
            "posts": {p: {"status": "queued"} for p in platforms},
        })
    queue.extend(new)
    return new


# ── Instagram ────────────────────────────────────────────────────────────────
class Instagram:
    """Reels on the Instagram API. Two sign-ins reach it: an Instagram-login token (IGAA…) on graph.instagram.com,
    where the account is `me`; or a Facebook-login token from our own Meta app (EAA…) on graph.facebook.com
    (`base=FB_GRAPH`), where the account's id must be given (`uid`)."""
    ai_label, cover, stage = "", "", ""

    def __init__(self, token: str, version: str = "v23.0", http=requests, sleep=time.sleep, base: str = IG, uid: str = ""):
        self.token, self.v, self.http, self.sleep, self.base, self.uid = token, version, http, sleep, base, str(uid)

    def _get(self, path: str, **params) -> dict[str, Any]:
        r = self.http.get(f"{self.base}/{self.v}/{path}", params={**params, "access_token": self.token}, timeout=60)
        return _ok(r, "Instagram")

    def _post(self, path: str, **params) -> dict[str, Any]:
        r = self.http.post(f"{self.base}/{self.v}/{path}", data={**params, "access_token": self.token}, timeout=120)
        return _ok(r, "Instagram")

    def user_id(self) -> str:
        return self.uid or str(self._get("me", fields="user_id,username")["user_id"])

    def whoami(self) -> str:
        """The account this token reaches (its username): a cheap check that the token still answers."""
        return str(self._get(self.uid or "me", fields="username")["username"])

    def comment(self, media_id: str, text: str) -> str:
        """The channel's own first comment under a Reel: its question and its answer (Instagram review 2026-12-13:
        0 comments on 45 Reels). Needs the comments permission on the token; never fails the post."""
        try:
            return str(self._post(f"{media_id}/comments", message=text[:2200]).get("id") or "")
        except Exception as exc:  # noqa: BLE001 — the Reel is out either way
            log.info("Instagram first comment not posted: %s", exc)
            return ""

    def permalink(self, media_id: str) -> str:
        """The Reel's address on Instagram, or "" when it cannot be read (the Reel is out either way)."""
        try:
            return str(self._get(str(media_id), fields="permalink").get("permalink") or "")
        except Exception as exc:  # noqa: BLE001
            log.info("Instagram permalink not read: %s", exc)
            return ""

    def post_reel(self, video_url: str, text: str, wait_s: int = 600, cover_url: str = "") -> str:
        """A Reel from a public video URL: create the container, wait until Instagram has fetched and processed
        it, publish. Returns the media id. `cover_url`: a public JPEG for the Reel's cover; if Instagram refuses
        it the Reel goes out without (the container is not yet a post), and `self.cover` says which."""
        self.stage = "create"        # where a failure happened: nothing is public before "publish"
        uid = self.user_id()
        base = dict(media_type="REELS", video_url=video_url, caption=text, share_to_feed="true",
                    is_ai_generated="true")
        self.cover = "set" if cover_url else "no cover"
        self.ai_label = "set"

        def create(**extra) -> str:
            try:
                return str(self._post(f"{uid}/media", **base, **extra)["id"])
            except RuntimeError as exc:
                if "is_ai_generated" not in str(exc):
                    raise
                # 2026-12-06: Instagram stops recommending unlabelled realistic AI from 2 Dec 2026. If the API
                # refuses the flag the Reel still goes out, and the post record says the label is missing.
                self.ai_label = f"refused: {exc}"[:200]
                log.warning("Instagram AI label refused, posting without it: %s", exc)
                base.pop("is_ai_generated", None)
                return str(self._post(f"{uid}/media", **base, **extra)["id"])
        try:
            cid = create(**({"cover_url": cover_url} if cover_url else {}))
        except RuntimeError as exc:
            if not cover_url:
                raise
            self.cover = f"refused: {exc}"[:200]
            log.warning("Instagram cover refused, posting without it: %s", exc)
            cid = create()
        waited, self.stage = 0, "wait"
        while True:
            st = self._get(str(cid), fields="status_code,status").get("status_code")
            if st == "FINISHED":
                break
            if st in ("ERROR", "EXPIRED") or waited >= wait_s:
                raise RuntimeError(f"Instagram container {cid}: {st} after {waited} s")
            self.sleep(15)
            waited += 15
        self.stage = "publish"
        mid = str(self._post(f"{uid}/media_publish", creation_id=cid)["id"])
        self.stage = "done"
        return mid

    def post_carousel(self, image_urls: list[str], text: str, wait_s: int = 300) -> str:
        """An image carousel (2 to 10 public JPEGs, in order): one container per image, then the carousel's own
        container, then publish. Returns the media id (Instagram review 2026-12-13: a slide people save)."""
        if not 2 <= len(image_urls) <= 10:
            raise ValueError(f"an Instagram carousel takes 2 to 10 images, not {len(image_urls)}")
        self.stage = "create"
        uid = self.user_id()
        kids = [str(self._post(f"{uid}/media", image_url=u, is_carousel_item="true")["id"]) for u in image_urls]
        cid = str(self._post(f"{uid}/media", media_type="CAROUSEL", children=",".join(kids), caption=text)["id"])
        waited, self.stage = 0, "wait"
        while (st := self._get(cid, fields="status_code").get("status_code")) != "FINISHED":
            if st in ("ERROR", "EXPIRED") or waited >= wait_s:
                raise RuntimeError(f"Instagram carousel {cid}: {st} after {waited} s")
            self.sleep(10)
            waited += 10
        self.stage = "publish"
        mid = str(self._post(f"{uid}/media_publish", creation_id=cid)["id"])
        self.stage = "done"
        return mid

    @staticmethod
    def refresh(token: str, http=requests) -> str:
        """A long-lived token (60 days) for a fresh one; refreshable once it is a day old."""
        r = http.get(f"{IG}/refresh_access_token", params={"grant_type": "ig_refresh_token", "access_token": token},
                     timeout=60)
        return str(_ok(r, "Instagram refresh")["access_token"])


# ── TikTok ───────────────────────────────────────────────────────────────────
class TikTok:
    CHUNK = 10 * 1024 * 1024
    SINGLE = 64 * 1024 * 1024

    def __init__(self, token: str, http=requests, sleep=time.sleep):
        self.token, self.http, self.sleep = token, http, sleep

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        r = self.http.post(f"{TT}{path}", json=body, timeout=60,
                           headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json; charset=UTF-8"})
        data = _ok(r, "TikTok")
        err = data.get("error", {})
        if err.get("code") not in (None, "ok"):
            raise RuntimeError(f"TikTok {path}: {err.get('code')}: {err.get('message')}")
        return data.get("data", {})

    def privacy(self, wanted: str) -> str:
        """The wanted privacy if the account offers it, else the most public it does (an unaudited app gets
        SELF_ONLY only)."""
        opts = self._post("/v2/post/publish/creator_info/query/", {}).get("privacy_level_options", [])
        for p in (wanted, "PUBLIC_TO_EVERYONE", "MUTUAL_FOLLOW_FRIENDS", "FOLLOWER_OF_CREATOR", "SELF_ONLY"):
            if p in opts:
                return p
        return "SELF_ONLY"

    def post_video(self, path: Path, text: str, wanted: str = "PUBLIC_TO_EVERYONE", wait_s: int = 600,
                   mode: str = "direct") -> dict[str, Any]:
        """mode "direct" posts it; mode "inbox" sends it to the creator's TikTok drafts (founder 2026-11-20: an
        unaudited app may post only to private accounts), where he pastes the caption and taps Post."""
        size = path.stat().st_size
        # TikTok: a file up to 64 MB may go as one chunk, which must then be the whole file; above that, 10 MB
        # chunks with the remainder in the last. W46-en: a 15 MB Short sent as one "10 MB" chunk was refused
        # ("The chunk size is invalid").
        chunk = size if size <= self.SINGLE else self.CHUNK
        count = max(1, size // chunk)
        source = {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk, "total_chunk_count": count}
        if mode == "inbox":
            level = "draft"
            init = self._post("/v2/post/publish/inbox/video/init/", {"source_info": source})
        else:
            level = self.privacy(wanted)
            init = self._post("/v2/post/publish/video/init/", {
                "post_info": {"title": text[:2200], "privacy_level": level, "is_aigc": True,
                              "disable_comment": False, "disable_duet": False, "disable_stitch": False},
                "source_info": source})
        with open(path, "rb") as f:
            for i in range(count):
                start = i * chunk
                end = size - 1 if i == count - 1 else start + chunk - 1
                f.seek(start)
                body = f.read(end - start + 1)
                r = self.http.put(init["upload_url"], data=body, timeout=300, headers={
                    "Content-Type": "video/mp4", "Content-Length": str(len(body)),
                    "Content-Range": f"bytes {start}-{end}/{size}"})
                if r.status_code not in (200, 201, 206):
                    raise RuntimeError(f"TikTok upload chunk {i + 1}/{count}: HTTP {r.status_code} {r.text[:200]}")
        # From here TikTok has the whole file: anything short of a clear FAILED may still go live.
        pid, waited, status = init["publish_id"], 0, None
        created(pid, "tiktok")
        while True:
            try:
                st = self._post("/v2/post/publish/status/fetch/", {"publish_id": pid})
            except Exception as exc:  # noqa: BLE001 — a lost status check is not a failed post
                raise Unconfirmed(f"TikTok publish {pid}: status check failed ({exc})", ref=pid) from exc
            status = st.get("status")
            if status in ("PUBLISH_COMPLETE", "SEND_TO_USER_INBOX"):
                out = {"publish_id": pid, "privacy": level, "status": status}
                if mode == "inbox":
                    out.update(url="in your TikTok drafts",
                               note="Open TikTok, tap the inbox notification, turn on the AI-generated label, paste "
                                    "this caption and post:\n" + text)
                return out
            if status == "FAILED":
                raise RuntimeError(f"TikTok publish {pid}: FAILED {st.get('fail_reason', '')}")
            if waited >= wait_s:
                raise Unconfirmed(f"TikTok publish {pid}: still {status} after {waited} s", ref=pid)
            self.sleep(10)
            waited += 10

    @staticmethod
    def refresh(client_key: str, client_secret: str, refresh_token: str, http=requests) -> dict[str, Any]:
        r = http.post(f"{TT}/v2/oauth/token/", timeout=60, headers={"Content-Type": "application/x-www-form-urlencoded"},
                      data={"client_key": client_key, "client_secret": client_secret,
                            "grant_type": "refresh_token", "refresh_token": refresh_token})
        data = _ok(r, "TikTok refresh")
        if "access_token" not in data:
            raise RuntimeError(f"TikTok refresh: {data.get('error')}: {data.get('error_description')}")
        return data


# ── LinkedIn ─────────────────────────────────────────────────────────────────
class LinkedIn:
    """A member post with a video ("Share on LinkedIn", scope w_member_social): Videos API upload
    (initialize → parts → finalize), then the Posts API. The founder's own profile: no app review."""

    def __init__(self, token: str, version: str = "202610", http=requests, sleep=time.sleep):
        self.token, self.version, self.http, self.sleep = token, version, http, sleep

    def _h(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}", "LinkedIn-Version": self.version,
                "X-Restli-Protocol-Version": "2.0.0", **(extra or {})}

    def author(self) -> str:
        r = self.http.get(f"{LI}/v2/userinfo", headers={"Authorization": f"Bearer {self.token}"}, timeout=30)
        return f"urn:li:person:{_ok(r, 'LinkedIn')['sub']}"

    def post_document(self, path: Path, text: str, title: str, wait_s: int = 300) -> dict[str, Any]:
        """A document post (a PDF carousel): Documents API upload, then the Posts API (founder 2026-12-07)."""
        from urllib.parse import quote
        owner = self.author()
        init = _ok(self.http.post(f"{LI}/rest/documents?action=initializeUpload", timeout=60, headers=self._h(),
                                  json={"initializeUploadRequest": {"owner": owner}}), "LinkedIn")["value"]
        r = self.http.put(init["uploadUrl"], data=path.read_bytes(), timeout=300,
                          headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/octet-stream"})
        if r.status_code not in (200, 201):
            raise RuntimeError(f"LinkedIn document upload: HTTP {r.status_code}")
        waited = 0
        while True:   # the post must wait until LinkedIn has processed the document
            st = _ok(self.http.get(f"{LI}/rest/documents/{quote(init['document'], safe='')}", timeout=30,
                                   headers=self._h()), "LinkedIn").get("status")
            if st == "AVAILABLE":
                break
            if st == "PROCESSING_FAILED" or waited >= wait_s:
                raise RuntimeError(f"LinkedIn document {init['document']}: {st} after {waited} s")
            self.sleep(5)
            waited += 5
        r = self.http.post(f"{LI}/rest/posts", timeout=60, headers=self._h(), json={
            "author": owner, "commentary": text[:3000], "visibility": "PUBLIC",
            "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
            "content": {"media": {"title": title[:200], "id": init["document"]}},
            "lifecycleState": "PUBLISHED", "isReshareDisabledByAuthor": False})
        _ok(r, "LinkedIn post")
        post = r.headers.get("x-restli-id") or r.headers.get("X-RestLi-Id") or ""
        return {"post": post, "url": f"https://www.linkedin.com/feed/update/{post}" if post else ""}

    def edit_text(self, post: str, text: str) -> None:
        """Replace a published post's text (Posts API partial update: only `commentary` changes, the video and its
        title stay). Founder 2026-12-07: the Arabic W49 post had gone out with the English text."""
        from urllib.parse import quote
        urn = post.rsplit("/", 1)[-1]   # a feed address or the bare URN
        r = self.http.post(f"{LI}/rest/posts/{quote(urn, safe='')}", timeout=60,
                           headers=self._h({"X-RestLi-Method": "PARTIAL_UPDATE", "Content-Type": "application/json"}),
                           json={"patch": {"$set": {"commentary": text[:3000]}}})
        if r.status_code not in (200, 204):
            raise RuntimeError(f"LinkedIn edit {urn}: HTTP {r.status_code} {r.text[:300]}")

    def post_video(self, path: Path, text: str, title: str, wait_s: int = 600, cover: Path | None = None) -> dict[str, Any]:
        """`cover`: an image sent as the video's thumbnail before the upload is finished (LinkedIn's Videos API).
        A refused cover never stops the post; the answer's `cover` says how it went."""
        owner, size = self.author(), path.stat().st_size
        has_cover = bool(cover and cover.exists())
        init = _ok(self.http.post(f"{LI}/rest/videos?action=initializeUpload", timeout=60, headers=self._h(), json={
            "initializeUploadRequest": {"owner": owner, "fileSizeBytes": size,
                                        "uploadCaptions": False, "uploadThumbnail": has_cover}}), "LinkedIn")["value"]
        sent = ""
        if has_cover:
            try:
                if not init.get("thumbnailUploadUrl"):
                    raise RuntimeError("no thumbnail upload address came back")
                r = self.http.put(init["thumbnailUploadUrl"], data=cover.read_bytes(), timeout=120,
                                  headers={"media-type-family": "STILLIMAGE", "Content-Type": "application/octet-stream"})
                if r.status_code not in (200, 201):
                    raise RuntimeError(f"HTTP {r.status_code}")
                sent = "set"
            except Exception as exc:  # noqa: BLE001 — the video matters more than its cover
                sent = f"refused: {exc}"[:200]
                log.warning("LinkedIn cover not set: %s", exc)
        etags = []
        with open(path, "rb") as f:
            for part in init["uploadInstructions"]:
                a, b = int(part["firstByte"]), int(part["lastByte"])
                f.seek(a)
                r = self.http.put(part["uploadUrl"], data=f.read(b - a + 1), timeout=300,
                                  headers={"Content-Type": "application/octet-stream"})
                if r.status_code not in (200, 201):
                    raise RuntimeError(f"LinkedIn upload part {a}-{b}: HTTP {r.status_code}")
                etags.append(r.headers.get("ETag") or r.headers.get("etag"))
        _ok(self.http.post(f"{LI}/rest/videos?action=finalizeUpload", timeout=60, headers=self._h(), json={
            "finalizeUploadRequest": {"video": init["video"], "uploadToken": init.get("uploadToken", ""),
                                      "uploadedPartIds": etags}}), "LinkedIn")
        from urllib.parse import quote
        waited = 0
        while True:   # the post must wait until LinkedIn has processed the video
            st = _ok(self.http.get(f"{LI}/rest/videos/{quote(init['video'], safe='')}", timeout=30,
                                   headers=self._h()), "LinkedIn").get("status")
            if st == "AVAILABLE":
                break
            if st in ("PROCESSING_FAILED",) or waited >= wait_s:
                raise RuntimeError(f"LinkedIn video {init['video']}: {st} after {waited} s")
            self.sleep(10)
            waited += 10
        r = self.http.post(f"{LI}/rest/posts", timeout=60, headers=self._h(), json={
            "author": owner, "commentary": text[:3000], "visibility": "PUBLIC",
            "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
            "content": {"media": {"title": title[:200], "id": init["video"]}},
            "lifecycleState": "PUBLISHED", "isReshareDisabledByAuthor": False})
        _ok(r, "LinkedIn post")
        post = r.headers.get("x-restli-id") or r.headers.get("X-RestLi-Id") or ""
        return {"post": post, "url": f"https://www.linkedin.com/feed/update/{post}" if post else "",
                **({"cover": sent} if sent else {})}


def _ok(r, who: str) -> dict[str, Any]:
    try:
        data = r.json()
    except ValueError:
        data = {}
    if r.status_code >= 400:
        err = data.get("error")
        msg = err.get("message") if isinstance(err, dict) else (data.get("error_description") or err or r.text[:300])
        code = err.get("code") if isinstance(err, dict) else None
        where = urlsplit(str(getattr(r, "url", "") or "")).path      # path only: query strings can hold tokens
        raise RuntimeError(f"{who}: HTTP {r.status_code}" + (f" {where}" if where else "") + (f" [{code}]" if code else "") + f": {msg}")
    return data


# ── Facebook Page ────────────────────────────────────────────────────────────
class FacebookPage:
    """A Facebook Page, posted to with its Page access token (scripts/connect.py makes and stores it)."""
    GRAPH = "https://graph.facebook.com"
    ai_label, stage = "", ""

    def __init__(self, page_id: str, token: str, version: str = "v23.0", http=requests, sleep=time.sleep):
        self.page, self.token, self.v, self.http, self.sleep = page_id, token, version, http, sleep

    def _post(self, path: str, **data) -> dict[str, Any]:
        r = self.http.post(f"{self.GRAPH}/{self.v}/{path}", data={**data, "access_token": self.token}, timeout=120)
        return self._ok(r, "Facebook")

    def _ok(self, r, who: str) -> dict[str, Any]:
        """_ok without the Page id: it is stored as a secret, and an error quoting it makes GitHub withhold the
        whole failure text from the alert (2026-12-12, #281)."""
        try:
            return _ok(r, who)
        except RuntimeError as exc:
            raise RuntimeError(str(exc).replace(self.page, "<page>") if self.page else str(exc)) from None

    def _upload(self, edge: str, video_url: str, wait_s: int) -> str:
        """Start an upload on `edge` (video_reels or video_stories) and hand Facebook the public URL; the video's id
        once Facebook has the file. Nothing is public yet."""
        self.stage = "start"         # where a failure happened: nothing is public before "publish"
        vid = str(self._post(f"{self.page}/{edge}", upload_phase="start")["video_id"])
        self.stage = "upload"
        r = self.http.post(f"https://rupload.facebook.com/video-upload/{self.v}/{vid}", timeout=300,
                           headers={"Authorization": f"OAuth {self.token}", "file_url": video_url})
        self._ok(r, "Facebook upload")
        waited = 0
        while True:   # Facebook fetches the file itself; publish once it has it
            st = self.http.get(f"{self.GRAPH}/{self.v}/{vid}", timeout=60,
                               params={"fields": "status", "access_token": self.token})
            phase = ((self._ok(st, "Facebook status").get("status") or {}).get("uploading_phase") or {}).get("status")
            if phase in ("complete", None) or waited >= wait_s:
                break
            if phase == "error":
                raise RuntimeError(f"Facebook {edge} {vid}: upload failed")
            self.sleep(10)
            waited += 10
        return vid

    def post_reel(self, video_url: str, text: str, wait_s: int = 600) -> str:
        """A Page Reel from a public video URL: start an upload, hand Facebook the URL, then publish."""
        vid = self._upload("video_reels", video_url, wait_s)
        # The twin is AI-generated: say so on the Reel, as the relay does (2026-12-12; the direct route sent no
        # label). If Facebook refuses the flag the Reel still goes out and `ai_label` says the label is missing.
        finish = dict(upload_phase="finish", video_id=vid, video_state="PUBLISHED", description=text)
        self.ai_label, self.stage = "set", "publish"
        try:
            try:
                self._post(f"{self.page}/video_reels", **finish, is_ai_generated="true")
            except RuntimeError as exc:
                if "is_ai_generated" not in str(exc):
                    raise
                self.ai_label = f"refused: {exc}"[:200]
                log.warning("Facebook AI label refused, posting without it: %s", exc)
                self._post(f"{self.page}/video_reels", **finish)
        except RuntimeError as exc:
            if ": HTTP 4" in str(exc):       # a plain refusal: nothing was published
                self.stage = "refused"
            raise
        self.stage = "done"
        return vid

    def _publish(self, path: str, **data) -> dict[str, Any]:
        """The call that makes something public. A plain refusal (HTTP 4xx) published nothing: stage "refused"."""
        self.stage = "publish"
        try:
            out = self._post(path, **data)
        except RuntimeError as exc:
            if ": HTTP 4" in str(exc):
                self.stage = "refused"
            raise
        if out.get("success") is False:
            raise RuntimeError(f"Facebook did not confirm the post: {str(out)[:200]}")
        self.stage = "done"
        return out

    def post_story(self, video_url: str, wait_s: int = 600) -> str:
        """A Page Story (9:16, 3 to 60 s) from a public video URL, marked AI-generated. Meta's Page Stories API takes
        no text or link (read 2026-12-25)."""
        vid = self._upload("video_stories", video_url, wait_s)
        out = self._publish(f"{self.page}/video_stories", upload_phase="finish", video_id=vid, is_ai_generated="true")
        return str(out.get("post_id") or vid)

    def post_photos(self, urls: list[str], text: str, alts: list[str]) -> str:
        """One post holding the pictures in order: each is uploaded unpublished, then the post names them all."""
        self.stage = "upload"
        ids = [str(self._post(f"{self.page}/photos", url=u, published="false", alt_text_custom=a)["id"])
               for u, a in zip(urls, alts, strict=True)]
        media = {f"attached_media[{n}]": json.dumps({"media_fbid": i}) for n, i in enumerate(ids)}
        return str(self._publish(f"{self.page}/feed", message=text, **media)["id"])

    def post_video(self, path: Path, title: str, text: str) -> str:
        """The full episode as a native Page video, uploaded in the chunks Facebook asks for (upload_phase start →
        transfer → finish, Page Videos reference). One request was refused with HTTP 413 for the GITEX wrap
        (2026-12-12). Nothing is public before `finish`."""
        url = f"https://graph-video.facebook.com/{self.v}/{self.page}/videos"

        def call(what: str, files=None, **data) -> dict[str, Any]:
            r = self.http.post(url, data={**data, "access_token": self.token}, files=files, timeout=900)
            return self._ok(r, f"Facebook video {what}")

        s = call("start", upload_phase="start", file_size=str(path.stat().st_size))
        session, vid = str(s["upload_session_id"]), str(s["video_id"])
        start, end = int(s["start_offset"]), int(s["end_offset"])
        with open(path, "rb") as f:
            while start < end:
                f.seek(start)
                t = call("transfer", files={"video_file_chunk": (path.name, f.read(end - start), "application/octet-stream")},
                         upload_phase="transfer", upload_session_id=session, start_offset=str(start))
                nxt, end = int(t["start_offset"]), int(t["end_offset"])
                if nxt <= start:
                    raise RuntimeError(f"Facebook video transfer: no progress at byte {start}")
                start = nxt
        fin = call("finish", upload_phase="finish", upload_session_id=session, title=title, description=text)
        if fin.get("success") is False:
            raise RuntimeError(f"Facebook video finish: not accepted for video {vid}")
        return vid

    def edit_post(self, post: str, text: str) -> None:
        """Replace a Page post's text (Graph API: POST /<page>_<post> with `message`)."""
        self._post(post.rstrip("/").rsplit("/", 1)[-1], message=text)

    def post_link(self, text: str, link: str) -> str:
        return str(self._post(f"{self.page}/feed", message=text, link=link)["id"])


# ── Buffer (Instagram and the Facebook Page, no Meta developer account) ─────────
class Buffer:
    """Posts through Buffer's API (GraphQL, developers.buffer.com) to the channels connected in the founder's
    Buffer account. Buffer fetches the video from its public URL, publishes at once (`shareNow`) and reports
    the post's status, which is read back until it is `sent`: a created post is not yet a published one."""
    CREATE = ("mutation($input: CreatePostInput!) { createPost(input: $input) { "
              "... on PostActionSuccess { post { id status } } ... on MutationError { message } } }")
    STATUS = "query($id: PostId!) { post(input: {id: $id}) { id status externalLink error { message } } }"

    def __init__(self, key: str, http=requests, sleep=time.sleep):
        self.key, self.http, self.sleep = key, http, sleep
        self._channels: list[dict[str, str]] | None = None

    def _gql(self, query: str, **variables) -> dict[str, Any]:
        r = self.http.post(BUFFER, json={"query": query, "variables": variables}, timeout=120,
                           headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
        data = _ok(r, "Buffer")
        if data.get("errors"):          # GraphQL answers HTTP 200 even when it refuses
            raise RuntimeError("Buffer: " + "; ".join(str(e.get("message")) for e in data["errors"])[:400])
        return data.get("data") or {}

    def channels(self) -> list[dict[str, str]]:
        """Every channel connected in Buffer: `{id, name, service}` (read once per run)."""
        if self._channels is None:
            self._channels = []
            for org in self._gql("query { account { organizations { id name } } }")["account"]["organizations"]:
                q = "query($org: OrganizationId!) { channels(input: {organizationId: $org}) { id name service } }"
                self._channels += [{"id": str(c["id"]), "name": str(c.get("name") or ""), "org": str(org["id"]),
                                    "service": str(c["service"]).lower()} for c in self._gql(q, org=org["id"])["channels"]]
        return self._channels

    def channel(self, service: str) -> str:
        ids = [c["id"] for c in self.channels() if c["service"] == service]
        if len(ids) != 1:
            raise RuntimeError(f"Buffer: {service} is not connected in Buffer" if not ids else
                               f"Buffer: {len(ids)} {service} channels are connected; keep exactly one")
        return ids[0]

    # The channel id goes in as a literal (as in Buffer's own examples), so the query needs no channel type name.
    POSTS = ("query($org: OrganizationId!) { posts(first: 30, input: {organizationId: $org, "
             "filter: {channelIds: [%s]}, sort: [{field: createdAt, direction: desc}]}) { edges { node { "
             "id text status createdAt externalLink } } } }")

    def find(self, service: str, text: str, since: datetime | None = None) -> dict[str, Any] | None:
        """The newest post on this service's channel whose text is `text` (spaces ignored), made after `since`:
        `{id, status, url}`, or None. Used to never send a Short Buffer already has (2026-12-17)."""
        ch = next(c for c in self.channels() if c["id"] == self.channel(service))
        want = " ".join(str(text).split())
        for edge in (self._gql(self.POSTS % json.dumps(ch["id"]), org=ch["org"]).get("posts") or {}).get("edges") or []:
            n = edge.get("node") or {}
            if " ".join(str(n.get("text") or "").split()) != want:
                continue
            made = str(n.get("createdAt") or "")
            try:
                when = datetime.fromisoformat(made.replace("Z", "+00:00")) if made else None
            except ValueError:
                when = None
            if since and when and when < since:
                continue
            return {"id": str(n["id"]), "status": str(n.get("status") or "").lower(), "url": n.get("externalLink") or ""}
        return None

    def status(self, pid: str) -> dict[str, Any]:
        """One post's state in Buffer: `{status, url, error}`; status is `sent` once it is live on the platform."""
        st = self._gql(self.STATUS, id=pid)["post"]
        return {"status": str(st.get("status") or ""), "url": st.get("externalLink") or "",
                "error": (st.get("error") or {}).get("message") or ""}

    def post(self, service: str, text: str, video_url: str = "", link: str = "", wait_s: int = 120,
             dedupe_days: int = 0, thumbnail_url: str = "", made_after: datetime | None = None) -> dict[str, Any]:
        """A Reel from a public video URL, or (Facebook) a post with a link card. Returns the Buffer post id and
        the post's address on the platform once it is live.

        The wait for `sent` is short (2026-12-17: 900 s matched the job's whole 15-minute limit, so the job was
        killed mid-wait four times running); a post still sending is left `unconfirmed` for the next run to settle.
        With `dedupe_days`, a post with the same text already in Buffer is never sent again; `made_after`
        leaves out the ones made before it (a clip the founder sends out again on purpose, 2026-12-28)."""
        if dedupe_days:
            since = datetime.now(timezone.utc) - timedelta(days=dedupe_days)
            try:
                old = self.find(service, text, max(since, made_after) if made_after else since)
            except RuntimeError as exc:
                if "not connected in Buffer" in str(exc):
                    raise
                old, _ = None, log.warning("Buffer %s: recent posts not read (%s); posting", service, exc)
            except Exception as exc:  # noqa: BLE001 — the record saved before the call is the main guard
                old, _ = None, log.warning("Buffer %s: recent posts not read (%s); posting", service, exc)
            if old and old["status"] == "sent":
                return {"buffer_id": old["id"], "url": old["url"], "via": "buffer", "note": "already in Buffer, not sent again"}
            if old and old["status"] != "error":
                raise Unconfirmed(f"Buffer {service}: post {old['id']} with this text is already {old['status']}; "
                                  "not sent again", ref=old["id"], via="buffer")
        if video_url:
            meta = ({"type": "reel", "shouldShareToFeed": True, "isAiGenerated": True} if service == "instagram"
                    else {"isAiGenerated": True} if service == "tiktok"   # TikTok's AI-generated label (founder 2026-11-25)
                    else {"type": "reel"})
        else:
            meta = {"type": "post", **({"linkAttachment": {"url": link}} if link else {})}
        video = {"url": video_url, **({"thumbnailUrl": thumbnail_url} if thumbnail_url else {})}
        body = {"channelId": self.channel(service), "text": text, "schedulingType": "automatic", "mode": "shareNow",
                "assets": [{"video": video}] if video_url else [], "metadata": {service: meta}}
        try:
            made = self._gql(self.CREATE, input=body)["createPost"]
            if thumbnail_url and not made.get("post"):   # refused, so nothing was made: once more without the cover
                log.warning("Buffer %s refused the post with a cover (%s); sending it without", service, made.get("message"))
                video.pop("thumbnailUrl", None)
                made = self._gql(self.CREATE, input=body)["createPost"]
        except requests.RequestException as exc:   # the request may have reached Buffer: never send it twice
            raise Unconfirmed(f"Buffer {service}: no answer to the post request ({exc})") from exc
        if not made.get("post"):
            raise RuntimeError(f"Buffer {service}: {made.get('message') or 'post refused'}")
        pid, waited = str(made["post"]["id"]), 0
        created(pid, "buffer")
        while True:
            try:
                st = self.status(pid)
            except Exception as exc:  # noqa: BLE001 — the post exists; a failed status read is not a failed post
                raise Unconfirmed(f"Buffer {service}: post {pid} made, status not read ({exc})",
                                  ref=pid, via="buffer") from exc
            if st["status"] == "sent":
                return {"buffer_id": pid, "url": st["url"], "via": "buffer"}
            if st["status"] == "error":
                raise RuntimeError(f"Buffer {service}: {st['error'] or 'publishing failed'}")
            if waited >= wait_s:
                raise Unconfirmed(f"Buffer {service}: post {pid} still {st['status']} after {waited} s",
                                  ref=pid, via="buffer")
            self.sleep(15)
            waited += 15


# ── Composio (the same two platforms, through the account the founder already has) ──
class Composio:
    """Runs Composio's Instagram and Facebook tools over its REST API (docs.composio.dev), signed in through
    Composio's own Meta app. An HTTP 200 is not a post: every answer must say `successful` and carry an id."""

    def __init__(self, key: str, user_id: str = "", page_id: str = "", http=requests, sleep=time.sleep):
        self.key, self.user, self.page, self.http, self.sleep = key, user_id, page_id, http, sleep

    def _run(self, slug: str, **arguments) -> dict[str, Any]:
        body = {"arguments": arguments, **({"user_id": self.user} if self.user else {})}
        r = self.http.post(f"{COMPOSIO}/{slug}", json=body, timeout=600,
                           headers={"x-api-key": self.key, "Content-Type": "application/json"})
        res = _ok(r, "Composio")
        if not res.get("successful"):
            raise RuntimeError(f"Composio {slug}: {str(res.get('error') or 'not successful')[:400]}")
        data = res.get("data")
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except ValueError:
                data = {}
        return data if isinstance(data, dict) else {}

    def pages(self) -> list[dict[str, str]]:
        """The Facebook Pages the connected account manages (id and name only: never the Page's token)."""
        d = self._run("FACEBOOK_LIST_MANAGED_PAGES", fields="id,name")
        return [{"id": str(x["id"]), "name": str(x.get("name") or "")} for x in d.get("data") or []]

    def page_id(self) -> str:
        if not self.page:
            found = self.pages()
            if len(found) != 1:
                raise RuntimeError("Composio: no Facebook Page is connected" if not found else
                                   f"Composio: {len(found)} Facebook Pages are connected; set FACEBOOK_PAGE_ID to pick one")
            self.page = found[0]["id"]
        return self.page

    def edit_post(self, post: str, text: str) -> None:
        """Replace a Page post's text (FACEBOOK_UPDATE_POST). Founder 2026-12-07: the Arabic W49 post went out in
        English. `post`: the post's address or its `<page>_<post>` id."""
        self._run("FACEBOOK_UPDATE_POST", post_id=post.rstrip("/").rsplit("/", 1)[-1], message=text)

    def _sent(self, what: str, ref: str, slug: str, **arguments) -> dict[str, Any]:
        """The one call that makes a post public. No answer, or an answer without an id, may still be a live
        post, so it is never sent again."""
        try:
            d = self._run(slug, **arguments)
        except requests.RequestException as exc:
            raise Unconfirmed(f"Composio {what}: no answer to the publish request ({exc})", ref=ref) from exc
        if not (d.get("id") or d.get("video_id") or d.get("post_id")):
            raise Unconfirmed(f"Composio {what}: published without an id back; check it by hand", ref=ref)
        return d

    def post(self, service: str, text: str, video_url: str = "", link: str = "", cover_url: str = "") -> dict[str, Any]:
        """A Reel from a public video URL, or (Facebook) a post with a link. `cover_url` (Instagram): a public
        JPEG; refused, the Reel still goes out, since the container is not yet a post."""
        if service == "instagram":
            base = dict(ig_user_id="me", video_url=video_url, caption=text, media_type="REELS", share_to_feed=True,
                        is_ai_generated=True)
            cover, ai_label = "set", "requested"   # Composio may drop a field it does not list; not proof

            def create(**extra) -> str:
                nonlocal ai_label
                try:
                    return str(self._run("INSTAGRAM_POST_IG_USER_MEDIA", **base, **extra)["id"])
                except RuntimeError as exc:
                    if "is_ai_generated" not in str(exc):
                        raise
                    ai_label = f"refused: {exc}"[:200]
                    log.warning("Instagram AI label refused through Composio, posting without it: %s", exc)
                    base.pop("is_ai_generated", None)
                    return str(self._run("INSTAGRAM_POST_IG_USER_MEDIA", **base, **extra)["id"])
            try:
                cid = create(**({"cover_url": cover_url} if cover_url else {}))
            except RuntimeError as exc:
                if not cover_url:
                    raise
                cover = f"refused: {exc}"[:200]
                log.warning("Instagram cover refused through Composio, posting without it: %s", exc)
                cid = create()
            mid = str(self._sent("instagram", cid, "INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH", ig_user_id="me",
                                 creation_id=cid, max_wait_seconds=300)["id"])
            try:
                url = str(self._run("INSTAGRAM_GET_IG_MEDIA", ig_media_id=mid, fields="id,permalink").get("permalink") or "")
            except Exception as exc:  # noqa: BLE001 — it is posted; the address is a nicety
                log.info("Instagram permalink not read: %s", exc)
                url = ""
            return {"media_id": mid, "url": url, "via": "composio", "ai_label": ai_label,
                    **({"cover": cover} if cover_url else {})}
        page = self.page_id()
        if video_url:
            d = self._sent("facebook", "", "FACEBOOK_PUBLISH_PAGE_REEL", page_id=page, file_url=video_url,
                           description=text, video_state="PUBLISHED", is_ai_generated=True)
            vid = str(d.get("video_id") or d.get("id"))
            return {"video_id": vid, "url": f"https://www.facebook.com/reel/{vid}", "via": "composio"}
        d = self._sent("facebook", "", "FACEBOOK_CREATE_POST", page_id=page, message=text, published=True,
                       **({"link": link} if link else {}))
        pid = str(d.get("id") or d.get("post_id"))
        return {"post_id": pid, "url": f"https://www.facebook.com/{pid}", "via": "composio"}


def relay() -> "Composio | Buffer | None":
    """The service that carries Instagram and the Facebook Page when they have no token of their own:
    Composio first (the founder's existing account), else Buffer, else none."""
    e = os.environ
    if e.get("COMPOSIO_API_KEY"):
        return Composio(e["COMPOSIO_API_KEY"], e.get("COMPOSIO_USER_ID", ""), e.get("FACEBOOK_PAGE_ID", ""))
    return Buffer(e["BUFFER_API_KEY"]) if e.get("BUFFER_API_KEY") else None


def relay_poster(service: str, via: "Composio | Buffer"):
    def post(e: dict[str, Any], _local: Path) -> dict[str, Any]:
        text = e["captions"].get(service) or e["captions"].get("instagram") or e.get("title", "")
        if service == "instagram" and isinstance(via, Composio) and e.get("cover_jpg_url"):
            return via.post(service, text, video_url=e["url"], cover_url=e["cover_jpg_url"])
        return via.post(service, text, video_url=e["url"])
    return post


# ── Posting ──────────────────────────────────────────────────────────────────
def after_ok(e: dict[str, Any], queue: list[dict[str, Any]], now: datetime) -> bool:
    """An entry with `after` (the Arabic twin of a breaking Short, founder 2026-12-06) waits until the entry it names
    is approved and `after_minutes` have passed since that one's time: the English Short always goes out first."""
    first_id = e.get("after")
    if not first_id:
        return True
    first = next((x for x in queue if x.get("id") == first_id), None)
    if not first or not first.get("approved"):
        return False
    at = datetime.strptime(first["due"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return now >= at + timedelta(minutes=int(e.get("after_minutes", 60)))


def _ts(x: str) -> datetime:
    return datetime.strptime(x, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def story_key(entry_id: str) -> str:
    """The same story in both languages: `2026-W51#1` and `2026-W51-en#1`, `…-brk-x-en#1` and `…-brk-x-ar#1`."""
    return re.sub(r"-(en|ar)(?=#|$)", "", entry_id)


def _posted_at(e: dict[str, Any], skip: set[str] | frozenset[str]) -> list[datetime]:
    return [_ts(r["at"]) for p, r in e.get("posts", {}).items()
            if p not in skip and r.get("status") in OUT and r.get("at")]


def own_spacing(s: dict[str, Any]) -> set[str]:
    """Platforms with their own rhythm (per_platform.<p>.own_spacing, founder 2026-12-25): the shared gap does not
    hold them, and a post there does not count towards it. platform_rule spaces them."""
    return {p for p, r in (s.get("per_platform") or {}).items() if (r or {}).get("own_spacing")}


def last_posted(e: dict[str, Any], skip: set[str] | frozenset[str] = frozenset()) -> datetime | None:
    ats = _posted_at(e, skip)
    return max(ats) if ats else None


def first_posted(e: dict[str, Any], skip: set[str] | frozenset[str] = frozenset()) -> datetime | None:
    """When the clip first went out anywhere. Spacing counts from here: a platform that catches up later (approved
    later, or retried) must not restart the gap (founder 2026-12-14), and nor must a clip sent out again: its record
    keeps the first time as `first_post` (founder 2026-12-28, the TAMM Short voiced again)."""
    ats = _posted_at(e, skip) + [_ts(r["first_post"]["at"]) for p, r in e.get("posts", {}).items()
                                 if p not in skip and (r.get("first_post") or {}).get("at")]
    return min(ats) if ats else None


def repost_after(e: dict[str, Any], p: str) -> datetime | None:
    """For a clip sent out again on `p`: the time after which a post counts as the new one (an hour past the first,
    which Buffer may have made a little after its record). None for a clip that was never out there."""
    at = ((e.get("posts") or {}).get(p) or {}).get("first_post") or {}
    return _ts(at["at"]) + timedelta(hours=1) if at.get("at") else None


def spacing_ok(e: dict[str, Any], queue: list[dict[str, Any]], now: datetime, s: dict[str, Any]) -> str:
    """Empty when `e` may go out now; else why it waits (Instagram review 2026-12-13: three Reels in eight minutes
    on 3 Dec drew 120, 7 and 6 views). At most one clip per `min_gap_hours` across the queue, and the other
    language's version of the same story at least `twin_gap_hours` after the first. An entry already out on a
    platform is never held: its other platforms finish. Platforms with own_spacing are left out of all of it."""
    own = own_spacing(s)
    if last_posted(e, own):
        return ""
    gap, twin = float(s.get("min_gap_hours", 20)), float(s.get("twin_gap_hours", 24))
    key = story_key(e["id"])
    for x in queue:
        at = first_posted(x, own) if x is not e else None
        if not at:
            continue
        if now - at < timedelta(hours=gap):
            return f"{x['id']} went out {at:%a %H:%M} UTC; one clip per {gap:g} h"
        if story_key(x["id"]) == key and now - at < timedelta(hours=twin):
            return f"its other-language version went out {at:%a %H:%M} UTC; {twin:g} h apart"
    return ""


NAMES = {"tiktok": "TikTok", "youtube": "YouTube", "instagram": "Instagram", "facebook": "Facebook",
         "linkedin": "LinkedIn"}


def topic_of(e: dict[str, Any], s: dict[str, Any]) -> str:
    """The clip's topic: its own `topic` if set, else the first of social.topic_words whose word is in its title or
    question (TikTok review 2026-12-14: security and money stories drew 2.5-3x the views of policy ones)."""
    if e.get("topic"):
        return str(e["topic"])
    text = f"{e.get('title', '')} {e.get('question', '')}".lower()
    for topic, words in (s.get("topic_words") or {}).items():
        if any(str(w).lower() in text for w in words):
            return str(topic)
    return ""


RELEASES = Path(__file__).resolve().parents[2] / "data" / "releases.json"


def episode_times(now: datetime, path: Path | None = None) -> list[datetime]:
    """When each full episode went public or is due to (data/releases.json). One that is late counts as now."""
    path = path or RELEASES
    out = []
    for r in json.loads(path.read_text(encoding="utf-8")) if path.exists() else []:
        if r.get("status") == "public" and r.get("at"):
            out.append(_ts(r["at"]))
        elif r.get("status") == "waiting" and r.get("release_at"):
            out.append(max(_ts(r["release_at"]), now))
    return out


def daily_cap_ok(e: dict[str, Any], p: str, queue: list[dict[str, Any]], now: datetime, cap: int,
                 episodes: list[datetime]) -> bool:
    """True when posting `e` now leaves at most `cap` uploads in every 24 h stretch, counting the episodes still to
    come, so a Short never takes an episode's place (YouTube sends a viewer 3 alerts per channel in 24 h)."""
    day = timedelta(hours=24)
    times = [_ts(r["at"]) for x in queue if x is not e for r in [(x.get("posts") or {}).get(p) or {}]
             if r.get("status") in ("posted", "sending", "unconfirmed") and r.get("at")]
    near = sorted(t for t in [*times, *episodes, now] if now - day < t < now + day)
    return all(sum(start <= t < start + day for t in near) <= cap for start in near if start <= now)


def lead_rule(e: dict[str, Any], p: str, pp: dict[str, Any], queue: list[dict[str, Any]], now: datetime,
              s: dict[str, Any]) -> str:
    """per_platform.<p>.lead_lang (founder 2026-12-26, Facebook and Instagram: Arabic first, English kept): the
    story's lead-language version goes out on `p` first and is never held by the other one there; the other waits
    until the lead version is out on `p`, then `twin_gap_hours` more. A lead version that is approved and due only waits
    its turn, so the other never overtakes it. If the lead version is not ready (a breaking
    Arabic twin waits for the founder's `post <id>-ar`), the other waits at most `lead_wait_hours` after its due time
    and then goes alone. Empty when `e` may go out on `p` now; else why it waits."""
    lead = str(pp["lead_lang"])
    if e.get("lang", "en") == lead:
        return ""
    twin = float(s.get("twin_gap_hours", 24))
    key = story_key(e["id"])
    leads = [x for x in queue if x is not e and story_key(x["id"]) == key and x.get("lang") == lead]
    for x in leads:
        r = (x.get("posts") or {}).get(p) or {}
        if r.get("status") in OUT and r.get("at"):
            at = _ts(r["at"])
            if now - at < timedelta(hours=twin):
                return f"the {lead} version went out on {NAMES.get(p, p)} {at:%a %H:%M} UTC; {twin:g} h apart"
            return ""
        if r.get("status") in ("skipped", "failed"):
            return ""
        if x.get("approved") and r.get("status") == "queued" and now >= _ts(x["due"]):   # only waiting its turn
            return f"{NAMES.get(p, p)} leads with {lead}: that version is approved and goes first"
    if not leads and "-brk-" not in e["id"]:     # only breaking Shorts get a lead-language twin
        return ""
    until = _ts(e["due"]) + timedelta(hours=float(pp.get("lead_wait_hours", 12)))
    if now < until:
        return f"{NAMES.get(p, p)} leads with {lead}: waits for that version until {until:%a %H:%M} UTC"
    return ""


def gulf_story(e: dict[str, Any], s: dict[str, Any]) -> bool:
    """The clip's title names the Gulf, a country or city of it, or a well-known body there (social.gulf_words). The
    title only: nearly every question and hashtag line mentions the Gulf."""
    words = "|".join(re.escape(str(w)) for w in s.get("gulf_words") or [])
    return bool(words and re.search(rf"\b(?:{words})\b", str(e.get("title") or ""), re.I))


def story_age(e: dict[str, Any], now: datetime) -> int | None:
    """Days since a news Short's story day (its id begins with it); None for any other clip."""
    m = re.match(r"(\d{4}-\d{2}-\d{2})-brk-", str(e.get("id") or ""))
    return (now.date() - datetime.strptime(m[1], "%Y-%m-%d").date()).days if m else None


def youtube_title(e: dict[str, Any], s: dict[str, Any]) -> str:
    """The Short's title on YouTube: with `title_from_hook` its opening line, the fact people repeat, else its plain one."""
    yt = (s.get("per_platform") or {}).get("youtube") or {}
    line = str(e.get("hook") or "").strip().rstrip(".") if yt.get("title_from_hook") else ""
    return (line or e.get("title") or e["file"])[:90] + " #Shorts"


def for_platform(e: dict[str, Any], p: str, s: dict[str, Any]) -> dict[str, Any]:
    """The clip as `p` posts it: with `full_screen`, the full-screen cut made for TikTok in place of the usual file."""
    if ((s.get("per_platform") or {}).get(p) or {}).get("full_screen") and e.get("tiktok_url"):
        return {**e, "url": e["tiktok_url"], "file": e.get("tiktok_file") or e["file"]}
    return e


def platform_rule(e: dict[str, Any], p: str, queue: list[dict[str, Any]], now: datetime,
                  s: dict[str, Any]) -> tuple[str, str]:
    """A platform's own rules (social.per_platform.<p>) for one clip: ("skip", why), ("wait", why) or ("", "").
    topics + topics_until: while the tests run, only those topics go there; hour_utc: not before that hour on or
    after the clip's due day; until_hour_utc: with it, only between the two hours on any day; hours_utc: only between
    these two hours, and a clip due inside them goes the same day; min_gap_hours: that far after the platform's last
    post; own_spacing: the shared gap does not apply there, so the story's other language is
    kept twin_gap_hours apart here; max_per_24h: at most that many uploads in any 24 h, the episodes of
    data/releases.json included."""
    pp = (s.get("per_platform") or {}).get(p) or {}
    if not pp:
        return "", ""
    if (pp.get("topics") and f"{now:%Y-%m-%d}" <= str(pp.get("topics_until") or "9999")
            and str(e.get("due", ""))[:10] >= str(pp.get("topics_from") or "")):   # a clip due before the tests is spared
        topic = topic_of(e, s)
        if topic not in pp["topics"]:
            return "skip", f"{NAMES.get(p, p)} test until {pp.get('topics_until')}: {topic or 'no'} topic, not {'/'.join(pp['topics'])}"
    if (pp.get("gulf_only_lang") and e.get("lang", "en") == pp["gulf_only_lang"] and p not in (e.get("keep_on") or [])
            and f"{now:%Y-%m-%d}" <= str(pp.get("gulf_only_until") or "9999") and not gulf_story(e, s)):
        return "skip", f"{NAMES.get(p, p)} test until {pp.get('gulf_only_until')}: {pp['gulf_only_lang']} only for Gulf stories"
    age = story_age(e, now)
    if pp.get("max_age_days") is not None and age is not None and age > int(pp["max_age_days"]):
        return "skip", f"{NAMES.get(p, p)}: the story is {age} days old, news goes there within {pp['max_age_days']}"
    if pp.get("hour_utc") is not None:
        due = _ts(e["due"])
        slot = due.replace(hour=int(pp["hour_utc"]), minute=0, second=0, microsecond=0)
        if slot < due:
            slot += timedelta(days=1)
        if now < slot:
            return "wait", f"{p} slot {slot:%a %H:%M} UTC"
        if pp.get("until_hour_utc") is not None and not int(pp["hour_utc"]) <= now.hour < int(pp["until_hour_utc"]):
            return "wait", f"{p} posts between {pp['hour_utc']}:00 and {pp['until_hour_utc']}:00 UTC"
    if pp.get("hours_utc"):
        start, end = (int(h) for h in pp["hours_utc"])
        if not start <= now.hour < end:
            return "wait", f"{p} posts between {start}:00 and {end}:00 UTC"
    if pp.get("lead_lang"):
        held = lead_rule(e, p, pp, queue, now, s)
        if held:
            return "wait", held
    elif pp.get("own_spacing"):
        twin, mine = float(s.get("twin_gap_hours", 24)), first_posted(e)
        for x in queue:
            at = first_posted(x) if x is not e and story_key(x["id"]) == story_key(e["id"]) else None
            if at and (not mine or at < mine) and now - at < timedelta(hours=twin):
                return "wait", f"its other-language version went out {at:%a %H:%M} UTC; {twin:g} h apart"
    if pp.get("min_gap_hours"):
        gap = timedelta(hours=float(pp["min_gap_hours"]))
        for x in queue:
            r = (x.get("posts") or {}).get(p) or {}
            if x is not e and r.get("status") in OUT and r.get("at") and now - _ts(r["at"]) < gap:
                return "wait", f"{p} posted {x['id']} at {_ts(r['at']):%a %H:%M} UTC; {pp['min_gap_hours']} h apart"
    if pp.get("max_per_24h") and not daily_cap_ok(e, p, queue, now, int(pp["max_per_24h"]), episode_times(now)):
        return "wait", f"{NAMES.get(p, p)} already has {pp['max_per_24h']} uploads within 24 h, episodes included"
    return "", ""


def post_due(queue: list[dict[str, Any]], cfg: dict[str, Any], fetch: Callable[[dict[str, Any]], Path],
             posters: dict[str, Callable[[dict[str, Any], Path], dict[str, Any]]],
             now: datetime | None = None, only: str | None = None,
             persist: Callable[[], None] | None = None,
             tags: Callable[[dict[str, Any], str], dict[str, Any] | None] | None = None) -> list[str]:
    """Post every approved, due entry on each platform not yet done. Returns one line per attempt.

    `tags(entry, platform)` updates the caption's hashtags with one or two in use now, once per post and before the
    record says `sending`, so a retry and the duplicate check see the same text (publish/trending.py, 2026-12-31).

    `persist` saves the queue to disk. It is called before each post (the record says `sending`, attempts
    counted) and again the moment a service gives the post an id (`created`), so a run killed while waiting
    for a platform leaves a record the next run settles instead of posting again (2026-12-17)."""
    save = persist or (lambda: None)
    now = now or datetime.now(timezone.utc)
    lines, passed_over = [], []
    s = cfg.get("social", {})
    # Breaking Shorts first (news goes stale), the NEWEST first (founder 2026-12-22: oldest-first let a backlog send
    # 12 Dec stories ahead of 22 Dec news); other clips by due time, so with one clip a day the oldest weekly one waits.
    brk = sorted((e for e in queue if "-brk-" in e["id"]), key=lambda e: e.get("due", ""), reverse=True)
    order = brk + sorted((e for e in queue if "-brk-" not in e["id"]), key=lambda e: e.get("due", ""))
    for e in order:
        if only and e["id"] != only:
            continue
        if not e.get("approved") or _ts(e["due"]) > now:
            continue
        if not after_ok(e, queue, now):   # an Arabic twin goes out after its English Short (founder 2026-12-06)
            continue
        held = spacing_ok(e, queue, now, s)
        if held:
            if e.get("held") != held:
                lines.append(f"⏸️ {e['id']}: waits, {held}")
            e["held"] = held
        else:
            e.pop("held", None)
        # "unconfirmed": the platform may already show it, so only a person decides whether to send it again.
        waiting = [p for p, r in e["posts"].items() if r.get("status") not in DONE and (not held or p in own_spacing(s))]
        # A platform with no poster this run (secrets missing, or its token failed) is said, on the run and on
        # the entry, instead of being passed over: it stays queued and the run still passes.
        for p in waiting:
            if p not in posters:
                e["posts"][p]["note"] = "not connected this run (secrets missing or the token failed): still queued"
                passed_over.append(f"⏭️ {e['id']} {p}: not connected this run, not posted; still queued")
            else:
                e["posts"][p].pop("note", None)
        todo = []
        for p in [p for p in waiting if p in posters]:
            rule, why = platform_rule(e, p, queue, now, s)
            if rule == "skip":
                e["posts"][p].update(status="skipped", note=why)
                lines.append(f"⏭️ {e['id']} {p}: {why}")
            elif rule == "wait":
                e["posts"][p]["note"] = f"waits: {why}"
            else:
                e["posts"][p].pop("note", None) if str(e["posts"][p].get("note", "")).startswith("waits:") else None
                todo.append(p)
        if not todo:
            continue
        try:
            local = fetch(e)
        except Exception as exc:  # noqa: BLE001 — one Short's file must not stop the run (2026-12-12 review, H2)
            for p in todo:
                e["posts"][p]["error"] = f"file not fetched: {exc}"[:500]
            lines.append(f"❌ {e['id']}: file not fetched, nothing sent; tries again next run ({exc})")
            continue
        for p in todo:
            r = e["posts"][p]
            if tags and not r.get("attempts") and not r.get("hashtags"):
                try:
                    seen = tags(e, p)
                except Exception as exc:  # noqa: BLE001 — hashtags never hold back a post
                    seen = None
                    log.warning("Hashtags of %s on %s left as they were: %s", e["id"], p, str(exc)[:200])
                if seen:
                    r["hashtags"] = seen
                    if seen["added"]:
                        lines.append(f"#️⃣ {e['id']} {p}: {' '.join(seen['added'])} in"
                                     + (f", {' '.join(seen['dropped'])} out" if seen["dropped"] else ""))
            r["attempts"] = int(r.get("attempts", 0)) + 1
            stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
            # On disk before the call: from here a killed run can no longer lead to a second post.
            r.pop("ref", None)
            r.update(status="sending", at=stamp)
            if getattr(posters[p], "via", ""):      # the route, so a later run knows whom to ask about it
                r["via"] = posters[p].via
            save()

            def _took(ref: str, via: str, r=r) -> None:
                r.update(ref=ref, via=via)
                save()
            token = _CREATED.set(_took)
            try:
                mine = for_platform(e, p, s)
                if mine is not e:
                    r["cut"] = e.get("tiktok_variant", "D")     # so the test's posts can be told apart
                res = posters[p](mine, fetch(mine) if mine is not e else local)
            except Unconfirmed as exc:
                r.update(status="unconfirmed", ref=exc.ref or r.get("ref", ""), error=str(exc)[:500], at=stamp)
                if exc.via:
                    r["via"] = exc.via
                after = "settled next run" if r.get("via") == "buffer" else "check it by hand"
                lines.append(f"⚠️ {e['id']} {p}: may already be live, not sent again; {after} ({exc})")
                continue
            except Exception as exc:  # noqa: BLE001 — one platform failing must not stop the others
                if r.get("ref"):     # the service had taken it before failing: it may be live, never resend
                    r.update(status="unconfirmed", error=str(exc)[:500])
                    lines.append(f"⚠️ {e['id']} {p}: may already be live, not sent again; settled next run ({exc})")
                    continue
                r.update(status="failed", error=str(exc)[:500])
                if r["attempts"] >= int(cfg.get("social", {}).get("max_attempts", 3)):
                    r["status"] = "skipped"
                lines.append(f"❌ {e['id']} {p}: {exc}")
                continue
            finally:
                _CREATED.reset(token)
            # The post is out: record it first, so nothing below can turn it back into a retry.
            r.update(status="posted", at=stamp)
            r.pop("error", None)
            r.pop("ref", None)
            r.update({("platform_status" if k == "status" else k): v for k, v in dict(res or {}).items()
                      if k not in ("at", "attempts")})                    # TikTok returns its own status
            lines.append(f"✅ {e['id']} {p}: {res}")
    return [scrub(x) for x in lines + passed_over]


def settle_unconfirmed(queue: list[dict[str, Any]], buffer: "Buffer", now: datetime | None = None,
                       lost_after_min: int = 45) -> list[str]:
    """Ask Buffer again about posts a run left `unconfirmed` because its status check outlasted the wait
    (2026-12-11: an Arabic TikTok Short was live while the record said unconfirmed). Sent: recorded as posted
    with its link. Buffer error: an ordinary `failed`, so the usual retry and attempt limit apply (Buffer says
    nothing went out). Still sending, or the status cannot be read: left unconfirmed for the next run.

    Also the records a killed run left `sending` (2026-12-17). With a Buffer id they are asked like the rest.
    Without one (killed before Buffer answered), Buffer's recent posts are searched for the same text: found, it
    is settled from there; not found after `lost_after_min` minutes, Buffer never took it, so it is an ordinary
    `failed` and the usual retry applies. A `sending` record on any other route becomes `unconfirmed`."""
    now = now or datetime.now(timezone.utc)
    lines = []
    for e in queue:
        for p, r in e.get("posts", {}).items():
            if r.get("status") == "sending" and r.get("via") != "buffer":
                r.update(status="unconfirmed", error=f"the run stopped while posting to {p}; it may be live")
                lines.append(f"⚠️ {e['id']} {p}: the run stopped mid-post; may already be live, not sent again")
                continue
            if r.get("status") == "sending" and not r.get("ref"):
                text = (e.get("captions") or {}).get(p) or e.get("title", "")
                try:
                    since = _ts(r["at"]) - timedelta(hours=1) if r.get("at") else None
                    hit = buffer.find(p, text, since)
                except Exception as exc:  # noqa: BLE001 — try again next run
                    lines.append(f"⏳ {e['id']} {p}: Buffer's recent posts not read ({str(exc)[:120]}); asking again next run")
                    continue
                if hit:
                    r["ref"] = hit["id"]
                elif r.get("at") and now - _ts(r["at"]) >= timedelta(minutes=lost_after_min):
                    r.update(status="failed", error=f"Buffer {p}: the run stopped before Buffer took the post; not in Buffer")
                    lines.append(f"🔁 {e['id']} {p}: never reached Buffer; posted again by the usual retry")
                    continue
                else:
                    lines.append(f"⏳ {e['id']} {p}: not in Buffer yet; asking again next run")
                    continue
            if r.get("status") not in IN_FLIGHT or not r.get("ref"):
                continue
            if r.get("via") != "buffer" and not str(r.get("error", "")).startswith("Buffer "):
                continue
            pid = str(r["ref"])
            try:
                st = buffer.status(pid)
            except Exception as exc:  # noqa: BLE001 — try again next run
                lines.append(f"⏳ {e['id']} {p}: Buffer post {pid} status not read ({str(exc)[:120]}); asking again next run")
                continue
            if st["status"] == "sent":
                for k in ("ref", "error"):
                    r.pop(k, None)
                r.update(status="posted", buffer_id=pid, url=st["url"], via="buffer")
                lines.append(f"✅ {e['id']} {p}: confirmed live through Buffer: {st['url'] or pid}")
            elif st["status"] == "error":
                r.pop("ref", None)
                r.update(status="failed", via="buffer", error=f"Buffer {p}: {st['error'] or 'publishing failed'}"[:500])
                lines.append(f"❌ {e['id']} {p}: Buffer could not publish it ({st['error'] or 'no reason given'}); retried as usual")
            else:
                r["status"] = "unconfirmed"     # Buffer has it; never "sending" again, so never posted twice
                lines.append(f"⏳ {e['id']} {p}: Buffer post {pid} still {st['status'] or 'unknown'}; asking again next run")
    return lines


def youtube_poster(cfg: dict[str, Any]):
    from pipeline.google_auth import client
    from pipeline.publish import youtube_upload as yu
    yt = client("youtube")

    def post(e: dict[str, Any], local: Path) -> dict[str, Any]:
        title = youtube_title(e, cfg.get("social", {}))
        body = {"snippet": {"title": title, "description": e["captions"]["youtube"],
                            "tags": cfg["publish"].get("tags_en" if e["lang"] == "en" else "tags", [])[:30],
                            "categoryId": yu.CATEGORY_SCIENCE_TECH, "defaultLanguage": e["lang"],
                            "defaultAudioLanguage": e["lang"]},
                "status": {"privacyStatus": cfg.get("social", {}).get("youtube_privacy", "public"),
                           "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}}
        vid = yu._insert(yt, body, local, notify=cfg.get("social", {}).get("youtube_shorts_notify", True))
        cover = yu.set_short_cover(yt, vid, local.with_name(e["cover"]) if e.get("cover") else None)
        from pipeline.publish import playlists
        lists = playlists.place(yt, vid, e.get("title", ""), e["captions"].get("linkedin", ""), "short", cfg)
        comment = ask_first(yt, vid, e)
        return {"url": f"https://youtube.com/shorts/{vid}", "cover": cover, **({"playlists": lists} if lists else {}),
                **({"first_comment": comment} if comment else {})}
    return post


def instagram_poster(cfg: dict[str, Any]):
    token = os.environ["INSTAGRAM_TOKEN"]
    try:   # keep the 60-day token alive: refresh every run, store the new one if we can
        new = Instagram.refresh(token)
        if new and new != token:
            store_secret("INSTAGRAM_TOKEN", new)
            token = new
    except Exception as exc:  # noqa: BLE001 — a fresh token (under a day old) cannot be refreshed yet
        log.info("Instagram token not refreshed: %s", exc)
    ig = Instagram(token, cfg.get("social", {}).get("instagram_api_version", "v23.0"))

    def post(e: dict[str, Any], _local: Path) -> dict[str, Any]:
        mid = ig.post_reel(e["url"], e["captions"]["instagram"], cover_url=e.get("cover_jpg_url", ""))
        first = ig.comment(mid, first_comment_line(e)) if first_comment_line(e) else ""
        return {"media_id": mid, "ai_label": ig.ai_label, **({"cover": ig.cover} if e.get("cover_jpg_url") else {}),
                **({"first_comment": first} if first else {})}
    return post


def facebook_page() -> "FacebookPage":
    return FacebookPage(os.environ["FACEBOOK_PAGE_ID"], os.environ["FACEBOOK_PAGE_TOKEN"])


def instagram_own_app_poster(cfg: dict[str, Any], fallback: Callable | None = None):
    """Reels through our own Meta app (2026-12-12): the Facebook-login token `INSTAGRAM_GRAPH_TOKEN` (EAA…, a
    system-user token with no expiry) on graph.facebook.com, for the account `social.instagram_user_id`.
    Returns None when the account id is missing or the token does not answer, so the relay keeps carrying
    Instagram. A refusal before anything is published sends that Reel through `fallback` (the relay) instead;
    a failure at the publish call may have gone out, so it is `Unconfirmed` and never sent again."""
    s = cfg.get("social", {})
    uid = str(s.get("instagram_user_id") or os.environ.get("INSTAGRAM_USER_ID") or "")
    if not uid:
        log.warning("Instagram own app: no account id (social.instagram_user_id): not used")
        return None
    ig = Instagram(os.environ["INSTAGRAM_GRAPH_TOKEN"], s.get("instagram_api_version", "v23.0"), base=FB_GRAPH, uid=uid)
    try:
        ig.whoami()
    except Exception as exc:  # noqa: BLE001 — a refused token must not stop Instagram: the relay carries it
        log.warning("Instagram own app not available this run: %s", exc)
        return None

    def post(e: dict[str, Any], local: Path) -> dict[str, Any]:
        try:
            mid = ig.post_reel(e["url"], e["captions"]["instagram"], cover_url=e.get("cover_jpg_url", ""))
        except Exception as exc:  # noqa: BLE001 — a network error at the publish call is as unsure as an API one
            if ig.stage == "publish":
                raise Unconfirmed(f"Instagram own app: publish call failed, the Reel may be live ({exc})") from exc
            if not fallback:
                raise
            log.warning("Instagram own app refused the Reel before publishing, using the relay: %s", exc)
            res = dict(fallback(e, local) or {})
            res["note"] = f"own app refused ({exc})"[:300] + "; went through the relay"
            return res
        first = ig.comment(mid, first_comment_line(e)) if first_comment_line(e) else ""
        return {"media_id": mid, "url": ig.permalink(mid), "via": "own app", "ai_label": ig.ai_label,
                **({"cover": ig.cover} if e.get("cover_jpg_url") else {}),
                **({"first_comment": first} if first else {})}
    return post


def facebook_poster(cfg: dict[str, Any], fallback: Callable | None = None):
    """Page Reels with our own Page token. A refusal before anything is published sends that Reel through
    `fallback` (the relay) instead; a failure at the publish call may have gone out, so it is `Unconfirmed`
    and never sent again (2026-12-12)."""
    fb = FacebookPage(os.environ["FACEBOOK_PAGE_ID"], os.environ["FACEBOOK_PAGE_TOKEN"],
                      cfg.get("social", {}).get("facebook_api_version", "v23.0"))

    def post(e: dict[str, Any], local: Path) -> dict[str, Any]:
        text = e["captions"].get("facebook") or e["captions"].get("instagram") or e.get("title", "")
        try:
            vid = fb.post_reel(e["url"], text)
        except Exception as exc:  # noqa: BLE001
            if fb.stage == "publish":
                raise Unconfirmed(f"Facebook own token: publish call failed, the Reel may be live ({exc})") from exc
            if not fallback:
                raise
            log.warning("Facebook own token refused the Reel before publishing, using the relay: %s", exc)
            res = dict(fallback(e, local) or {})
            res["note"] = f"own token refused ({exc})"[:300] + "; went through the relay"
            return res
        return {"video_id": vid, "url": f"https://www.facebook.com/reel/{vid}",
                **({"via": "own app", "ai_label": fb.ai_label} if fb.ai_label else {})}
    return post


def tiktok_poster(cfg: dict[str, Any]):
    data = TikTok.refresh(os.environ["TIKTOK_CLIENT_KEY"], os.environ["TIKTOK_CLIENT_SECRET"],
                          os.environ["TIKTOK_REFRESH_TOKEN"])
    if data.get("refresh_token") and data["refresh_token"] != os.environ["TIKTOK_REFRESH_TOKEN"]:
        store_secret("TIKTOK_REFRESH_TOKEN", data["refresh_token"])
    tt = TikTok(data["access_token"])
    wanted = cfg.get("social", {}).get("tiktok_privacy", "PUBLIC_TO_EVERYONE")
    mode = cfg.get("social", {}).get("tiktok_mode", "inbox")

    def post(e: dict[str, Any], local: Path) -> dict[str, Any]:
        return tt.post_video(local, e["captions"]["tiktok"], wanted, mode=mode)
    return post


def buffer_tiktok_poster(cfg: dict[str, Any], buf: "Buffer"):
    """TikTok through Buffer (founder 2026-11-25): Buffer is a TikTok-approved partner, so the post goes out
    public, where our own unaudited app may only fill the founder's drafts. While no TikTok channel is connected
    in Buffer, the Short still goes to his drafts through our own app. Any other Buffer failure is raised, never
    retried as a draft: the post may already be live."""
    native = None

    def post(e: dict[str, Any], local: Path) -> dict[str, Any]:
        nonlocal native
        try:
            return buf.post("tiktok", e["captions"].get("tiktok") or e.get("title", ""), video_url=e.get("tiktok_url") or e["url"],
                            dedupe_days=int(cfg.get("social", {}).get("dedupe_days", 7)),
                            **({"made_after": again} if (again := repost_after(e, "tiktok")) else {}),
                            # founder 2026-12-17: the footage cover on TikTok too, not the opening frame
                            thumbnail_url=str(e.get("cover_jpg_url") or ""))
        except RuntimeError as exc:
            if "not connected in Buffer" not in str(exc) or not all(os.environ.get(k) for k in NEEDS["tiktok"]):
                raise
            log.warning("TikTok: %s; sending it to the drafts instead", exc)
            native = native or tiktok_poster(cfg)
            return native(e, local)
    post.via = "buffer"
    return post


def linkedin_poster(cfg: dict[str, Any]):
    li = LinkedIn(os.environ["LINKEDIN_TOKEN"], str(cfg.get("social", {}).get("linkedin_version", "202610")))

    def post(e: dict[str, Any], local: Path) -> dict[str, Any]:
        cover = next((p for p in (local.with_name(e.get(k) or "-") for k in ("cover_jpg", "cover")) if p.is_file()), None)
        return li.post_video(local, e["captions"]["linkedin"], e.get("title") or e["file"], cover=cover)
    return post


def follow_line(s: dict[str, Any], lang: str = "en") -> str:
    """Where else to follow the show, for captions that show links: Instagram and TikTok (founder 2026-11-28,
    replacing the WhatsApp Channel, which is no longer promoted). Empty when none is set."""
    links = " · ".join(f"{name}: {url}" for name, url in (s.get("follow") or {}).items())
    return ("\nFollow us: " if lang == "en" else "\nتابعونا: ") + links if links else ""


def channels_line(cfg: dict[str, Any], have: Callable[[str], bool] | None = None) -> str:
    """Where a Short goes, for the messages that ask the founder to approve one (release_status.channels_line)."""
    from pipeline.publish import release_status as rs
    return rs.channels_line(cfg, have or rs.in_env)


def posters(cfg: dict[str, Any]) -> dict[str, Callable]:
    """The platforms whose secrets are present (a platform not yet connected is simply not posted to)."""
    need = NEEDS            # one table, shared with the messages that say where a release goes
    make = {"youtube": youtube_poster, "instagram": instagram_poster, "facebook": facebook_poster, "tiktok": tiktok_poster,
            "linkedin": linkedin_poster}
    out = {}
    via = relay()
    for p in cfg.get("social", {}).get("platforms", PLATFORMS):
        if p == "tiktok" and cfg.get("social", {}).get("tiktok_via") == "buffer" and os.environ.get("BUFFER_API_KEY"):
            out[p] = buffer_tiktok_poster(cfg, Buffer(os.environ["BUFFER_API_KEY"]))
        elif p == "facebook" and all(os.environ.get(k) for k in need[p]):
            out[p] = facebook_poster(cfg, relay_poster(p, via) if via else None)   # the relay stays as its fallback
        elif all(os.environ.get(k) for k in need[p]):
            try:
                out[p] = make[p](cfg)
            except Exception as exc:  # noqa: BLE001 — a broken token on one platform must not stop the others
                log.warning("%s not available this run: %s", p, exc)
        elif p == "instagram" and os.environ.get("INSTAGRAM_GRAPH_TOKEN") and (
                own := instagram_own_app_poster(cfg, relay_poster(p, via) if via else None)):
            out[p] = own                               # our own Meta app; the relay stays as its fallback
        elif via and p in ("instagram", "facebook"):   # no token of its own: through Composio or Buffer
            out[p] = relay_poster(p, via)
        else:
            log.warning("%s not connected (secrets missing): skipped", p)
    return out
