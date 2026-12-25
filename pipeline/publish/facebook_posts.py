"""Stories and picture posts on the Facebook Page (founder 2026-12-25;
docs/superpowers/specs/2026-12-25-facebook-stories-posts-design.md).

A Reel that went out on the Page in the last day also goes out as a Story. The week's slides and one picture go out
only after the founder's reply on the "Facebook posts" issue, one a day. What was sent is kept in data/facebook.json
({"story:<queue id>": {...}, "<week>/slides": {...}, "<week>/picture": {...}}), apart from the Reels queue, so a fault
here cannot touch it. scripts/facebook.py runs this; .github/workflows/facebook.yml schedules it.
"""
from __future__ import annotations

import html
import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable

WINDOW_H = 24          # a Story follows its Reel within a day, or not at all
GAP_H = 24             # approved posts, one a day
MAX_ATTEMPTS = 3
MAX_STORY_S = 60       # Meta: "A video story can not exceed 60 seconds" (Page Stories API, read 2026-12-25)
KINDS = ("slides", "picture")
LANGS = ("en", "ar")
_FMT = "%Y-%m-%dT%H:%M:%SZ"

Ledger = dict[str, dict[str, Any]]


def _ts(x: str) -> datetime:
    return datetime.strptime(x + "+0000", _FMT + "%z")


def load(path: Path) -> Ledger:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def put(path: Path, key: str, r: dict[str, Any]) -> None:
    """Save one record into the file as it is on disk now: an approval that arrived meanwhile stays. The file is
    public, so tokens are taken out (requests quotes the whole URL when a connection fails)."""
    from pipeline.publish.social import _scrubbed
    data = {**load(path), key: _scrubbed(r)}
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _open(r: dict[str, Any] | None) -> bool:
    """May still be sent: never tried, approved, or failed before publishing with tries left."""
    return not r or r.get("status") == "approved" or (
        r.get("status") == "failed" and int(r.get("attempts", 0)) < MAX_ATTEMPTS)


def due_stories(queue: list[dict[str, Any]], ledger: Ledger, now: datetime) -> list[dict[str, Any]]:
    """Queue entries whose Reel went out on the Page within the last day and whose Story has not, oldest first."""
    out = []
    for e in queue:
        r = (e.get("posts") or {}).get("facebook") or {}
        if (r.get("status") == "posted" and r.get("at") and timedelta(0) <= now - _ts(r["at"]) < timedelta(hours=WINDOW_H)
                and _open(ledger.get(f"story:{e['id']}"))):
            out.append(e)
    return sorted(out, key=lambda e: e["posts"]["facebook"]["at"])


def due_posts(ledger: Ledger, now: datetime) -> list[str]:
    """Approved posts whose time has come, oldest first; none within a day of the last one sent."""
    posts = {k: r for k, r in ledger.items() if not k.startswith("story:")}
    if any(r.get("status") in ("posted", "sending", "unconfirmed") and r.get("at")
           and now - _ts(r["at"]) < timedelta(hours=GAP_H) for r in posts.values()):
        return []
    return sorted((k for k, r in posts.items() if r.get("due") and _open(r) and _ts(r["due"]) <= now),
                  key=lambda k: posts[k]["due"])


def settle(ledger: Ledger) -> dict[str, str]:
    """A run that died mid-post left `sending`: it may be live, so it is never sent again. {key: what to report}"""
    lines = {}
    for k, r in ledger.items():
        if r.get("status") == "sending":
            r.update(status="unconfirmed", error="the run stopped while posting; it may be live")
            lines[k] = f"⚠️ {k}: the run stopped mid-post; check the Page, not sent again"
    return lines


def send(key: str, ledger: Ledger, page, call: Callable[[], str], persist: Callable[[str], None], now: datetime) -> str:
    """Run `call` (which returns the post's id) once and record it. The record is saved before the call, and nothing
    is sent when that fails, so a lost run can never lead to a second post. Once the publish call was made, any
    failure is doubtful."""
    from pipeline.publish.social import scrub
    before = dict(ledger.get(key) or {})
    r = ledger[key] = {**before, "status": "sending", "attempts": int(before.get("attempts", 0)) + 1, "at": now.strftime(_FMT)}
    page.stage = ""
    try:
        persist(key)
    except Exception as exc:  # noqa: BLE001 — not saved, so not sent
        ledger[key] = before
        return f"❌ {key}: not sent, its record could not be saved first ({scrub(str(exc))[:300]})"
    try:
        ref = call()
    except Exception as exc:  # noqa: BLE001 — recorded and reported; the run goes on to the next one
        doubtful, said = page.stage in ("publish", "done"), scrub(str(exc) or repr(exc))[:500]
        r.update(status="unconfirmed" if doubtful else "failed", error=said)
        return (f"⚠️ {key}: may already be live, not sent again; check the Page ({said})" if doubtful
                else f"❌ {key}: {said}")
    r.pop("error", None)
    r.update(status="posted", ref=ref, url=f"https://www.facebook.com/{ref}")
    return f"✅ {key}: {r['url']}"


