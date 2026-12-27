"""
Full articles behind Google News headlines, and syndicated copies counted once.

A Google News RSS item carries only a headline and the publisher's name, so a script line
«حسب رويترز …» used to be checked against a headline. This module, best effort and never
fatal:

  * resolves the news.google.com link to the publisher's own URL,
  * fetches the page and keeps the article text (a small readability pass: the <p> blocks
    of the main content, scripts/navigation/footers removed),
  * with a per-request timeout and a cap on fetches per run; any failure keeps the headline.

Syndicated copies (one wire story republished by several outlets, or the same headline
under two watched names) are detected by near-identical headline or opening text, and the
copy from the best-tier publisher is kept, so one story counts once.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import re
import time
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse

import requests

from pipeline.ingestion.publishers import load_publishers
from pipeline.ingestion.text_utils import BROWSER_HEADERS, strip_html, truncate
from pipeline.models import NewsItem

log = logging.getLogger(__name__)

_URL_IN_BYTES = re.compile(rb"https?://[\x21-\x7e]+")
_DROP_BLOCKS = re.compile(r"<(script|style|noscript|nav|header|footer|aside|form|figure|svg)\b.*?</\1>", re.S | re.I)
_PARA = re.compile(r"<p\b[^>]*>(.*?)</p>", re.S | re.I)
_ARTICLE = re.compile(r"<article\b[^>]*>(.*?)</article>", re.S | re.I)
_TIER_RANK = {"A": 0, "B": 1, "C": 2, "R": 3}


def _is_google(url: str) -> bool:
    return (urlparse(url).hostname or "").endswith("news.google.com")


def _decode_legacy(article_id: str) -> str:
    """Older Google News ids are base64 of a protobuf that contains the URL in clear."""
    try:
        raw = base64.urlsafe_b64decode(article_id + "=" * (-len(article_id) % 4))
    except Exception:  # noqa: BLE001
        return ""
    m = _URL_IN_BYTES.search(raw)
    return m.group(0).decode("ascii", "ignore") if m else ""


def _decode_batchexecute(article_id: str, timeout: float) -> str:
    """Current ids need Google's own decoder endpoint, with a signature read from the article page."""
    page = requests.get(f"https://news.google.com/rss/articles/{article_id}", headers=BROWSER_HEADERS, timeout=timeout)
    page.raise_for_status()
    sg = re.search(r'data-n-a-sg="([^"]+)"', page.text)
    ts = re.search(r'data-n-a-ts="([^"]+)"', page.text)
    if not (sg and ts):
        return ""
    inner = ('["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],'
             f'"X","X",1,[1,1,1],1,1,null,0,0,null,0],"{article_id}",{ts.group(1)},"{sg.group(1)}"]')
    body = "f.req=" + quote(json.dumps([[["Fbv4je", inner]]]))
    r = requests.post("https://news.google.com/_/DotsSplashUi/data/batchexecute", data=body, timeout=timeout,
                      headers={**BROWSER_HEADERS, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
    r.raise_for_status()
    parsed = json.loads(r.text.split("\n\n", 1)[1])[:-2]
    return str(json.loads(parsed[0][2])[1])


def resolve_google_news(url: str, timeout: float) -> str:
    """The publisher's URL behind a news.google.com link, or "" when it cannot be resolved."""
    if not _is_google(url):
        return url
    m = re.search(r"/articles/([^/?#]+)", url)
    if not m:
        return ""
    found = _decode_legacy(m.group(1))
    if found and not _is_google(found):
        return found
    try:
        found = _decode_batchexecute(m.group(1), timeout)
    except Exception as exc:  # noqa: BLE001 — best effort
        log.debug("Google News decode failed for %s: %s", url, exc)
        return ""
    return found if isinstance(found, str) and found.startswith("http") and not _is_google(found) else ""


def extract_text(page_html: str) -> str:
    """A minimal readability pass: paragraphs of the <article> (or the page), boilerplate dropped."""
    if not isinstance(page_html, str):
        return ""
    doc = _DROP_BLOCKS.sub(" ", page_html)
    scope = max(_ARTICLE.findall(doc), key=len, default=doc)
    paras = [strip_html(p) for p in _PARA.findall(scope)]
    paras = [p for p in paras if len(p) >= 40 and not p.lower().startswith(("cookie", "sign up", "subscribe"))]
    return " ".join(paras)


def fetch_article(url: str, timeout: float, max_chars: int) -> str:
    r = requests.get(url, headers=BROWSER_HEADERS, timeout=timeout)
    r.raise_for_status()
    return truncate(extract_text(r.text), max_chars)


def enrich(items: list[NewsItem], opts: dict[str, Any]) -> int:
    """Replace headline-only Google News items with the publisher URL and article text, in place.

    Returns how many items gained text. Never raises: a failed item keeps its headline."""
    if not opts.get("enabled", False):
        return 0
    timeout, cap = float(opts.get("timeout_s", 8)), int(opts.get("max_items", 40))
    max_chars = int(opts.get("max_chars", 2500))
    gained = 0
    misses: dict[str, list[str]] = {}
    second: list[NewsItem] = []          # resolved but no text: a real-browser fetch may still read them
    for item in items[:cap]:
        try:
            target = resolve_google_news(item.url, timeout)
            if not target:
                misses.setdefault("unresolved", []).append(item.source)
                continue
            item.url = target
            text = fetch_article(target, timeout, max_chars)
            if len(text) > len(item.summary) + 80:
                item.summary = text
                gained += 1
            else:
                misses.setdefault("no text", []).append(_domain(target))
                second.append(item)
        except Exception as exc:  # noqa: BLE001 — paywall, 403, timeout: the headline stays
            log.debug("Article fetch failed for %s: %s", item.url, exc)
            misses.setdefault(miss_reason(exc), []).append(_domain(item.url))
            if not _is_google(item.url) and miss_reason(exc) != "http 401":   # 401: a paywall, no fetcher helps
                second.append(item)
    log.info("Articles: %d of %d Google News items now carry article text", gained, min(len(items), cap))
    if misses:
        log.info("Article misses: %s", miss_summary(misses))
    if second:
        gained += browser_fetch(second, opts.get("tinyfish") or {}, max_chars)
        still = [i for i in second if len(i.summary) < 300]
        if still:
            gained += firecrawl_fetch(still, opts.get("firecrawl") or {}, max_chars)
    return gained


# ── Real-browser fallback (founder 2026-12-21) ───────────────────────────────
# Half of the pages missed above are blocked (403) or built by script (no text), above all our regional sources:
# WAM, SPA, Arab News, Al Arabiya, Arabian Business (news-watch logs 18-21 Dec). TinyFish's fetch renders the page in
# a browser and read 4 of 5 of them in a test; it costs $0.001 a page past a free daily allowance.
TINYFISH_FETCH = "https://api.fetch.tinyfish.ai/"
TINYFISH_ENV = "TINYFISH_API_KEY"


def browser_fetch(items: list[NewsItem], opts: dict[str, Any], max_chars: int, http=requests) -> int:
    """Read the pages the plain fetch missed through TinyFish, 10 URLs a request, at most `max_per_run`.
    Returns how many items gained text; never raises."""
    import os
    key = os.environ.get(TINYFISH_ENV, "").strip()
    if not key or not opts.get("enabled", True) or os.environ.get("NO_SPEND"):
        return 0
    todo = items[:int(opts.get("max_per_run", 40))]
    by_url = {i.url: i for i in todo}
    gained, failed = 0, 0
    for n in range(0, len(todo), 10):
        batch = [i.url for i in todo[n:n + 10]]
        try:
            r = http.post(TINYFISH_FETCH, headers={"X-API-Key": key, "Content-Type": "application/json"},
                          json={"urls": batch, "format": "markdown",
                                "purpose": "Read news articles to fact-check an AI news show's script"},
                          timeout=float(opts.get("timeout_s", 90)))
            r.raise_for_status()
            data = r.json()
        except Exception as exc:  # noqa: BLE001 — the headlines stay
            log.warning("TinyFish fetch failed for %d pages: %s", len(batch), str(exc)[:200])
            failed += len(batch)
            continue
        for res in data.get("results", []):
            item = by_url.get(res.get("url")) or by_url.get(res.get("final_url"))
            text = truncate(" ".join(p.strip() for p in str(res.get("text") or "").split("\n") if len(p.strip()) >= 40),
                            max_chars)
            if item and len(text) > len(item.summary) + 80:
                item.summary = text
                gained += 1
        failed += len(data.get("errors", []))
    log.info("Articles: %d of %d missed pages read by TinyFish (%d failed)", gained, len(todo), failed)
    return gained


def miss_reason(exc: Exception) -> str:
    """Why a page gave no text (founder 2026-12-18: measure before buying a scraping service): an HTTP status
    such as "http 403" (blocked) or "http 401" (paywall), "timeout", or the error's type."""
    resp = getattr(exc, "response", None)
    if getattr(resp, "status_code", None):
        return f"http {resp.status_code}"
    if isinstance(exc, (TimeoutError, requests.Timeout)):
        return "timeout"
    return type(exc).__name__


def miss_summary(misses: dict[str, list[str]]) -> str:
    """"no text 4 (ft.com, bloomberg.com) · http 403 2 (reuters.com)": the misses by reason, most first.
    "no text" is a page that loaded without article paragraphs: a paywall, or a page built by script."""
    parts = []
    for reason, where in sorted(misses.items(), key=lambda kv: -len(kv[1])):
        names = ", ".join(dict.fromkeys(w for w in where if w))
        parts.append(f"{reason} {len(where)}" + (f" ({names})" if names else ""))
    return " · ".join(parts)


def _domain(url: str) -> str:
    return urlparse(url).netloc.removeprefix("www.") if url and not _is_google(url) else ""


# ── Syndication ──────────────────────────────────────────────────────────────
def is_syndicated(a: NewsItem, b: NewsItem, threshold: float = 0.82) -> bool:
    """Same story republished: near-identical headline, or the same opening paragraph."""
    if SequenceMatcher(None, a.normalized_title, b.normalized_title).ratio() >= threshold:
        return True
    pa, pb = a.summary[:300].lower(), b.summary[:300].lower()
    return len(pa) >= 200 and len(pb) >= 200 and SequenceMatcher(None, pa, pb).ratio() >= 0.9


def syndication_groups(items: list[NewsItem], threshold: float = 0.82) -> dict[str, str]:
    """item id → id of the first copy of its story, so callers can count a story once."""
    reps: list[NewsItem] = []
    out: dict[str, str] = {}
    for i in items:
        rep = next((r for r in reps if is_syndicated(i, r, threshold)), None)
        if rep is None:
            reps.append(i)
            rep = i
        out[i.id] = rep.id
    return out


def collapse_syndicated(items: list[NewsItem], threshold: float = 0.82) -> list[NewsItem]:
    """Keep one copy per story: the best-tier publisher's, then the longest text. Watched names merge."""
    pubs = load_publishers()
    ranked = sorted(items, key=lambda i: (_TIER_RANK.get(pubs.tier(i), 2), -len(i.summary)))
    kept: list[NewsItem] = []
    for i in ranked:
        dup = next((k for k in kept if is_syndicated(i, k, threshold)), None)
        if dup is None:
            kept.append(i)
        else:
            dup.entities = sorted(set(dup.entities) | set(i.entities))
    if len(kept) < len(items):
        log.info("Syndication: %d copies of %d stories collapsed", len(items) - len(kept), len(kept))
    order = {id(i): n for n, i in enumerate(items)}
    return sorted(kept, key=lambda i: order[id(i)])


# ── Last resort: Firecrawl's free tier (founder 2026-12-21) ──────────────────
# 1,000 pages a month free (firecrawl.dev/pricing, checked 2026-12-21; 401/403/429 answers are not charged). Only for
# pages the plain fetch and TinyFish both missed, regional sources first, a few a run, so the free tier is never passed.
FIRECRAWL_SCRAPE = "https://api.firecrawl.dev/v2/scrape"
FIRECRAWL_ENV = "FIRECRAWL_API_KEY"
_FIRECRAWL_USED = [0]          # pages sent in this process: a news-watch run calls enrich() three times
REGIONAL = ("wam.ae", "spa.gov.sa", "arabnews.com", "alarabiya.net", "arabianbusiness.com", "thenationalnews.com",
            "gulfnews.com", "khaleejtimes.com", "zawya.com", "gulfbusiness.com", "aawsat.com", "petra.gov.jo")


# Pages already read (founder 2026-12-27): 13 of 19 reads on 26-27 Dec were pages read hours before, so the same two WAM
# articles took both slots run after run and the other missed pages were never tried. The text is kept for
# `remember_days` in a file that only GitHub's Actions cache carries between runs: never committed, this repo is public.
ARTICLE_CACHE = Path(__file__).resolve().parents[2] / ".article-cache" / "firecrawl.json"


def _remembered(days: float, now: float) -> dict[str, dict[str, Any]]:
    try:
        kept = json.loads(ARTICLE_CACHE.read_text(encoding="utf-8")) if days else {}
        return {u: v for u, v in kept.items() if now - float(v["at"]) < days * 86400}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):   # no file yet, or a damaged one: start again
        return {}


def firecrawl_fetch(items: list[NewsItem], opts: dict[str, Any], max_chars: int, http=requests) -> int:
    """Read up to `max_per_run` still-missed pages through Firecrawl, regional sources first; never raises.
    A page read in the last `remember_days` is filled from memory and takes no slot; one that gave nothing is not
    tried again within them, and one that failed waits six hours."""
    days, now = float(opts.get("remember_days", 0)), time.time()
    memory = _remembered(days, now)
    known = 0
    for item in [i for i in items if i.url in memory]:
        text = truncate(str(memory[item.url].get("text") or ""), max_chars)
        if len(text) > len(item.summary) + 80:
            item.summary = text
            known += 1
    if known:
        log.info("Articles: %d pages filled from earlier Firecrawl reads", known)
    items = [i for i in items if i.url not in memory]
    return known + _firecrawl_new(items, opts, max_chars, http, memory, now, days)


def _firecrawl_new(items: list[NewsItem], opts: dict[str, Any], max_chars: int, http, memory: dict[str, dict[str, Any]],
                   now: float, days: float) -> int:
    key = os.environ.get(FIRECRAWL_ENV, "").strip()
    if not key or not opts.get("enabled", True) or os.environ.get("NO_SPEND"):
        return 0
    ranked = sorted(items, key=lambda i: not any(_domain(i.url).endswith(d) for d in REGIONAL))
    gained = 0
    left = max(0, int(opts.get("max_per_run", 2)) - _FIRECRAWL_USED[0])
    todo = ranked[:left]
    if not todo:
        return 0
    _FIRECRAWL_USED[0] += len(todo)
    for item in todo:
        try:
            r = http.post(FIRECRAWL_SCRAPE, headers={"Authorization": f"Bearer {key}"},
                          json={"url": item.url, "formats": ["markdown"], "onlyMainContent": True},
                          timeout=float(opts.get("timeout_s", 90)))
            r.raise_for_status()
            md = str((r.json().get("data") or {}).get("markdown") or "")
        except Exception as exc:  # noqa: BLE001 — the headline stays
            log.warning("Firecrawl fetch failed for %s: %s", _domain(item.url), str(exc)[:200])
            memory[item.url] = {"at": now - days * 86400 + 6 * 3600, "text": ""}
            continue
        text = truncate(" ".join(p.strip() for p in md.split("\n") if len(p.strip()) >= 40), max_chars)
        memory[item.url] = {"at": now, "text": text}
        if len(text) > len(item.summary) + 80:
            item.summary = text
            gained += 1
    if days:
        try:
            ARTICLE_CACHE.parent.mkdir(exist_ok=True)
            ARTICLE_CACHE.write_text(json.dumps(memory, ensure_ascii=False), encoding="utf-8")
        except OSError as exc:
            log.warning("Could not keep the Firecrawl reads: %s", exc)
    log.info("Articles: %d of %d pages read by Firecrawl (%s)", gained, len(todo),
             ", ".join(_domain(i.url) for i in todo))
    return gained
