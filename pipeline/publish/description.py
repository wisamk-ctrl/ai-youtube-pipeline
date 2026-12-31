"""
The YouTube description, built only from what the week already holds (never made up):

    Arabic hook          the cold open as approved in script.md (or plan.hook_ar if the plan has one)
    chapters             "00:00 …" from the script's [Section] titles at their times in the FINAL
                         video (timeline.json from phase post). YouTube shows chapters only when
                         there are ≥ 3, the first at 00:00 and each ≥ 10 s; when that cannot be met
                         the section titles are listed as plain headlines instead.
    sources              the items the source map cites (else the plan's items), tier A/B outlets
                         when any are present; radar notes and mailto links never
    stock credits        Pixabay / Pexels authors from credits.json
    disclosure           AI digital twin + informational-only line, then the hashtags

English title/description go into the Data API `localizations` field when the plan has English
fields. YouTube rejects '<' and '>' in titles and descriptions, so they are stripped.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

DESC_LIMIT = 5000
TITLE_LIMIT = 100
MIN_CHAPTER_S = 10.0
DISCLOSURE_AR = ("تنويه: يقدّم هذه الحلقة توأم رقمي لوسام مولّد بالذكاء الاصطناعي، بموافقة وسام. "
                 "المحتوى للمعلومات العامة فقط وليس نصيحة استثمارية أو قانونية.")
DISCLOSURE_EN = ("Note: this episode is presented by Wissam's AI digital twin, with his consent. "
                 "Informational only; not investment or legal advice.")


def clean(text: str) -> str:
    return re.sub(r"[<>]", "", text or "").strip()


# ── Chapters ────────────────────────────────────────────────────────────────
def fmt_time(t: float) -> str:
    s = int(t)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"


def chapters(sections: list[tuple[str, float]], duration: float | None = None,
             min_len: float = MIN_CHAPTER_S) -> list[tuple[float, str]]:
    """YouTube-valid chapters, or [] when they cannot be made valid.

    The first chapter is forced to 00:00. A chapter shorter than `min_len` gives way to the one after
    it (the content is still under the previous chapter); a last chapter shorter than `min_len`
    before the end is dropped. Fewer than 3 left → no chapters at all."""
    marks = sorted(((max(0.0, float(t)), clean(title)) for title, t in sections if clean(title)), key=lambda m: m[0])
    if not marks:
        return []
    kept = [(0.0, marks[0][1])]
    for t, title in marks[1:]:
        while len(kept) > 1 and t - kept[-1][0] < min_len:
            kept.pop()
        if t - kept[-1][0] >= min_len:
            kept.append((t, title))
    if duration is not None:
        while len(kept) > 1 and duration - kept[-1][0] < min_len:
            kept.pop()
    return kept if len(kept) >= 3 else []


def chapter_lines(ch: list[tuple[float, str]]) -> list[str]:
    return [f"{fmt_time(t)} {title}" for t, title in ch]


def load_sections(out_dir: Path, cfg: dict[str, Any]) -> tuple[list[tuple[str, float]], float | None]:
    """Section titles and final-video start times: timeline.json, else from script.md + the final
    captions (subtitles.final.srt carries the sting shift), else word-count estimates."""
    tl = out_dir / "timeline.json"
    if tl.exists():
        d = json.loads(tl.read_text(encoding="utf-8"))
        return [(s["title"], float(s["start"])) for s in d.get("sections", [])], d.get("duration")
    script = out_dir / "script.md"
    if not script.exists():
        return [], None
    from pipeline.post.packaging import section_marks
    srt = next((p for p in (out_dir / "subtitles.final.srt", out_dir / "subtitles.srt") if p.exists()), None)
    return section_marks(script.read_text(encoding="utf-8"), srt, int(cfg["scripting"]["words_per_minute"])), None


# ── Hook ────────────────────────────────────────────────────────────────────
def hook_ar(plan: dict[str, Any], script: str | None, max_chars: int = 280) -> str:
    """The cold open's first sentences, exactly as approved (braced names as captions show them)."""
    for key in ("hook_ar", "cold_open_hook_ar"):
        if plan.get(key):
            return clean(str(plan[key]))
    if not script:
        return ""
    from pipeline.script_format import MARKER_RE, caption_text, spoken_text, spoken_words
    marks = [m for m in MARKER_RE.finditer(script) if m.group("body").strip().lower().startswith("section")]
    cold = script[: marks[1].start()] if len(marks) > 1 else script
    words = [caption_text(w).strip() for w in spoken_words(spoken_text(cold))]
    out = ""
    for w in words:
        if len(out) + len(w) + 1 > max_chars:
            break
        out = f"{out} {w}".strip()
        if len(out) > 80 and w.endswith((".", "؟", "?", "!", "…")):
            break
    return clean(out)