# ── Approvals ────────────────────────────────────────────────────────────────
def edition(week: str, lang: str) -> str:
    return f"{week}-en" if lang == "en" else week


def latest_week(releases: list[dict[str, Any]]) -> str:
    """The newest weekly episode already public, as its Arabic week ('2026-W51'); '' when there is none."""
    weeks = [re.sub(r"-en$", "", e["week"]) for e in releases
             if e.get("status") == "public" and re.fullmatch(r"\d{4}-W\d{2}(-en)?", str(e.get("week", "")))]
    return max(weeks, default="")


def issue_title(week: str) -> str:
    return f"Facebook posts: {week}"


def issue_week(title: str) -> str:
    m = re.fullmatch(r"Facebook posts: (\d{4}-W\d{2})", title.strip())
    return m.group(1) if m else ""


def parse_reply(body: str) -> tuple[str, list[str]] | None:
    """`facebook slides` / `facebook picture`, with `en` or `ar` for one language only. Anything else: None."""
    first = (body.strip().splitlines() or [""])[0].strip().lower()
    m = re.fullmatch(r"facebook (slides|picture)(?: (en|ar))?", first)
    return (m.group(1), [m.group(2)] if m.group(2) else list(LANGS)) if m else None


def approve(ledger: Ledger, week: str, kind: str, langs: list[str], now: datetime,
            digests: dict[str, str] | None = None) -> list[str]:
    """Queue the approved posts a day apart after whatever is already sent or queued. Returns the new keys. `digests`
    (by language) ties the approval to the words the founder saw; a post skipped since can be approved again."""
    new = []
    for lang in langs:
        key = f"{edition(week, lang)}/{kind}"
        if key in ledger and ledger[key].get("status") != "skipped":
            continue
        times = [_ts(r.get("at") or r["due"]) for k, r in ledger.items()
                 if not k.startswith("story:") and r.get("status") != "skipped" and (r.get("at") or r.get("due"))]
        at = max([now, *(t + timedelta(hours=GAP_H) for t in times)])
        ledger[key] = {"status": "approved", "due": at.strftime(_FMT), "words": (digests or {}).get(lang, "")}
        new.append(key)
    return new


# ── Words and the picture ────────────────────────────────────────────────────
def picture_story(data: dict[str, Any]) -> dict[str, Any] | None:
    return next((s for s in data.get("stories", []) if str(s.get("number") or "").strip()), None)


def picture_html(data: dict[str, Any], lang: str) -> str:
    """One picture: the first story's number with its headline, or the week's question when no story has one."""
    from pipeline.publish import carousel
    ui, e, s = carousel._UI[lang], html.escape, picture_story(data)
    if s:
        size = min(200, 1500 // len(s["number"]))       # one line across the picture, whatever its length
        inner = (f'<div class="num"><span class="gold" style="font-size:{size}px">{e(s["number"])}</span></div>'
                 f'<p class="sub">{e(s.get("number_label", ""))}</p><div class="bar"></div><h2>{e(s["headline"])}</h2>')
    else:
        inner = f'<h1>{e(data.get("question", ""))}</h1><div class="bar"></div><p class="sub">{e(ui["ask"])}</p>'
    tag = f'<div class="tag">{e(ui["show"])}<b>.</b></div>'
    return carousel.document([f'<section class="page cover">{tag}{inner}</section>'], lang)


def alt_texts(data: dict[str, Any], kind: str, count: int) -> list[str]:
    """What each picture says, for screen readers, in slide order."""
    if kind == "picture":
        s = picture_story(data)
        return [" ".join(x for x in (s["number"], s.get("number_label", ""), s["headline"]) if x) if s
                else data.get("question", "")]
    alts = [data.get("cover", ""), *(s["headline"] for s in data["stories"])]
    alts += [data["question"]] if data.get("question") else []
    return (alts + [data.get("close", "")] * count)[:count]


def text(data: dict[str, Any], cfg: dict[str, Any], lang: str, link: str, kind: str) -> str:
    from pipeline.publish.description import hashtag_set
    s = cfg.get("social", {})
    tags = hashtag_set([*data.get("hashtags", []), *s.get(f"hashtags_{lang}", [])], lang,
                       (s.get("hashtag_limits") or {}).get("facebook", 3))
    if kind == "slides":
        body = [data["post"].strip()]
    else:
        st = picture_story(data)
        body = [st["headline"], st.get("what", ""), data.get("question", "")] if st else [data.get("question", "")]
    more = (f"Full episode: {link}" if lang == "en" else f"الحلقة الكاملة: {link}") if link else ""
    return "\n\n".join(x for x in (*body, more, " ".join(tags)) if x)
