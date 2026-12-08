"""Growth numbers the dashboard lacked (founder 2026-12-08): follower counts off YouTube, and YouTube thumbnail
impressions with their click-through rate. Read by scripts/channel.py on every dashboard run; written to
data/dashboard by pipeline/publish/dashboard.py.

Followers, where an API really gives them:
    Instagram   Graph API user field `followers_count` (own token), else Composio's INSTAGRAM_GET_USER_INFO
    Facebook    Page fields `followers_count` / `fan_count` (own Page token), else Composio's
                FACEBOOK_LIST_MANAGED_PAGES with those fields
    TikTok      /v2/user/info/ field `follower_count`: needs the scope `user.info.stats`, which our app does not
                ask for (scripts/connect.py TT_SCOPES), so TikTok refuses it until the app is re-connected with it
    LinkedIn    none: a personal profile gets no follower statistics from the API. Read by hand.

Impressions and click-through: the YouTube Analytics API (v2/reports) has no thumbnail metrics. They come from the
YouTube Reporting API's bulk "reach" report for channels (added 2026-01-15; columns `video_thumbnail_impressions`
and `video_thumbnail_impressions_ctr` per day and video). That API works through a job: it is created once, the
first daily files arrive within about 48 hours, and each file stays for 60 days, so the days are kept in
data/dashboard/youtube_reach_daily.csv and added up from there.

Every read fails soft: a refusal, a missing field or no answer gives None (an empty cell) and a line in the log,
never an exception and never a made-up zero.
"""
from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any, Callable, Mapping

import requests

TT = "https://open.tiktokapis.com"
GRAPH = "https://graph.facebook.com/v23.0"
REPORTING = "https://youtubereporting.googleapis.com/v1"
REACH_COLS = ["date", "video_id", "impressions", "ctr", "report_created"]
IMPRESSIONS, CTR = "video_thumbnail_impressions", "video_thumbnail_impressions_ctr"


def _count(x: Any) -> int | None:
    """A follower count as a whole number, or None for anything that is not one."""
    if isinstance(x, bool) or x is None:
        return None
    try:
        n = int(str(x).replace(",", "").strip())
    except ValueError:
        return None
    return n if n >= 0 else None


def _first(d: Any, *keys: str) -> int | None:
    """The first of `keys` that holds a count, in an answer or in its `data` wrapper."""
    for layer in (d, (d or {}).get("data") if isinstance(d, dict) else None):
        if isinstance(layer, dict):
            for k in keys:
                if (n := _count(layer.get(k))) is not None:
                    return n
    return None


def _try(platform: str, sources: list[tuple[str, Callable[[], int | None]]], say=print) -> int | None:
    """The first source that gives a number. A source that refuses is logged and the next one tried."""
    for name, read in sources:
        try:
            n = read()
        except Exception as exc:  # noqa: BLE001 — a missing follower count must never stop the report
            say(f"{platform} followers via {name}: {str(exc)[:200]}")
            continue
        if n is not None:
            return n
        say(f"{platform} followers via {name}: no count in the answer")
    return None


# ── Followers ────────────────────────────────────────────────────────────────
def instagram_direct(token: str, http=requests) -> int | None:
    from pipeline.publish.social import Instagram
    return _first(Instagram(token, http=http)._get("me", fields="followers_count"), "followers_count")


def instagram_composio(via) -> int | None:
    """Composio names the tool; its arguments are not documented, so the Graph-style ones are tried first and
    the bare call second."""
    try:
        d = via._run("INSTAGRAM_GET_USER_INFO", ig_user_id="me", fields="id,username,followers_count")
    except RuntimeError:
        d = via._run("INSTAGRAM_GET_USER_INFO")
    return _first(d, "followers_count")


def facebook_direct(page_id: str, token: str, http=requests) -> int | None:
    from pipeline.publish.social import _ok
    r = http.get(f"{GRAPH}/{page_id}", params={"fields": "followers_count,fan_count", "access_token": token}, timeout=60)
    return _first(_ok(r, "Facebook"), "followers_count", "fan_count")


def facebook_composio(via, page_id: str = "") -> int | None:
    pages = via._run("FACEBOOK_LIST_MANAGED_PAGES", fields="id,name,followers_count,fan_count").get("data") or []
    page = next((p for p in pages if str(p.get("id")) == str(page_id)), pages[0] if len(pages) == 1 else None)
    return _first(page, "followers_count", "fan_count") if page else None


