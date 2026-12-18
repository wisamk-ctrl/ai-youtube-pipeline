"""Mark the English title of a published Arabic video with (Arabic) (founder 2026-12-18).

    python scripts/youtube_mark_arabic.py <video id> [<video id> ...]          → shows what would change
    python scripts/youtube_mark_arabic.py <video id> [<video id> ...] apply    → updates the English title
    python scripts/youtube_mark_arabic.py all [apply]                          → every public or scheduled video on the channel

New uploads get the mark from the description builder (publish/description.py, mark_arabic); this is for a video
uploaded before. Only the English translation's title changes: the Arabic title, both descriptions and every other
translation stay as they are. A video that is not Arabic, has no English translation or is already marked is left."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def marked(video: dict) -> dict | None:
    """The video's translations with the English title marked, or None when there is nothing to change."""
    from pipeline.publish.description import mark_arabic
    loc = video.get("localizations") or {}
    en = loc.get("en") or {}
    if not str(video.get("snippet", {}).get("defaultLanguage", "")).startswith("ar") or not en.get("title"):
        return None
    title = mark_arabic(en["title"])
    return None if title == en["title"] else {**loc, "en": {**en, "title": title}}


def on_the_channel(video: dict) -> bool:
    """Public, unlisted or scheduled: a private video with no release time (a replaced upload) is left alone."""
    st = video.get("status") or {}
    return st.get("privacyStatus") != "private" or bool(st.get("publishAt"))


def channel_video_ids(yt) -> list[str]:
    uploads = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0][
        "contentDetails"]["relatedPlaylists"]["uploads"]
    ids, token = [], None
    while True:
        res = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50,
                                      pageToken=token).execute()
        ids += [i["contentDetails"]["videoId"] for i in res.get("items", [])]
        token = res.get("nextPageToken")
        if not token:
            return ids


def main(video_ids: list[str], apply: bool) -> int:
    from pipeline.google_auth import client
    yt = client("youtube")
    everything = video_ids == ["all"]
    if everything:
        video_ids = channel_video_ids(yt)
    for video_id in video_ids:
        items = yt.videos().list(part="snippet,localizations,status", id=video_id).execute().get("items") or []
        if everything and items and not on_the_channel(items[0]):
            continue
        new = marked(items[0]) if items else None
        if not new:
            print(f"= {video_id}: nothing to change" if items else f"? {video_id}: not found")
            continue
        print(f"{'✏️' if apply else '→'} {video_id}: {items[0]['localizations']['en']['title']} → {new['en']['title']}")
        if apply:
            yt.videos().update(part="localizations", body={"id": video_id, "localizations": new}).execute()
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "apply"]
    if not args:
        sys.exit(__doc__)
    sys.exit(main(args, "apply" in sys.argv[1:]))
