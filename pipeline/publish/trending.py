"""One or two hashtags that are doing well now, on every Short, checked just before it posts (founder 2026-12-31: "check
what's trending and probably add one or two of the trending hashtags ... on all platforms").

"Trending" means trending INSIDE THE STORY'S TOPIC. The apps' general charts are no use to a news show (on 31 December
TikTok's led with #christmaseve and #christmashaul), and a tag that is not about the clip brings the wrong viewers.

1. `measure`: the last week's posts about this story on the platform it is about to go out on, and the tags they carry,
   with how many different accounts use each and the views behind it (likes on LinkedIn, which shows no views).
   YouTube: its own search, free. TikTok, Instagram, LinkedIn: Firecrawl's library (pipeline/firecrawl.py), 1 free
   credit a look. Facebook has no public search: Instagram's figures stand in. YouTube's fill in where a platform has
   too few posts to say anything.
2. `fits`: a small model keeps only the tags that are true of this Short. The raw list for a story on one Indian bank
   held #vodafone, #australia and the names of other banks.
   `reach`: up to `max_off_topic` more may be off the story's topic (founder 2026-12-31: "we can do even 2 off topic, as long
   as they're very high rank"), the most viewed first and never under `min_off_topic_views` views in the week, taken from what Gulf posts on that platform carry this week, and only a light,
   neutral one. That day's top Gulf trends were a deadly missile attack on Riyadh: the model reads what the posts say,
   and war, deaths, religion, politics, named people and places are out. Not on YouTube, whose help page says unrelated
   hashtags "may result in the removal of your video" (support.google.com/youtube/answer/6390658), and not on LinkedIn,
   which bars irrelevant posts and shows no such trends (settings: social.trending_tags.off_topic).
3. `swap`: at most `max_new` of them replace the caption's weakest tags. The platform's limit, the Short's first own
   tag and one place tag stay. A tag already there that is itself in use is not thrown out.

Never holds a post back: with no figures, no fitting tag or a failed call, the caption goes out as it was written."""
from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from pipeline import firecrawl

log = logging.getLogger(__name__)
DEFAULTS = {"enabled": True, "days": 7, "max_new": 2, "min_accounts": 2, "model": "claude-haiku-5-5",
            "off_topic": ["tiktok", "instagram", "facebook"], "max_off_topic": 2, "min_off_topic_views": 50000}
# What the off-topic tags are looked up by: everyday Gulf subjects (a search for "UAE" alone gives a dozen posts and no
# trend). The platform is asked both; YouTube, which is free and gives fifty at a time, is asked them too.
GULF = {"en": ("Dubai weekend", "Riyadh events"), "ar": ("فعاليات دبي", "موسم الرياض")}
# A tag needs a letter: #2027 went out on TikTok as plain text, not a link (founder 2026-12-31: block them). #GPT5 stays.
TAG = re.compile(r"#(?=\w*[^\W\d_])([^\W_]\w{1,40})")
_ARABIC = re.compile(r"[؀-ۿ]")
# Reach-bait and format tags: they say nothing about a clip, on any platform.
NOISE = {"fyp", "foryou", "foryoupage", "fypage", "fypシ", "viral", "viralvideo", "viralreels", "trending", "trend", "explore",
         "explorepage", "reels", "reel", "instagram", "tiktok", "youtube", "youtubeshorts", "shorts", "short", "shortvideo",
         "video", "news", "breakingnews", "breaking", "subscribe", "follow", "like", "watch", "live", "podcast", "today",
         "اكسبلور", "إكسبلور", "اكسبلورر", "فولو", "لايك", "ترند", "تريند", "شورت", "شورتس", "ريلز", "تيك_توك", "عاجل", "أخبار"}
PLACES = {"uae", "saudiarabia", "gcc", "dubai", "abudhabi", "gulf", "ksa", "riyadh",
          "الإمارات", "السعودية", "دبي", "أبوظبي", "الخليج", "الرياض"}


@dataclass
class Tag:
    name: str          # as most posts write it, without '#'
    accounts: int
    views: int
    said: str = ""     # the start of its most viewed post: what the tag is about this week