def tiktok_followers(token: str, http=requests) -> int | None:
    """Raises when TikTok refuses (without the scope user.info.stats it answers scope_not_authorized)."""
    from pipeline.publish.social import _ok
    r = http.get(f"{TT}/v2/user/info/", params={"fields": "follower_count"}, timeout=60,
                 headers={"Authorization": f"Bearer {token}"})
    data = _ok(r, "TikTok")
    err = data.get("error") or {}
    if err.get("code") not in (None, "ok"):
        raise RuntimeError(f"TikTok: {err.get('code')}: {err.get('message')}")
    return _first((data.get("data") or {}).get("user"), "follower_count")


def _tiktok_token(env: Mapping[str, str], http=requests) -> str:
    """A day's access token. TikTok may hand back a new refresh token: it is stored, as the poster does."""
    from pipeline.publish import social
    data = social.TikTok.refresh(env["TIKTOK_CLIENT_KEY"], env["TIKTOK_CLIENT_SECRET"], env["TIKTOK_REFRESH_TOKEN"],
                                 http=http)
    if data.get("refresh_token") and data["refresh_token"] != env["TIKTOK_REFRESH_TOKEN"]:
        social.store_secret("TIKTOK_REFRESH_TOKEN", data["refresh_token"])
    return data["access_token"]


def followers(env: Mapping[str, str], http=requests, via=None, say=print) -> dict[str, int | None]:
    """Followers per platform key, None where the platform gave none. `via`: a social.Composio (made from the
    environment when not given). TikTok is read only when its three secrets are in the environment."""
    if via is None and env.get("COMPOSIO_API_KEY"):
        from pipeline.publish import social
        via = social.Composio(env["COMPOSIO_API_KEY"], env.get("COMPOSIO_USER_ID", ""), env.get("FACEBOOK_PAGE_ID", ""),
                              http=http)
    page = env.get("FACEBOOK_PAGE_ID", "")
    ig = ([("its own token", lambda: instagram_direct(env["INSTAGRAM_TOKEN"], http))] if env.get("INSTAGRAM_TOKEN") else []) \
        + ([("Composio", lambda: instagram_composio(via))] if via else [])
    fb = ([("its own token", lambda: facebook_direct(page, env["FACEBOOK_PAGE_TOKEN"], http))]
          if page and env.get("FACEBOOK_PAGE_TOKEN") else []) \
        + ([("Composio", lambda: facebook_composio(via, page))] if via else [])
    tt = [("its own API", lambda: tiktok_followers(_tiktok_token(env, http), http))] \
        if all(env.get(k) for k in ("TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN")) else []
    return {"instagram": _try("instagram", ig, say), "facebook": _try("facebook", fb, say),
            "tiktok": _try("tiktok", tt, say), "linkedin": None}


# ── YouTube thumbnail impressions and click-through (Reporting API, bulk) ────
def reach_type(types: list[dict[str, Any]]) -> str:
    """The channel reach report among the Reporting API's report types ('' when it is not offered): the id is
    taken from YouTube's own list, never typed here."""
    ids = sorted(str(t.get("id", "")) for t in types
                 if str(t.get("id", "")).startswith("channel_reach") and not t.get("deprecateTime"))
    return ids[-1] if ids else ""


def parse_reach(text: str, created: str = "") -> list[dict[str, Any]]:
    """One report file (CSV; the columns are found by the header row, as YouTube asks) as daily rows per video.
    A row without a video, a date or a readable impressions number is left out."""
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        day, vid = str(r.get("date") or "").strip(), str(r.get("video_id") or "").strip()
        try:
            shown = int(float(r.get(IMPRESSIONS) or ""))
        except ValueError:
            continue
        if not vid or len(day) != 8 or not day.isdigit():
            continue
        try:
            ctr: float | str = float(r.get(CTR) or "")
        except ValueError:
            ctr = ""
        out.append({"date": f"{day[:4]}-{day[4:6]}-{day[6:]}", "video_id": vid, "impressions": shown, "ctr": ctr,
                    "report_created": created})
    return out


