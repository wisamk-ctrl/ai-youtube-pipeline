"""A playlist for each evergreen series and edition, and the series line on the episodes already uploaded
(founder 2026-12-17: "this is part of a series ... if you want to watch the rest, go to the channel").

    python scripts/series_playlists.py           # preview: prints what would be created, added and changed
    python scripts/series_playlists.py apply     # creates the playlists (public), adds the uploaded episodes in
                                                 # episode order, and adds the series line to their descriptions

Which videos: data/releases.json entries whose week is an evergreen episode (reviewed/<week>/meta.yaml carries a
`series_badge`) and whose status is not "replaced". Titles, subjects and names: `publish.series` in the settings.
Running it twice changes nothing: a playlist that exists is reused, a video already in it is not added again, and a
description that already names the series is left alone. New uploads get the line from the description builder;
put the printed playlist links in `publish.series.<name>.playlist_en / playlist_ar` so they use them too."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

LIMIT = 5000   # YouTube's description limit
_BADGE = re.compile(r"^(?P<series>.+?)\s*·\s*EP\s*(?P<ep>\d+)$", re.IGNORECASE)


def episodes(releases: list[dict], metas: dict[str, dict]) -> list[dict]:
    """[{week, video_id, series, ep, lang}] for the evergreen episodes on the channel, by series, edition, episode."""
    out = []
    for r in releases:
        week, vid = str(r.get("week", "")), r.get("video_id")
        m = _BADGE.match(str((metas.get(week) or {}).get("series_badge") or "").strip())
        if not (m and vid) or r.get("status") == "replaced":
            continue
        out.append({"week": week, "video_id": vid, "series": " ".join(m.group("series").upper().split()),
                    "ep": int(m.group("ep")), "lang": "en" if week.endswith("-en") else "ar"})
    seen, uniq = set(), []
    for e in sorted(out, key=lambda e: (e["series"], e["lang"], e["ep"])):
        if e["video_id"] not in seen:
            seen.add(e["video_id"])
            uniq.append(e)
    return uniq


def playlist_title(info: dict, lang: str) -> str:
    return (f"{info['name_en']}: the full series" if lang == "en" else f"{info['name_ar']}: السلسلة كاملة")


def playlist_about(info: dict, lang: str) -> str:
    about = info.get("about_en" if lang == "en" else "about_ar", "")
    n = info.get("episodes")
    if lang == "en":
        return f"The {n}-part series \"{info['name_en']}\": {about}. English edition, in episode order."
    return f"سلسلة «{info['name_ar']}» في {n} حلقات: {about}. النسخة العربية، بترتيب الحلقات."


def with_series(desc: str, lines: list[str], names: list[str]) -> str | None:
    """The description with the series lines after its first paragraph, or None when nothing should change (it
    already names the series, there is nothing to add, or the result would pass YouTube's limit)."""
    if not lines or any(n and n in desc for n in names):
        return None
    parts = desc.strip().split("\n\n", 1)
    new = parts[0] + "\n\n" + "\n".join(lines) + ("\n\n" + parts[1] if len(parts) > 1 else "")
    return new if len(new) <= LIMIT else None


def main(apply: bool) -> int:
    import yaml
    from pipeline.publish import description as d
    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    series = (cfg.get("publish") or {}).get("series") or {}
    metas = {f.parent.name: (yaml.safe_load(f.read_text(encoding="utf-8")) or {})
             for f in (ROOT / "reviewed").glob("*/meta.yaml")}
    eps = episodes(json.loads((ROOT / "data" / "releases.json").read_text(encoding="utf-8")), metas)
    from pipeline.google_auth import client
    from pipeline.publish import playlists as pl
    yt = client("youtube")
    have = pl.existing(yt)
    links: dict[str, dict[str, str]] = {}
    for name, info in series.items():
        for lang in ("en", "ar"):
            title = playlist_title(info, lang)
            if title not in have and apply:
                res = yt.playlists().insert(part="snippet,status", body={
                    "snippet": {"title": title, "description": playlist_about(info, lang),
                                "defaultLanguage": lang},
                    "status": {"privacyStatus": "public"}}).execute()
                have[title] = res["id"]
                print(f"created playlist: {title}")
            elif title not in have:
                print(f"would create playlist: {title}")
            if title in have:
                links.setdefault(name, {})[lang] = f"https://www.youtube.com/playlist?list={have[title]}"
    for e in eps:
        info = series.get(e["series"])
        if not info:
            print(f"{e['week']}: series {e['series']!r} is not in publish.series; skipped")
            continue
        title, link = playlist_title(info, e["lang"]), links.get(e["series"], {}).get(e["lang"], "")
        if apply and not pl.in_playlist(yt, have[title], e["video_id"]):
            yt.playlistItems().insert(part="snippet", body={"snippet": {
                "playlistId": have[title], "resourceId": {"kind": "youtube#video", "videoId": e["video_id"]}}}).execute()
            print(f"{e['week']}: added to «{title}»")
        elif not apply:
            print(f"{e['week']} ({e['video_id']}): would go into «{title}»")
        v = yt.videos().list(part="snippet,localizations", id=e["video_id"]).execute().get("items") or []
        if not v:
            print(f"{e['week']}: video {e['video_id']} not found; description not changed")
            continue
        sn, loc = v[0]["snippet"], v[0].get("localizations") or {}
        names = [info.get("name_en", ""), info.get("name_ar", "")]
        plan = {"series_badge": metas[e["week"]]["series_badge"]}
        new = with_series(sn.get("description", ""), d.series_lines(plan, cfg, e["lang"], link), names)
        new_loc, changed_loc = dict(loc), False
        for code, body in loc.items():
            other = "en" if code.startswith("en") else "ar" if code.startswith("ar") else ""
            if not other or code == sn.get("defaultLanguage"):
                continue
            got = with_series(body.get("description", ""),
                              d.series_lines(plan, cfg, other, links.get(e["series"], {}).get(other, "")), names)
            if got:
                new_loc[code] = {**body, "description": got}
                changed_loc = True
        if not new and not changed_loc:
            print(f"{e['week']}: description already names the series; left alone")
            continue
        if not apply:
            print(f"{e['week']}: description would gain the series line" + (" (and its translation)" if changed_loc else ""))
            continue
        body = {"id": e["video_id"], "snippet": {**sn, "description": new or sn.get("description", "")}}
        parts = "snippet"
        if changed_loc:
            body["localizations"], parts = new_loc, "snippet,localizations"
        yt.videos().update(part=parts, body=body).execute()
        print(f"{e['week']}: description updated" + (" (and its translation)" if changed_loc else ""))
    print("===== SERIES_PLAYLISTS " + json.dumps(links, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(len(sys.argv) > 1 and sys.argv[1] == "apply"))