def key(tag: str) -> str:
    """One key for one tag: #CyberSecurity, #Cybersecurity and #cyber_security are the same."""
    return re.sub(r"[_\s]", "", str(tag).lstrip("#")).lower()


def root(tag: str) -> str:
    """`key`, with the Arabic article left off each word: #الذكاء_الاصطناعي and #ذكاء_اصطناعي say the same thing."""
    return "".join(re.sub(r"^ال(?=\w{3})", "", w) for w in str(tag).lstrip("#").lower().split("_"))


def tally(posts: list[tuple[str, int, str]]) -> list[Tag]:
    """(account, views, text) of each post → its tags, the most widely used first."""
    who: dict[str, set[str]] = {}
    views: dict[str, int] = {}
    forms: dict[str, dict[str, int]] = {}
    top: dict[str, tuple[int, str]] = {}
    for account, n, text in posts:
        seen: dict[str, str] = {}
        for t in TAG.findall(text or ""):
            seen.setdefault(key(t), t)
        for k, t in seen.items():
            who.setdefault(k, set()).add(str(account))
            views[k] = views.get(k, 0) + int(n or 0)
            top[k] = max(top.get(k, (-1, "")), (int(n or 0), " ".join((text or "").split())[:140]))
            forms.setdefault(k, {})[t] = forms.setdefault(k, {}).get(t, 0) + 1
    # among the ways it is written, one with capitals (#DarkWeb reads better than #darkweb), then the commonest
    best = {k: max(f, key=lambda t: (t != t.lower(), f[t])) for k, f in forms.items()}
    return sorted((Tag(best[k], len(who[k]), views[k], top[k][1]) for k in who), key=lambda t: (-t.accounts, -t.views, t.name))


# ── What each platform shows ─────────────────────────────────────────────────
def _youtube(query: str, days: int, lang: str, yt=None) -> list[tuple[str, int, str]]:
    from pipeline.google_auth import client
    yt = yt or client("youtube")
    after = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    found = yt.search().list(part="id", q=query, type="video", publishedAfter=after, maxResults=50, regionCode="AE",
                             relevanceLanguage=lang).execute().get("items") or []
    ids = [i["id"]["videoId"] for i in found if (i.get("id") or {}).get("videoId")]
    if not ids:
        return []
    items = yt.videos().list(part="snippet,statistics", id=",".join(ids)).execute().get("items") or []
    return [(v["snippet"]["channelId"], int((v.get("statistics") or {}).get("viewCount") or 0),
             f"{v['snippet'].get('title', '')} {v['snippet'].get('description', '')}") for v in items]


def _tiktok(query: str, days: int, lang: str, call=firecrawl.tool) -> list[tuple[str, int, str]]:
    data = call("scrapecreators", "tiktok/search-videos",
                {"query": query, "date_posted": "this-week" if days <= 7 else "this-month", "region": "AE"}) or {}
    out = []
    for x in data.get("search_item_list") or []:
        v = x.get("aweme_info") or x
        out.append(((v.get("author") or {}).get("unique_id") or v.get("aweme_id") or "",
                    (v.get("statistics") or {}).get("play_count") or 0, v.get("desc") or ""))
    return out


def _instagram(query: str, days: int, lang: str, call=firecrawl.tool) -> list[tuple[str, int, str]]:
    data = call("scrapecreators", "instagram/search-reels",
                {"query": query, "date_posted": "last-week" if days <= 7 else "last-month"}) or {}
    out = []
    for x in data.get("reels") or []:
        cap = x.get("caption")
        who = x.get("owner") or x.get("user") or {}
        out.append((who.get("username") or x.get("shortcode") or "",
                    x.get("video_view_count") or x.get("video_play_count") or x.get("like_count") or 0,
                    cap if isinstance(cap, str) else (cap or {}).get("text") or ""))
    return out


def _linkedin(query: str, days: int, lang: str, call=firecrawl.tool) -> list[tuple[str, int, str]]:
    data = call("scrapecreators", "linkedin/search-posts",
                {"query": query, "date_posted": "last-week" if days <= 7 else "last-month"}) or {}
    out = []
    for x in data.get("posts") or []:
        a = x.get("author")
        out.append((str((a.get("name") or a.get("url")) if isinstance(a, dict) else a or x.get("url") or ""),
                    x.get("likeCount") or x.get("like_count") or 0, str(x.get("description") or "")))
    return out


