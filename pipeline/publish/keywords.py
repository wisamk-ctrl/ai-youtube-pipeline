"""The episode's keyword list (founder 2026-12-07, from the per-channel strategy: "a keyword list per episode, EN and
AR, Latin vs Arabic spelling checked against autocomplete, reused for titles, captions and hashtags").

Seeds are the episode's own terms: its tags, its stories' headlines and the show's standing terms, in each language.
Each is looked up in YouTube's search suggestions for the Gulf (`keywords.regions`). A suggestion that starts with the
term means people type it on YouTube there; how many suggestions it has is a rough sign of interest, not a search
volume (YouTube publishes none). The report says which terms are searched, which spelling of an Arabic term wins,
whether the title carries a searched term, and the tags and hashtags that follow. Nothing changes on its own: the
founder copies what he wants into reviewed/<week>/meta.yaml (`tags`, `hashtags`).
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any, Callable

from pipeline.publish import search_volume

SUGGEST = "https://suggestqueries.google.com/complete/search"
STANDING = {"en": ["AI news", "AI news this week", "artificial intelligence"],
            "ar": ["الذكاء الاصطناعي", "ذكاء اصطناعي", "أخبار الذكاء الاصطناعي"]}
_ARABIC = re.compile(r"[؀-ۿ]")
_STOP_EN = {"the", "a", "an", "of", "to", "in", "on", "for", "and", "why", "it", "its", "is", "under", "moves",
            "matters", "plan", "how", "what", "this", "week", "s"}
_STOP_AR = {"في", "من", "على", "عن", "مع", "إلى", "و", "ليش", "شو", "بيهمّ", "بيدخل", "عندك", "تحت", "هالأسبوع"}


def language(term: str) -> str:
    return "ar" if _ARABIC.search(term) else "en"


def _phrases(headline: str, lang: str) -> list[str]:
    """Search-like phrases from a headline: the headline's names (capitalised words, joined) and its content words."""
    text = re.sub(r"[«»:'’\"“”,.!?؟،]", " ", headline)
    words = [w for w in text.split() if w]
    if lang == "en":
        names = re.findall(r"(?:[A-Z][\w-]*|[A-Z]{2,})(?:\s+(?:[A-Z][\w-]*|[A-Z]{2,}))*", headline.replace("'s", ""))
        names = [re.sub(r"^(The|A|An)\s+", "", n) for n in names]
        content = " ".join(w for w in words if w.lower() not in _STOP_EN and not w[0].isdigit())
        return [*names, *([content] if 1 < len(content.split()) <= 4 else [])]
    content = [w for w in words if w not in _STOP_AR and not re.match(r"^\d", w)]
    return [" ".join(content)] if 1 < len(content) <= 4 else []   # a whole sentence is not a search


def seeds(plan: dict[str, Any]) -> dict[str, list[str]]:
    """The terms to check, per language, without repeats (case-insensitive), at most 25 each."""
    out: dict[str, list[str]] = {"en": [], "ar": []}
    for t in plan.get("tags") or []:
        out[language(str(t))].append(str(t))
    for s in plan.get("segments") or []:
        for lang in ("en", "ar"):
            if s.get(f"headline_{lang}"):
                out[lang] += _phrases(s[f"headline_{lang}"], lang)
    for lang in ("en", "ar"):
        out[lang] += STANDING[lang]
        seen, keep = set(), []
        for t in out[lang]:
            t = " ".join(t.split())
            if t and t.lower() not in seen and len(t) > 1:
                seen.add(t.lower())
                keep.append(t)
        out[lang] = keep[:25]
    return out


def suggest(term: str, lang: str, region: str, http=None) -> list[str]:
    """YouTube's search suggestions for `term` as typed in `region` ([] if the service does not answer)."""
    import requests
    http = http or requests
    try:
        r = http.get(SUGGEST, params={"client": "firefox", "ds": "yt", "hl": lang, "gl": region, "q": term},
                     timeout=15, headers={"User-Agent": "Mozilla/5.0"})
        data = r.json() if r.status_code == 200 else []
    except Exception:  # noqa: BLE001 — a missing suggestion list is reported as "not checked", never invented
        return []
    return [str(x) for x in (data[1] if isinstance(data, list) and len(data) > 1 else [])]


def check(terms: dict[str, list[str]], regions: list[str],
          fetch: Callable[[str, str, str], list[str]] | None = None, pause: float = 0.3) -> dict[str, list[dict]]:
    """Each term with the suggestions it gets per region; `searched`: a suggestion starts with the term."""
    fetch = fetch or (lambda t, l, g: suggest(t, l, g))
    out: dict[str, list[dict]] = {}
    for lang, ts in terms.items():
        rows = []
        for t in ts:
            per = {}
            for g in regions:
                per[g] = fetch(t, lang, g)
                time.sleep(pause)
            low = t.lower()
            # whole words only: "frontier ai" is not "frontier airlines", «كلود» is not «كلوديا»
            hits = {g: [s for s in v if s.lower() == low or s.lower().startswith(low + " ")] for g, v in per.items()}
            rows.append({"term": t, "searched": any(hits.values()), "answered": any(per.values()),
                         "interest": sum(len(v) for v in hits.values()),
                         "regions": [g for g, v in hits.items() if v],
                         "suggestions": list(dict.fromkeys(s for v in hits.values() for s in v))[:5]})
        rows.sort(key=lambda r: (r["searched"], r["interest"]), reverse=True)
        out[lang] = rows
    return out