def headlines_ar(plan: dict[str, Any], sections: list[tuple[str, float]]) -> list[str]:
    """Arabic story headlines: the plan's own Arabic headlines if it has them, else the script's
    [Section] titles without the cold open and the sign-off."""
    own = [clean(s.get("headline_ar", "")) for s in plan.get("segments", []) if s.get("headline_ar")]
    if own:
        return own
    titles = [clean(t) for t, _ in sections if clean(t)]
    return titles[1:-1] if len(titles) > 2 else titles


# ── Sources and credits ─────────────────────────────────────────────────────
def cited_urls(source_map_md: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r"\]\((https?://[^)\s]+)\)", source_map_md)))


TRACKING = re.compile(r"^(utm_\w+|fbclid|gclid|gclsrc|dclid|msclkid|mc_cid|mc_eid|igshid|oc|ref|ref_src|ref_url|"
                      r"cmpid|cmp|ocid|smid|ncid|sref|s_cid|taid|guccounter|guce_referrer\w*|source|share\w*)$", re.I)


def clean_url(url: str) -> str:
    """A link without its tracking parameters and fragment; parameters that name the article stay."""
    from urllib.parse import urlsplit, urlunsplit
    u = urlsplit(url.strip())
    keep = [kv for kv in u.query.split("&") if kv and not TRACKING.match(kv.split("=", 1)[0])]
    return urlunsplit((u.scheme, u.netloc, u.path, "&".join(keep), ""))


def short_sources(sources: list[dict[str, Any]], resolve=None, timeout: float = 15.0) -> list[dict[str, Any]]:
    """The sources with the publisher's own, cleaned link (founder 2026-11-22: W47-en carried Google News
    redirect links of up to 278 characters). A Google News link that cannot be resolved is kept as it is,
    so the claim still traces to its source."""
    from pipeline.ingestion import articles
    resolve = resolve or articles.resolve_google_news
    out = []
    for s in sources:
        url = s["url"]
        if articles._is_google(url):
            found = resolve(url, timeout)
            if not found:
                log.warning("Source link not shortened (Google News link did not resolve): %s", clean(s.get("title", "")))
                out.append(s)
                continue
            url = found
        out.append({**s, "url": clean_url(url)})
    return out


def _source_lines(sources: list[dict[str, Any]]) -> list[str]:
    return [f"- {clean(s.get('title', ''))}: {clean_url(s['url'])}" for s in sources]