SOURCES: dict[str, Callable[..., list[tuple[str, int, str]]]] = {
    "youtube": _youtube, "tiktok": _tiktok, "instagram": _instagram, "facebook": _instagram, "linkedin": _linkedin}


def query_for(e: dict[str, Any]) -> str:
    """What to look the story up by: its headline without punctuation or vowel marks (platform searches match words)."""
    t = re.sub(r"[ً-ْٰـ]", "", str(e.get("title") or ""))
    return " ".join(re.sub(r"[^\w\s$%.-]", " ", re.sub(r"['’]s\b", "", t)).split())[:90]


def search_words(e: dict[str, Any], model: str, client: Any = None) -> str:
    """Two to four words to search the story by. A headline is a sentence and finds little, above all in Arabic
    (31 December: «كوديكس: جرّب تطبيقك دون ماك» found nothing, «كوديكس» does). `query_for` when the model cannot say."""
    if client is None and not os.environ.get("ANTHROPIC_API_KEY"):
        return query_for(e)
    from pydantic import BaseModel, Field

    class Search(BaseModel):
        words: str = Field(description="the search, 2 to 4 words, no hashtags or quotation marks")
    try:
        if client is None:
            from pipeline import budget
            client = budget.anthropic_client(max_retries=1, timeout=40)
        lang = "Arabic, the way people type it" if e.get("lang") == "ar" else "English"
        said = "\n".join(str(x) for x in (e.get("title"), e.get("question"), e.get("answer"),
                                          str((e.get("captions") or {}).get("linkedin") or "")[:600]) if x)
        got = client.messages.parse(
            model=model, max_tokens=8000, output_format=Search,
            system=f"Give the words someone would type into TikTok or YouTube to find videos on this news story, in {lang}: "
                   "the main company, product or subject, plus one or two words that narrow it. No sentence.",
            messages=[{"role": "user", "content": said}]).parsed_output
        words = " ".join(re.sub(r"[#\"«»“”]", " ", got.words if got else "").split())
        return words if 1 <= len(words.split()) <= 6 else query_for(e)
    except Exception as exc:  # noqa: BLE001
        log.warning("Trending tags: no search words (%s); using the headline", str(exc)[:200])
        return query_for(e)


def measure(platform: str, query: str, lang: str, o: dict[str, Any], cache: dict | None = None,
            sources: dict | None = None) -> tuple[list[Tag], str]:
    """The tags in use on this story, and where they were read: the platform itself, plus YouTube's when it is thin."""
    cache, sources = cache if cache is not None else {}, sources or SOURCES

    def read(p: str) -> list[Tag]:
        fn = sources[p]
        k = (getattr(fn, "__name__", p), query, lang)
        if k not in cache:
            try:
                cache[k] = tally(fn(query, int(o["days"]), lang))
            except Exception as exc:  # noqa: BLE001 — a missing figure never holds a post
                log.warning("Trending tags: %s not read (%s)", p, str(exc)[:200])
                cache[k] = []
        return cache[k]

    def usable(tags: list[Tag]) -> list[Tag]:
        return [t for t in tags if t.accounts >= int(o["min_accounts"]) and key(t.name) not in {key(n) for n in NOISE}
                and bool(_ARABIC.search(t.name)) == (lang == "ar")]        # an Arabic post carries Arabic tags only
    own = usable(read(platform))
    if platform == "youtube" or len(own) >= 5:
        return own, platform
    have = {key(t.name) for t in own}
    return own + [t for t in usable(read("youtube")) if key(t.name) not in have], f"{platform} + youtube"


# ── Which of them are true of this Short ─────────────────────────────────────
SYSTEM = """You choose hashtags for one short news video about AI and technology, made for business viewers in the Gulf.
You are given the video's headline and text and a list of hashtags that posts on the same topic use this week.
Return the ones that are TRUE OF THIS VIDEO and that a careful news editor would put on it, best first, at most 5.
- Copy a tag exactly as listed. Never invent one. An empty list is a good answer.
- Keep: the companies, people, products and subjects the video is actually about, and its field (e.g. CyberSecurity on a breach).
- Leave out: any company, bank, person, city or country the video does not name; other shows, channels and news outlets;
  anything about religion, party politics, war or a tragedy; mockery, scandal or blame; share prices and investing tips;
  words too general to say anything about it (tech, business, world, innovation)."""