def read_reach(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def merge_reach(old: list[dict[str, Any]], new: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """YouTube re-issues a day's file when its numbers change: the newest file for a day replaces that day."""
    newest: dict[str, str] = {}
    for r in [*old, *new]:
        newest[r["date"]] = max(newest.get(r["date"], ""), str(r.get("report_created", "")))
    rows = [r for r in [*old, *new] if str(r.get("report_created", "")) == newest[r["date"]]]
    seen, out = set(), []
    for r in reversed(rows):                       # the later copy of the same day and video wins
        key = (r["date"], r["video_id"], str(r.get("report_created", "")))
        if key not in seen:
            seen.add(key)
            out.append(r)
    return sorted(out, key=lambda r: (r["date"], r["video_id"]))


def video_reach(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Per video: thumbnail impressions over the days held, and the click-through rate in per cent (clicks over
    impressions, so busy days weigh more). YouTube documents the rate as clicks divided by impressions; should
    the file carry per cents instead (any value above 1), it is read as per cents."""
    def num(x: Any) -> float | None:
        try:
            return float(x)
        except (TypeError, ValueError):
            return None
    per_cent = any((num(r.get("ctr")) or 0) > 1 for r in rows)
    acc: dict[str, list[float]] = {}
    for r in rows:
        shown, ctr = num(r.get("impressions")), num(r.get("ctr"))
        if not shown or shown < 0:
            continue
        a = acc.setdefault(str(r["video_id"]), [0.0, 0.0, 0.0])
        a[0] += shown
        if ctr is not None:
            a[1] += shown
            a[2] += shown * (ctr / 100 if per_cent else ctr)
    return {v: {"impressions": int(shown), "ctr_pct": round(100 * clicks / rated, 2) if rated else None}
            for v, (shown, rated, clicks) in acc.items()}


def _pages(http, url: str, tok: str, key: str, **params) -> list[dict[str, Any]]:
    out, page = [], ""
    for _ in range(20):
        r = http.get(url, params={**params, **({"pageToken": page} if page else {})}, timeout=60,
                     headers={"Authorization": f"Bearer {tok}"})
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code} {url.rsplit('/', 1)[-1]}: {str(getattr(r, 'text', ''))[:200]}")
        d = r.json()
        out += d.get(key) or []
        page = d.get("nextPageToken") or ""
        if not page:
            break
    return out


def update_reach(path: Path, tok: str, http=requests, say=print) -> str:
    """Bring data/dashboard/youtube_reach_daily.csv up to date and say what happened. The reporting job is made
    on the first run; until YouTube has written its first files there is nothing to read. Never raises."""
    try:
        jobs = [j for j in _pages(http, f"{REPORTING}/jobs", tok, "jobs")
                if str(j.get("reportTypeId", "")).startswith("channel_reach")]
        if not jobs:
            kind = reach_type(_pages(http, f"{REPORTING}/reportTypes", tok, "reportTypes"))
            if not kind:
                return "not available: YouTube offers this channel no reach report"
            r = http.post(f"{REPORTING}/jobs", json={"reportTypeId": kind, "name": "dashboard reach"}, timeout=60,
                          headers={"Authorization": f"Bearer {tok}"})
            if r.status_code != 200:
                return f"not available: the reach job was refused (HTTP {r.status_code}: {str(r.text)[:200]})"
            return f"reporting job {kind} created: YouTube writes the first daily files within about 48 hours"
        old = read_reach(path)
        last = max((str(r.get("report_created", "")) for r in old), default="")
        reports = sorted(_pages(http, f"{REPORTING}/jobs/{jobs[0]['id']}/reports", tok, "reports",
                                **({"createdAfter": last} if last else {})),
                         key=lambda x: str(x.get("createTime", "")))
        new: list[dict[str, Any]] = []
        for rep in reports:
            if not rep.get("downloadUrl") or str(rep.get("createTime", "")) <= last:
                continue
            r = http.get(rep["downloadUrl"], headers={"Authorization": f"Bearer {tok}"}, timeout=120)
            if r.status_code != 200:
                say(f"reach report {rep.get('id')}: HTTP {r.status_code}")
                break                              # stop here, so the next run starts again from this file
            new += parse_reach(r.text, str(rep.get("createTime", "")))
        if new:
            rows = merge_reach(old, new)
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=REACH_COLS, extrasaction="ignore")
                w.writeheader()
                w.writerows(rows)
        return f"{len(reports)} new report files, {len(new)} daily rows added" if reports else \
            ("no new report files" if old else "no report files yet (the first arrive about 48 hours after the job is made)")
    except Exception as exc:  # noqa: BLE001 — impressions are a nicety; the dashboard goes out without them
        say(f"YouTube impressions: {str(exc)[:300]}")
        return f"not available: {str(exc)[:200]}"