def pick_sources(out_dir: Path, plan: dict[str, Any], items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Source items for the description: cited in source_map.md (else used by the plan), never radar
    notes or mailto links; only tier A/B outlets when the tiers say any are present."""
    from pipeline.ingestion.publishers import is_radar, tier_of
    from pipeline.models import NewsItem
    smap = out_dir / "source_map.md"
    urls = cited_urls(smap.read_text(encoding="utf-8")) if smap.exists() else []
    if urls:
        by_url = {i["url"]: i for i in items}
        chosen = [by_url[u] for u in urls if u in by_url]
    else:
        used = {i for s in plan.get("segments", []) for i in s.get("item_ids", [])} | set(plan.get("quick_fire_item_ids", []))
        chosen = [i for i in items if i.get("id") in used]
    out, tiers = [], []
    for d in chosen:
        if not d.get("url") or d["url"].startswith("mailto:"):
            continue
        try:
            item = NewsItem.from_dict(d)
            if is_radar(item):
                continue
            tiers.append(tier_of(item))
        except Exception:  # noqa: BLE001 — an odd row is listed without a tier
            tiers.append("")
        out.append(d)
    if any(t in ("A", "B") for t in tiers):
        out = [d for d, t in zip(out, tiers) if t in ("A", "B")]
    seen, uniq = set(), []
    for d in out:
        if d["url"] not in seen:
            seen.add(d["url"])
            uniq.append(d)
    return short_sources(uniq)


def credits_line(credits: list[dict[str, Any]], lang: str = "ar") -> str:
    by: dict[str, list[str]] = {}
    for c in credits:
        prov = str(c.get("provider") or "stock")
        prov = prov if prov != prov.lower() else prov.capitalize()
        name = clean(str(c.get("author") or ""))
        if name and c.get("license"):      # a licensed photo names its licence (CC BY / BY-SA require it)
            name = f"{name}, {clean(str(c['license']))}"
        names = by.setdefault(prov, [])
        if name and name not in names:
            names.append(name)
    if not by:
        return ""
    sep = "، " if lang == "ar" else ", "
    parts = [f"{p} ({sep.join(n)})" if n else p for p, n in by.items()]
    return ("لقطات مرئية من: " if lang == "ar" else "Stock footage: ") + " · ".join(parts)


# ── Assembly ────────────────────────────────────────────────────────────────
def _fit(head: list[str], sources: list[str], tail: list[str], limit: int = DESC_LIMIT) -> str:
    """Sources are trimmed (never the disclosure or the hashtags) to stay inside YouTube's limit."""
    src = list(sources)
    while True:
        text = "\n".join(head + src + tail)
        if len(text) <= limit or len(src) <= 1:
            return text[:limit]
        src.pop()


_SERIES_BADGE = re.compile(r"^(?P<series>.+?)\s*·\s*EP\s*(?P<ep>\d+)$", re.IGNORECASE)


def series_lines(plan: dict[str, Any], cfg: dict[str, Any], lang: str = "ar", link: str = "") -> list[str]:
    """Which series an evergreen episode belongs to and where the rest is (founder 2026-12-17: "this is part of a
    series discussing XYZ, and if you want to watch the rest, go to the channel"). From the episode's
    `series_badge` (reviewed/<week>/meta.yaml, "AI IN THE GULF · EP 6") and `publish.series` in the settings: the
    series' name and subject in the description's language, the episode's place in it, and its playlist, or the
    channel's playlists page until the playlist has a link. [] for a weekly episode or an unknown series."""
    m = _SERIES_BADGE.match(str(plan.get("series_badge") or "").strip())
    p = cfg.get("publish", {})
    info = (p.get("series") or {}).get(" ".join(m.group("series").upper().split())) if m else None
    if not info:
        return []
    en = lang == "en"
    name, about = info.get("name_en" if en else "name_ar", ""), info.get("about_en" if en else "about_ar", "")
    if not name:
        return []
    ep = int(m.group("ep"))
    channel = str(cfg.get("social", {}).get("channel_url") or p.get("channel_url") or "").rstrip("/")
    link = link or info.get("playlist_en" if en else "playlist_ar") or (f"{channel}/playlists" if channel else "")
    if en:
        # No episode number or count (founder 2026-12-20: "we might want to add stuff later").
        out = [f"This video is part of the series \"{name}\"" + (f": {about}." if about else ".")]
        if link:
            out.append(f"Watch the whole series, including the episodes already out: {link}")
    else:
        out = [f"هذا الفيديو جزء من سلسلة «{name}»" + (f": {about}." if about else ".")]
        if link:
            out.append(f"شاهدوا السلسلة كاملة، مع الحلقات التي صدرت: {link}")
    return out + earlier_lines(info, ep, cfg, lang)


def earlier_lines(info: dict[str, Any], ep: int, cfg: dict[str, Any], lang: str = "ar") -> list[str]:
    """The episodes of the series released before this one, each with its own link, then the weekly news link
    (founder 2026-12-21: the presenter says "the links are below", so each earlier episode is listed one by one, with
    a link to the weekly episodes). `released` in the series' settings is in release order; the episodes listed
    before this one are its earlier episodes. [] when the series lists none."""
    en = lang == "en"
    rows = info.get("released") or []
    at = next((i for i, r in enumerate(rows) if int(r.get("ep", -1)) == ep), len(rows))
    before = [r for r in rows[:at] if r.get("url_en" if en else "url_ar")]
    out: list[str] = []
    if before:
        out.append("Earlier episodes in this series:" if en else "الحلقات السابقة من السلسلة:")
        out += [f"- {r.get('title_en' if en else 'title_ar', '')}: {r['url_en' if en else 'url_ar']}" for r in before]
    p = cfg.get("publish", {})
    weekly = p.get("weekly_url_en" if en else "weekly_url_ar") or str(
        cfg.get("social", {}).get("channel_url") or p.get("channel_url") or "").rstrip("/")
    if weekly:
        out.append(f"The weekly AI news episodes, on the channel: {weekly}" if en
                   else f"الحلقات الأسبوعية لأخبار الذكاء الاصطناعي، على القناة: {weekly}")
    return out


def build_description(plan: dict[str, Any], sources: list[dict[str, Any]], cfg: dict[str, Any],
                      sections: list[tuple[str, float]] | None = None, duration: float | None = None,
                      script: str | None = None, credits: list[dict[str, Any]] | None = None,
                      lang: str = "ar") -> str:
    """The video description in the episode's own language (an English week is described in English)."""
    en = lang == "en"
    sections = sections or []
    head = []
    hook = clean(plan.get("cold_open_hook_en", "")) if en else ""
    hook = hook or hook_ar(plan, script)          # the cold open as approved, in the script's own language
    if hook:
        head += [hook, ""]
    series = series_lines(plan, cfg, lang)     # after the hook: the first lines stay the episode's own
    if series:
        head += [*series, ""]
    ch = chapters(sections, duration)
    heads = [clean(x.get("headline_en", "")) for x in plan.get("segments", []) if x.get("headline_en")] if en else []
    heads = heads or headlines_ar({} if en else plan, sections)
    intro = "In this episode:" if en else "في هذه الحلقة:"
    if ch:
        head += [intro, *chapter_lines(ch), ""]
    elif heads:
        head += [intro, *[f"• {h}" for h in heads], ""]
    # An episode's own block (reviewed/<week>/meta.yaml "description_block"), e.g. the vendor checklist a viewer can
    # keep (founder 2026-11-30, AI for Decision-Makers ep 1). Written by us and reviewed, never generated here.
    block = plan.get("description_block") or ""
    if block.strip():
        head += [*[clean(x) for x in block.strip().splitlines()], ""]
    src = _source_lines(sources)
    src = (["Sources:" if en else "المصادر:"] + src + [""]) if src else []
    tail = []
    bio = clean(cfg.get("publish", {}).get("host_bio_en" if en else "host_bio", ""))
    if bio:
        tail += ["About the host:" if en else "عن مقدّم البرنامج:", bio, ""]
    cl = credits_line(credits or [], lang)
    if cl:
        tail += [cl, ""]
    p = cfg.get("publish", {})
    if p.get("partnerships_email"):   # founder 2026-11-19: sponsors find the address on every video
        tail += [(f"Partnerships: {p['partnerships_email']}" if en else f"للشراكات والرعاية: {p['partnerships_email']}"), ""]
    tags = p.get("hashtags_en", ["#AI"]) if en else p.get("hashtags", [])
    # The week's own hashtags first (reviewed/<week>/meta.yaml "hashtags"): YouTube shows the first three above the
    # title (founder 2026-11-29: #UAE and #AIAgent on the Mira episode).
    tags = hashtag_set([*(plan.get("hashtags") or []), *tags], "en" if en else "ar",
                       int(plan.get("hashtag_limit") or p.get("hashtag_limit", 3)))   # a week may carry more (founder 2026-12-13)
    tail += [DISCLOSURE_EN if en else DISCLOSURE_AR, "", " ".join(tags)]
    return clean(_fit(head, src, tail))


_ARABIC = re.compile(r"[\u0600-\u06FF]")


def hashtag_set(tags: list[str], lang: str, limit: int | None = None) -> list[str]:
    """The hashtags a post carries, in order, once each. An Arabic post carries Arabic tags only (founder 2026-12-07:
    the Arabic edition is all Arabic; the English edition has its own posts). `limit`: the platform's cap
    (Instagram and TikTok take 5, more are ignored; YouTube shows 3; config social.hashtag_limits)."""
    out = [t for t in dict.fromkeys(str(t).strip() for t in tags) if t]
    if lang == "ar":
        out = [t for t in out if _ARABIC.search(t)]
    return out[:limit] if limit else out


def localizations(plan: dict[str, Any], sources: list[dict[str, Any]], cfg: dict[str, Any],
                  lang: str = "ar") -> dict[str, Any]:
    """The title and description in the episode's other language: {"en": …} for an Arabic episode from the plan's
    English fields, {"ar": …} for an English episode from its Arabic ones (founder 2026-11-20); {} when absent."""
    if lang == "en":
        return _arabic_localization(plan, sources, cfg)
    hook = clean(plan.get("cold_open_hook_en", ""))
    heads = [clean(s.get("headline_en", "")) for s in plan.get("segments", []) if s.get("headline_en")]
    title = clean(plan.get("episode_title_en", ""))
    if not (title or hook or heads):
        return {}
    if not title:
        show = cfg.get("publish", {}).get("show_name_en", "AI Week")
        title = f"{show} (Arabic): {heads[0]}" if heads else f"{show} (Arabic)"
    lines = [hook, ""] if hook else []
    if heads:
        lines += ["In this episode:", *[f"• {h}" for h in heads], ""]
    src = ["Sources:", *_source_lines(sources), ""] if sources else []
    return {"en": {"title": mark_arabic(title),
                   "description": clean(_fit(lines, src, [DISCLOSURE_EN, *_other_hashtags(plan, cfg, "en")]))}}


def _other_hashtags(plan: dict[str, Any], cfg: dict[str, Any], lang: str) -> list[str]:
    """The hashtag line of the translated description (2026-12-31: W52 Arabic had none for viewers in English): the
    other edition's own hashtags (`hashtags_<lang>`, put in the plan by scripts/apply_reviewed.py), else the
    channel's three."""
    p = cfg.get("publish", {})
    own = [t for t in plan.get(f"hashtags_{lang}") or [] if lang == "ar" or not _ARABIC.search(str(t))]
    channel = p.get("hashtags_en" if lang == "en" else "hashtags") or []
    tags = hashtag_set(own, lang) or hashtag_set(channel, lang, int(p.get("hashtag_limit", 3)))
    return ["", " ".join(tags)] if tags else []


# Company and product names the channel's default tags may carry only when the episode is about them.
_NAMES = {"ChatGPT": ("شات جي بي تي", "تشات جي بي تي"), "OpenAI": ("أوبن إيه آي", "أوبن أي آي"), "Claude": ("كلود",),
          "Gemini": ("جيميناي", "جيمناي", "جيميني"), "NVIDIA": ("إنفيديا", "انفيديا", "نفيديا")}


def video_tags(plan: dict[str, Any], cfg: dict[str, Any], lang: str) -> list[str]:
    """The video's search tags: the week's own, its hashtags as words, then the channel's. YouTube takes only tags that
    are on topic (config/platform_playbook.md), so a name in the channel's list is left out when the episode does not
    say it (2026-12-31: ChatGPT and Gemini on an episode about chips, and nothing on chips)."""
    said = json.dumps({k: v for k, v in plan.items() if k != "tags"}, ensure_ascii=False).lower()
    own = [str(t).strip() for t in plan.get("tags") or []]
    words = [str(t).lstrip("#").replace("_", " ").strip() for t in plan.get("hashtags") or []]
    channel = [t for t in cfg.get("publish", {}).get("tags_en" if lang == "en" else "tags", []) or []
               if t not in _NAMES or any(n.lower() in said for n in (t, *_NAMES[t]))]
    out: dict[str, str] = {}
    for t in [*own, *words, *channel]:
        if t:
            out.setdefault(t.lower(), t)
    return list(out.values())[:30]


ARABIC_MARK = "(Arabic)"


def _shorten(title: str, room: int) -> str:
    """A title inside `room` characters: back to its last comma, colon or dash when that keeps half of it, else to a
    whole word. Never inside a word (W52: "…and Trump says he will sig")."""
    if len(title) <= room:
        return title
    cut = title[:room + 1].rsplit(" ", 1)[0][:room]      # a whole word; one word longer than the room is cut
    clause = re.split(r"[,:;]\s|\s[-–—]\s", cut)
    kept = cut[:len(cut) - len(clause[-1])].rstrip(" ,:;-–—") if len(clause) > 1 else ""
    return kept if len(kept) >= len(title) / 2 else cut.rstrip(" ,:;-–—")


def mark_arabic(title: str) -> str:
    """An Arabic episode's English title, ending in (Arabic) (founder 2026-12-18: YouTube shows this title to
    every viewer whose YouTube is in English, beside the English edition's own, and the two read alike). A title
    that already says it is not marked twice. A long one is cut so the mark fits: back to its last comma, colon or
    dash when that keeps half of it (the GITEX wrap-up ended "…and the Fight Over the (Arabic)"), else to a whole
    word."""
    title = clean(title)
    if ARABIC_MARK.lower() in title.lower():
        return _shorten(title, TITLE_LIMIT)
    title = _shorten(title, TITLE_LIMIT - len(ARABIC_MARK) - 1)
    return f"{title} {ARABIC_MARK}"


def _arabic_localization(plan: dict[str, Any], sources: list[dict[str, Any]], cfg: dict[str, Any]) -> dict[str, Any]:
    """{"ar": {"title", "description"}} for an English episode from the plan's own Arabic fields (an -en week keeps
    the Arabic plan's fields, pipeline/scripting/translate.py); {} without an Arabic title."""
    title = clean(plan.get("episode_title_ar", ""))
    if not title:
        return {}
    hook, heads = hook_ar(plan, None), headlines_ar(plan, [])
    lines = [hook, ""] if hook else []
    if heads:
        lines += ["في هذه الحلقة:", *[f"• {h}" for h in heads], ""]
    src = ["المصادر:", *_source_lines(sources), ""] if sources else []
    return {"ar": {"title": _shorten(title, TITLE_LIMIT),
                   "description": clean(_fit(lines, src, [DISCLOSURE_AR, *_other_hashtags(plan, cfg, "ar")]))}}