def fits(e: dict[str, Any], tags: list[Tag], model: str, client: Any = None) -> list[str]:
    """The names among `tags` the small model finds true of the Short. [] without a key or on any failure: a tag
    nobody checked is never added."""
    if not tags or (client is None and not os.environ.get("ANTHROPIC_API_KEY")):
        return []
    from pydantic import BaseModel, Field

    class Pick(BaseModel):
        hashtags: list[str] = Field(default_factory=list, description="tags from the list, exactly as written, best first")
    try:
        if client is None:
            from pipeline import budget
            client = budget.anthropic_client(max_retries=1, timeout=40)
        text = "\n".join(str(e.get(k) or "") for k in ("title", "question", "answer")) + "\n" + str(
            (e.get("captions") or {}).get("linkedin") or "")[:1200]
        body = f"VIDEO\n{text}\n\nHASHTAGS IN USE\n" + "\n".join(f"#{t.name}" for t in tags[:30])
        r = client.messages.parse(model=model, max_tokens=8000, system=SYSTEM,
                                  messages=[{"role": "user", "content": body}], output_format=Pick)
        got = [key(t) for t in (r.parsed_output.hashtags if r.parsed_output else [])]
    except Exception as exc:  # noqa: BLE001 — the Short goes out with the tags it has
        log.warning("Trending tags: fit check failed (%s)", str(exc)[:200])
        return []
    by = {key(t.name): t.name for t in tags}
    # written as the headline writes it: #Claude, though most posts type #claude
    head = {key(w): w for w in re.findall(r"\w+", str(e.get("title") or ""))}
    return [head.get(k, by[k]) if by[k] == by[k].lower() else by[k] for k in dict.fromkeys(got) if k in by]


REACH = """You protect the good name of a business news show in the Gulf. It may put one or two hashtags that are not about its video
on a post, to be seen by more people. From the list (each with the start of a post that uses it this week), return every one that
is safe for that. An empty list is the right answer whenever you are unsure.
SAFE: light, neutral or cheerful things many people follow now: a season or public holiday that is not over on the date
given (New Year, summer), weekend, travel, food, shopping, sport and big fixtures, exhibitions, technology, business, careers.
NEVER: war, attacks, security, weather warnings, accidents, crime, deaths or illness; religion; politics, governments or
rulers; any named person, company, brand, team, show, song or news outlet; any country or city on its own; money offers, luck
or giveaways; anything mocking, sexual or about one nationality; tags that only beg for views (fyp, viral, explore).
If any post in the list shows a tragedy or conflict, be stricter still about tags that could be read as part of it.
Copy tags exactly as listed."""


