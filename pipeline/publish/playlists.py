"""Topic playlists, filled at upload (founder 2026-11-26: keep viewers watching the next video).

Every episode goes into the weekly-episodes playlist and every Short into the Shorts playlist; both also go into
each topic playlist whose words appear in the title or text (config publish.playlists). A playlist that does not
exist yet is created, public. Placing a video never fails an upload or a release: errors are logged and returned.
Quota: playlists.list 1 unit a page, playlists.insert and playlistItems.insert 50 each."""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]


def rules(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    return list(cfg.get("publish", {}).get("playlists") or [])


def pick(title: str, text: str, kind: str, cfg: dict[str, Any]) -> list[str]:
    """Playlist titles for a video: those for its kind (episode or short) whose words appear in its title or the
    first paragraph of its text. Hashtags and the rest of a description (sources, links) are left out: the house
    hashtags carry #ChatGPT and an episode's source list names every company (2026-11-26 preview)."""
    lead = re.sub(r"#\w+", " ", (text or "").strip()).split("\n\n")[0]
    hay = f"{title}\n{lead}"
    out = []
    for r in rules(cfg):
        if kind not in (r.get("kinds") or ["episode", "short"]):
            continue
        words = r.get("match") or []
        if not words or any(re.search(rf"(?<![A-Za-z]){re.escape(w)}", hay, re.I) for w in words):
            out.append(r["title"])
    return out


def existing(yt) -> dict[str, str]:
    """The channel's playlists, title → id."""
    found, token = {}, None
    while True:
        res = yt.playlists().list(part="snippet", mine=True, maxResults=50, pageToken=token).execute()
        for p in res.get("items", []):
            found[p["snippet"]["title"]] = p["id"]
        token = res.get("nextPageToken")
        if not token:
            return found


def ensure(yt, titles: list[str], cfg: dict[str, Any], have: dict[str, str] | None = None) -> dict[str, str]:
    have = existing(yt) if have is None else have
    desc = {r["title"]: r.get("description", "") for r in rules(cfg)}
    for t in titles:
        if t not in have:
            res = yt.playlists().insert(part="snippet,status", body={
                "snippet": {"title": t, "description": desc.get(t, "")},
                "status": {"privacyStatus": "public"}}).execute()
            have[t] = res["id"]
            log.info("Playlist created: %s", t)
    return have


def in_playlist(yt, playlist_id: str, video_id: str) -> bool:
    """False also when YouTube does not know the playlist yet: a playlist created seconds ago answers 404 to
    playlistItems.list for a while (2026-11-26 backfill), while playlistItems.insert already works."""
    try:
        res = yt.playlistItems().list(part="id", playlistId=playlist_id, videoId=video_id, maxResults=1).execute()
    except Exception as exc:  # noqa: BLE001
        if "404" in str(exc):
            return False
        raise
    return bool(res.get("items"))


def place(yt, video_id: str, title: str, text: str, kind: str, cfg: dict[str, Any],
          have: dict[str, str] | None = None) -> list[str]:
    """Adds the video to its playlists; returns the titles it is now in (or an error line). Never raises."""
    titles = pick(title, text, kind, cfg)
    if not titles:
        return []
    try:
        have = ensure(yt, titles, cfg, have)
        for t in titles:
            if not in_playlist(yt, have[t], video_id):
                yt.playlistItems().insert(part="snippet", body={"snippet": {
                    "playlistId": have[t], "resourceId": {"kind": "youtube#video", "videoId": video_id}}}).execute()
        return titles
    except Exception as exc:  # noqa: BLE001 — a playlist is a nicety; the video is already out
        log.warning("Playlists not updated for %s: %s", video_id, exc)
        return [f"error: {str(exc)[:200]}"]


_SERIES_BADGE = re.compile(r"^(?P<series>.+?)\s*·\s*EP\s*(?P<ep>\d+)$", re.IGNORECASE)


def series_of(week: str, root: Path = ROOT) -> tuple[str, int] | None:
    """(series name, episode number) from reviewed/<week>/meta.yaml `series_badge`; None for a weekly episode."""
    import yaml
    f = root / "reviewed" / week / "meta.yaml"
    if not f.exists():
        return None
    m = _SERIES_BADGE.match(str((yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("series_badge") or "").strip())
    return (" ".join(m.group("series").upper().split()), int(m.group("ep"))) if m else None


def series_playlist_title(info: dict[str, Any], lang: str) -> str:
    return f"{info['name_en']}: the full series" if lang == "en" else f"{info['name_ar']}: السلسلة كاملة"


def series_playlist_about(info: dict[str, Any], lang: str) -> str:
    about, n = info.get("about_en" if lang == "en" else "about_ar", ""), info.get("episodes")
    if lang == "en":
        return f"The {n}-part series \"{info['name_en']}\": {about}. English edition, in episode order."
    return f"سلسلة «{info['name_ar']}» في {n} حلقات: {about}. النسخة العربية، بترتيب الحلقات."


def place_series(yt, video_id: str, week: str, cfg: dict[str, Any], have: dict[str, str] | None = None,
                 root: Path = ROOT) -> str:
    """An evergreen episode goes into its series playlist for its edition, at its place in episode order (founder
    2026-12-17: "you'll find the whole series" on the channel; the release order is not the episode order). Returns
    the playlist's title, "" for a weekly episode or an unknown series, or an error line. Never raises."""
    got = series_of(week, root)
    info = ((cfg.get("publish") or {}).get("series") or {}).get(got[0]) if got else None
    if not info:
        return ""
    lang = "en" if week.endswith("-en") else "ar"
    title = series_playlist_title(info, lang)
    try:
        have = existing(yt) if have is None else have
        if title not in have:
            res = yt.playlists().insert(part="snippet,status", body={
                "snippet": {"title": title, "description": series_playlist_about(info, lang), "defaultLanguage": lang},
                "status": {"privacyStatus": "public"}}).execute()
            have[title] = res["id"]
            log.info("Playlist created: %s", title)
        pid = have[title]
        if in_playlist(yt, pid, video_id):
            return title
        # Its place: after every episode with a lower number already in the playlist.
        ids, token = [], None
        try:
            while True:
                res = yt.playlistItems().list(part="contentDetails", playlistId=pid, maxResults=50, pageToken=token).execute()
                ids += [i["contentDetails"]["videoId"] for i in res.get("items", [])]
                token = res.get("nextPageToken")
                if not token:
                    break
        except Exception as exc:  # noqa: BLE001 — a playlist made seconds ago answers 404: it is empty
            if "404" not in str(exc):
                raise
        f = root / "data" / "releases.json"
        weeks = {r.get("video_id"): str(r.get("week", "")) for r in (json.loads(f.read_text(encoding="utf-8")) if f.exists() else [])}
        eps = [(series_of(weeks.get(i, ""), root) or ("", 10 ** 6))[1] for i in ids]
        position = sum(1 for n in eps if n < got[1])
        yt.playlistItems().insert(part="snippet", body={"snippet": {
            "playlistId": pid, "position": position,
            "resourceId": {"kind": "youtube#video", "videoId": video_id}}}).execute()
        return title
    except Exception as exc:  # noqa: BLE001 — a playlist is a nicety; the video is already out
        log.warning("Series playlist not updated for %s: %s", video_id, exc)
        return f"error: {str(exc)[:200]}"


def latest_episode_url(root: Path = ROOT, lang: str | None = None) -> str:
    """The newest public episode on YouTube (data/releases.json), or ''. With `lang`, the newest in that language
    (2026-12-12: the English GITEX Shorts would have linked to the Arabic edition, released an hour later)."""
    f = root / "data" / "releases.json"
    rel = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    public = [r for r in rel if r.get("status") == "public" and r.get("video_id")]
    if lang:
        from pipeline.language import week_language
        public = [r for r in public if week_language(str(r.get("week") or "")) == lang] or public
    public.sort(key=lambda r: str(r.get("at") or r.get("release_at") or ""))
    return f"https://youtu.be/{public[-1]['video_id']}" if public else ""


SOURCES_HEAD = ("Sources:", "المصادر:")


def description_sources(description: str, limit: int) -> list[str]:
    """The first `limit` lines of the sources list a published description carries, under its own heading (the
    heading comes first). [] when the description has no list or `limit` is 0. Nothing is written here: the lines
    are the ones the description builder already published."""
    lines = description.splitlines()
    at = next((n for n, x in enumerate(lines) if x.strip() in SOURCES_HEAD), None)
    if at is None or limit <= 0:
        return []
    got = []
    for x in lines[at + 1:]:
        if not x.strip():
            break
        got.append(x.strip())
    return [lines[at].strip(), *got[:limit]] if got else []


def first_comment_text(cfg: dict[str, Any], previous_url: str = "", description: str = "", lang: str = "en") -> str:
    """The channel's own first comment on a new episode: a question for the comments, and the previous episode.
    With publish.first_comment.sources set (0 = off, the default) it also lists that many of the episode's sources,
    read from its published description, so the sourcing shows where viewers talk (channel strategy 2026-12-06).
    The Arabic edition's comment is in Arabic (`first_comment.ar`); the sources setting is shared."""
    c = base = cfg.get("publish", {}).get("first_comment") or {}
    if lang == "ar":
        c = c.get("ar") or {"question": "أيّ أخبار هذا الأسبوع يهمّ شركتك أكثر؟ أخبرنا في التعليقات.",
                             "previous": "فاتتك حلقة الأسبوع الماضي؟"}
    lines = [c.get("question", "Which of this week's stories matters most for your company? Tell us below.")]
    src = description_sources(description, int(base.get("sources") or 0))
    if src:
        lines.append("\n".join(src))
    if previous_url:
        lines.append(f"{c.get('previous', 'Missed last week?')} {previous_url}")
    return "\n\n".join(lines)


def post_comment(yt, video_id: str, text: str) -> str:
    res = yt.commentThreads().insert(part="snippet", body={"snippet": {
        "videoId": video_id, "topLevelComment": {"snippet": {"textOriginal": text}}}}).execute()
    return res.get("id", "")