def hashtag(term: str) -> str:
    return "#" + re.sub(r"[^\w]+", "_", term.strip()).strip("_")


TITLE_CHARS = 60       # config/monetisation_playbook.md: about 50 to 60 characters
TITLE_LEAD = 40        # what a phone and a search result show before they cut the title


def title_notes(title: str, in_title: list[str]) -> list[str]:
    """Where the searched term sits in the title and how long the title is (channel strategy 2026-12-06: the keyword
    in the first 40 characters, under 60 where possible). Notes on the Review issue; the title is never changed here."""
    notes = []
    if len(title) > TITLE_CHARS:
        notes.append(f"Title length: {len(title)} characters; about {TITLE_CHARS} is what search results show in full.")
    starts = [title.lower().find(t.lower()) for t in in_title]
    if starts and min(starts) >= TITLE_LEAD:
        late = in_title[starts.index(min(starts))]
        notes.append(f"Title order: «{late}» starts at character {min(starts) + 1}; phones cut a title near "
                     f"{TITLE_LEAD}, so the searched term reads best before that.")
    return notes


def post_notes(plan: dict[str, Any], lang: str) -> list[str]:
    """Notes on the week's written LinkedIn and Facebook post, when reviewed/<week>/meta.yaml already has one."""
    from pipeline.publish import announce
    text = announce.post_text(plan, lang, "{url}")
    notes = announce.text_notes(text, lang) if text else []
    return ["", "LinkedIn and Facebook post: " + "; ".join(notes) + "."] if notes else []


def report(result: dict[str, list[dict]], plan: dict[str, Any], week: str, regions: list[str] | None = None,
           volumes: dict[str, dict[str, int | None]] | None = None) -> str:
    """The keyword list as a comment for the week's Review issue."""
    regions = regions or ["AE", "SA"]
    lines = [f"**Keyword list: `{week}`** (YouTube search suggestions, UAE and Saudi Arabia)", "",
             "A term is **searched** when YouTube suggests it as people type it. The number is how many suggestions "
             f"start with it, at most {10 * len(regions)} (10 per country): a rough sign of interest, not a search "
             "volume; terms at the top all tie.", ""]
    if not any(r["answered"] for rows in result.values() for r in rows):
        return "\n".join(lines + ["⚠️ YouTube's suggestion service did not answer: nothing was checked this run."])
    for lang, label in (("en", "English"), ("ar", "Arabic")):
        if not plan.get(f"episode_title_{lang}"):    # an English week has no Arabic title or posts to check
            continue
        rows = result.get(lang) or []
        hit = [r for r in rows if r["searched"]]
        miss = [r["term"] for r in rows if r["answered"] and not r["searched"]]
        title = str(plan.get(f"episode_title_{lang}") or "")
        in_title = [r["term"] for r in hit if r["term"].lower() in title.lower()]
        lines += [f"### {label}", ""]
        lines += [f"- **{r['term']}** ({r['interest']}; {', '.join(r['regions'])}): "
                  + "; ".join(r["suggestions"][:3]) for r in hit[:12]] or ["- none of the episode's terms is suggested"]
        if miss:
            lines += ["", "Not suggested (people do not search it this way): " + ", ".join(miss[:12])]
        lines += ["", f"Title: «{title}» " + (f"carries {', '.join(in_title)}." if in_title else
                                              "carries **no** searched term; consider one of the top terms."),
                  *title_notes(title, in_title), *post_notes(plan, lang),
                  *(search_volume.lines([r["term"] for r in rows], volumes, title, regions)
                    if volumes is not None else []),
                  "", "Suggested YouTube tags: `" + ", ".join(r["term"] for r in hit[:10]) + "`",
                  "Suggested hashtags (top 3): `" + " ".join(hashtag(r["term"]) for r in hit[:3]) + "`", ""]
    ar = {r["term"]: r for r in result.get("ar") or []}
    pairs = [(a, b) for a, b in (("الذكاء الاصطناعي", "ذكاء اصطناعي"),) if a in ar and b in ar]
    for a, b in pairs:
        win = a if ar[a]["interest"] >= ar[b]["interest"] else b
        lines += [f"Spelling: «{a}» {ar[a]['interest']} vs «{b}» {ar[b]['interest']} → use «{win}».", ""]
    lines += ["To use them: copy the tags and hashtags you want into `reviewed/<week>/meta.yaml` (`tags:`, `hashtags:`)."]
    return "\n".join(lines)


def run(week_dir: Path, cfg: dict[str, Any], fetch=None) -> tuple[dict, str]:
    plan = json.loads((week_dir / "plan.json").read_text(encoding="utf-8"))
    regions = (cfg.get("keywords") or {}).get("regions") or ["AE", "SA"]
    kw = cfg.get("keywords") or {}
    terms = seeds(plan)
    result = check(terms, regions, fetch)
    volumes = None
    if int(kw.get("volume_calls_per_month", 0)):
        # only the languages this edition reports on: an English week does not pay for Arabic terms
        volumes = search_volume.lookup([t for lang, ts in terms.items() if plan.get(f"episode_title_{lang}") for t in ts],
                                       regions, kw)
    (week_dir / "keywords.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return result, report(result, plan, week_dir.name, regions, volumes)