def reach(platform: str, e: dict[str, Any], o: dict[str, Any], cache: dict, client: Any = None,
          sources: dict | None = None, today: str = "") -> list[str]:
    """Off-topic tags that are safe on this platform today, the most viewed first ([] when unsure, or not allowed there)."""
    if platform not in (o.get("off_topic") or []) or (client is None and not os.environ.get("ANTHROPIC_API_KEY")):
        return []
    lang = e.get("lang") or "en"
    fn = (sources or SOURCES)[platform]
    k = ("reach", getattr(fn, "__name__", platform), lang)
    if k in cache:
        return cache[k]
    cache[k] = []
    try:
        noise = {key(n) for n in NOISE}
        posts: list[tuple[str, int, str]] = []
        src = sources or SOURCES     # TikTok's too: the dozen Instagram Reels we can read seldom pass the bar (31 December: none did)
        for f in dict.fromkeys(src[p] for p in (platform, "tiktok", "youtube") if p in src):
            for q in GULF[lang]:
                try:
                    posts += f(q, int(o["days"]), lang)
                except Exception as exc:  # noqa: BLE001 — the others may still answer
                    log.warning("Trending tags: Gulf posts not read (%s)", str(exc)[:160])
        seen = [t for t in tally(posts)
                if t.accounts >= int(o["min_accounts"]) and t.views >= int(o["min_off_topic_views"])
                and key(t.name) not in noise | PLACES and bool(_ARABIC.search(t.name)) == (lang == "ar")]
        seen = sorted(seen, key=lambda t: -t.views)[:40]          # the highest ranked first
        if seen:
            from pydantic import BaseModel, Field

            class Safe(BaseModel):
                hashtags: list[str] = Field(default_factory=list, description="the safe tags, exactly as listed")
            if client is None:
                from pipeline import budget
                client = budget.anthropic_client(max_retries=1, timeout=40)
            day = today or datetime.now(timezone(timedelta(hours=4))).strftime("%A %d %B %Y")
            body = f"TODAY: {day}\n\n" + "\n".join(f"#{t.name}  |  {t.said}" for t in seen)
            got = client.messages.parse(model=str(o["model"]), max_tokens=8000, system=REACH, output_format=Safe,
                                        messages=[{"role": "user", "content": body}]).parsed_output
            by = {key(t.name): t.name for t in seen}
            log.info("Off-topic tags on %s (%s): seen %s; safe %s", platform, lang, [t.name for t in seen], got.hashtags if got else [])
            safe = {key(t) for t in (got.hashtags if got else [])}
            cache[k] = [t.name for t in seen if key(t.name) in safe][:5]
    except Exception as exc:  # noqa: BLE001 — no off-topic tag today
        log.warning("Trending tags: no off-topic tag for %s (%s)", platform, str(exc)[:200])
    return cache[k]


# ── The caption ──────────────────────────────────────────────────────────────
def split(caption: str) -> tuple[str, list[str]]:
    """The caption without its closing line of hashtags, and those hashtags."""
    head, _, last = caption.rstrip().rpartition("\n")
    words = last.split()
    if words and all(w.startswith("#") for w in words):
        return head.rstrip(), words
    return caption.rstrip(), []


def swap(current: list[str], picked: list[str], used: list[Tag], limit: int, max_new: int,
         standing: set[str] | None = None) -> tuple[list[str], list[str], list[str]]:
    """(tags, added, dropped): up to `max_new` of `picked` in place of the weakest of `current`. Kept whatever happens:
    #Shorts, the first tag (the Short's own subject), one place tag, and any of the Short's own tags that is in use.
    `standing`: the keys of the fixed lists in the settings, which every Short carries; they give way first."""
    fixed = [t for t in current if key(t) == "shorts"]
    tags, seen = [], set()
    for t in current:                                     # #Cybersecurity and #CyberSecurity are one tag
        if key(t) not in seen and key(t) != "shorts":
            seen.add(key(t))
            tags.append(t)
    rank = {key(t.name): (t.accounts, t.views) for t in used}
    roots = [root(t) for t in tags]
    for i, t in enumerate(tags):                          # a second spelling of a tag already there is worth nothing
        if roots[i] in roots[:i]:
            rank[key(t)] = (0, 0)
    new = [f"#{p}" for p in dict.fromkeys(picked) if root(p) not in roots]
    place, standing = next((t for t in tags if key(t) in PLACES), None), standing or set()
    safe = {key(t) for t in ([tags[0]] if tags else []) + ([place] if place else [])}
    safe |= {key(t) for t in tags if key(t) not in standing and rank.get(key(t), (0, 0))[0] >= 2}
    added, dropped = [], []
    for n in new:
        if len(added) >= max_new:
            break
        if len(tags) >= limit:
            # the weakest: the least used on this story; among equals a standing tag before the Short's own, a place
            # after the other standing ones, and the later in the line the sooner
            loose = [(rank.get(key(t), (0, 0)), key(t) not in standing, key(t) in PLACES, -i, t)
                     for i, t in enumerate(tags) if key(t) not in safe and t not in added]
            if not loose:
                break
            strength, *_, out = min(loose)
            if strength[0] >= rank.get(key(n), (0, 0))[0]:
                continue                                  # what is there is used by as many: leave it
            tags.remove(out)
            dropped.append(out)
        at = tags.index(place) if place in tags else len(tags)     # subjects before places
        tags.insert(at, n)
        added.append(n)
    return fixed + tags, added, dropped


def widen(tags: list[str], wide: list[str], limit: int, added: list[str],
          standing: set[str] | None = None, used: list[Tag] | None = None,
          many: int = 1) -> tuple[list[str], list[str], list[str]]:
    """(tags, added, dropped) with up to `many` off-topic tags at the end. What makes room: a standing tag, else one of the Short's
    own that nobody uses on the story (`used` given), else the tag just added, else the last of the Short's own (31 December: #SpaceX went out of a SpaceX story to keep a new #Claude).
    Never the first tag or a place."""
    have, tags, far, dropped = {root(t) for t in tags}, list(tags), [], []
    for w in wide:
        if len(far) >= many:
            break
        if root(w) in have:
            continue
        have.add(root(w))
        if len(tags) < limit:
            tags.append(f"#{w}")
            far.append(f"#{w}")
            continue
        free = [t for t in tags[1:] if key(t) not in PLACES and t not in far]
        old = [t for t in free if t not in added]
        alive = {key(t.name) for t in used or [] if t.accounts >= 2}
        loose = ([t for t in old if key(t) in (standing or set())] or [t for t in old if used and key(t) not in alive]
                 or [t for t in free if t in added] or free)
        if not loose or (far and loose == free and len(free) < 2):
            break                                         # a second one never leaves the Short with its first tag alone
        tags.remove(loose[-1])
        dropped.append(loose[-1])
        tags.append(f"#{w}")
        far.append(f"#{w}")
    return tags, far, dropped


def _standing(cfg: dict[str, Any], lang: str) -> set[str]:
    s, pub = cfg.get("social", {}), cfg.get("publish", {})
    lists = [s.get(f"hashtags_{lang}"), s.get(f"linkedin_hashtags_{lang}"), pub.get("hashtags_en" if lang == "en" else "hashtags"),
             *[(r or {}).get(f"hashtags_{lang}") for r in (s.get("per_platform") or {}).values()]]
    return {key(t) for tags in lists for t in tags or []}


def refresh(e: dict[str, Any], platform: str, cfg: dict[str, Any], cache: dict | None = None, client: Any = None,
            sources: dict | None = None) -> dict[str, Any] | None:
    """Update `e`'s caption for `platform` with one or two tags in use now. Returns the record kept on the post, or
    None when there was nothing to look at. The caller asks once per post: a retry sends the same text."""
    s = cfg.get("social", {})
    o = {**DEFAULTS, **(s.get("trending_tags") or {})}
    caps = e.get("captions") or {}
    if not o["enabled"] or platform not in SOURCES or not caps.get(platform):
        return None
    head, current = split(caps[platform])
    if not current or not str(e.get("title") or "").strip():
        return None
    cache, lang = cache if cache is not None else {}, e.get("lang") or "en"
    q = cache.setdefault(("words", e.get("id")), None) or search_words(e, str(o["model"]), client)
    cache[("words", e.get("id"))] = q
    from pipeline.publish.social import HASHTAG_LIMITS
    limit = int({**HASHTAG_LIMITS, **(s.get("hashtag_limits") or {})}.get(platform) or 3)
    used, where = measure(platform, q, lang, o, cache, sources)
    picked = fits(e, used, str(o["model"]), client) if used else []
    wide = reach(platform, e, o, cache, client, sources) if int(o["max_new"]) > 0 else []
    tags, added, dropped = swap(current, picked, used, limit, int(o["max_new"]), _standing(cfg, lang))
    tags, far, out = widen(tags, wide, limit, added, _standing(cfg, lang), used, int(o["max_off_topic"]))
    dropped += [t for t in out if t not in added]
    added = [t for t in added if t in tags]
    if tags != current:
        e["captions"][platform] = f"{head}\n\n{' '.join(tags)}" if head else " ".join(tags)
    by = {key(t.name): t for t in used}
    return {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "from": where, "search": q, "tags": tags, "added": added + far,
            "dropped": dropped, **({"off_topic": far} if far else {}), **({"use": {n: [by[key(n)].accounts, by[key(n)].views] for n in added}} if added else {})}
