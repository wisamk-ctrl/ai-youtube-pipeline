"""Real photos and generated clips (founder 2026-11-20: "real photos of individuals related to the companies… and
more animations… digital, then real, then digital").

photo      [Visual: photo <subject>] — a real photo of a named person, building or product from Wikimedia Commons,
           taken only under a licence that allows reuse with credit (CC0, public domain, CC BY, CC BY-SA). The
           author and licence go into the episode's credits. No such photo: a card with the person's name and role,
           or the company's name for a building (visual_assets.photo_card_text; 2026-12-11).
           Never news-agency or press photos (rights unknown), never a generated likeness of a real person.
generated  [Visual: generated <scene>] — a clip we generate (HeyGen video, Higgsfield models): concept scenes only,
           no real person, logo or event. Made by the founder from the generation pack in the Review issue and
           listed in reviewed/<week>/visuals.yaml; until then the scene text is searched as stock.
"""
from __future__ import annotations

import html
import logging
import re
from pathlib import Path
from typing import Any

import requests

log = logging.getLogger(__name__)
API = "https://commons.wikimedia.org/w/api.php"
# Wikimedia's User-Agent policy asks for a descriptive agent with a way to reach the operator; a generic one is
# rate-limited first (2026-12-11: the Sam Jacobs original answered 429 on three renders, six hours apart, while a
# scaled thumbnail fetched in the same second came through). The contact is the project's page, never an email.
PROJECT_URL = "https://github.com/wisamk-ctrl/ai-youtube-pipeline"
UA = {"User-Agent": f"ai-youtube-pipeline/1.0 ({PROJECT_URL}; editorial photo search, a few files per video)"}
THUMB_WIDTH = 1280        # a standard Commons thumbnail size, asked for when the first file link is refused
_REUSABLE = re.compile(r"^(cc0|public domain|pd\b.*|cc[ -]by(-sa)?[ -]\d(\.\d)?.*)$", re.I)
_NOT_OK = re.compile(r"\b(nc|nd|non-?commercial|no ?deriv|fair use|all rights reserved)\b", re.I)
DIGITAL, REAL = ("stock", "generated", "motion"), ("photo",)


def reusable(licence: str) -> bool:
    lic = (licence or "").strip()
    return bool(_REUSABLE.match(lic)) and not _NOT_OK.search(lic)


def _text(value: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", value or "")).strip()


_GENERIC = {"headquarters", "hq", "head", "office", "offices", "campus", "building", "tower", "towers", "center",
            "centre", "the", "of", "in", "at", "and", "photo", "portrait"}


def _name_words(subject: str) -> list[str]:
    """The words of the subject before its first generic word: "OpenAI headquarters" → ["openai"]; a person's name
    → all of it. A photo's file title must contain every one of them (2026-11-21: "OpenAI headquarters" matched
    the European Southern Observatory)."""
    out = []
    for w in re.findall(r"[\w']+", subject.lower()):
        if w in _GENERIC:
            break
        out.append(w)
    return out


def is_place(subject: str) -> bool:
    """A building or office rather than a person: it names a generic place word ("OpenAI headquarters")."""
    return any(w in _GENERIC - {"the", "of", "in", "at", "and", "photo", "portrait"}
               for w in re.findall(r"[\w']+", subject.lower()))


def names_person(title: str, need: list[str]) -> bool:
    """The file title carries the name as one run of words, and not as someone's father's name: "Hamdan bin
    Mohammed bin Rashid Al Maktoum" must not match "Mohammed bin Rashid Al Maktoum" (W48: the Crown Prince's
    photo went out as his father)."""
    if not need:
        return True
    words = re.findall(r"[\w']+", title.lower())
    n = len(need)
    for i in range(len(words) - n + 1):
        if words[i:i + n] == need and (i == 0 or words[i - 1] not in {"bin", "ibn", "bint", "ben", "son", "daughter"}):
            return True
    return False


# Heads of state, royals and ministers are shown only from a hand-checked pin (config/photo_pins.yaml): an
# automatic search put the wrong man on screen twice (W48: Sheikh Hamdan as his father; the 2026-11-30 drafts
# showed unchecked portraits). Without a pin the shot becomes a name card.
_PIN_ONLY = re.compile(r"\b(sheikh|shaikh|sheikha|prince|princess|king|queen|emir|amir|sultan|crown|minister|"
                       r"president|al nahyan|al maktoum|al saud|al thani|al sabah|al khalifa|al said|bin zayed|"
                       r"bin rashid|bin salman|bin mohammed|bin hamad)\b", re.IGNORECASE)


def needs_pin(subject: str) -> bool:
    """True for a subject that may only be shown from a hand-checked pin."""
    return bool(_PIN_ONLY.search(subject or ""))


def pinned(subject: str, path: Path | None = None) -> str | None:
    """A hand-checked Commons file for this subject (config/photo_pins.yaml), as "File:…", or None."""
    import yaml
    path = path or Path(__file__).resolve().parents[2] / "config" / "photo_pins.yaml"
    pins = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.exists() else {}
    key = _pin_key(subject)
    return next((str(v) for k, v in pins.items() if _pin_key(str(k)) == key), None)


_HONORIFIC = re.compile(r"\b(his|her|royal|highness|excellency|h\.?\s?h\.?|h\.?\s?e\.?|sheikh|shaikh|sheikha|crown|"
                        r"prince|princess|dr)\b\.?", re.IGNORECASE)


def _pin_key(name: str) -> str:
    """A pin matches the name however the director styles it ("Sheikh …", "His Highness …", "Crown Prince …"):
    honorifics and punctuation are left out of the comparison (2026-11-30, the Gulf series pins)."""
    plain = _HONORIFIC.sub(" ", name.replace(",", " "))
    return " ".join(plain.lower().split())


def _get(http, params, tries: int = 4):
    import time
    for n in range(tries):
        r = http.get(API, timeout=30, headers=UA, params=params)
        if getattr(r, "status_code", 200) != 429 or n == tries - 1:
            r.raise_for_status()
            return r.json()
        time.sleep(5 * (n + 1))               # Commons asks clients to back off


def commons_search(subject: str, min_width: int = 1200, http=requests, avoid: set[str] | None = None) -> dict[str, Any] | None:
    """The first Commons photo of `subject` under a reusable licence, as a credit-ready dict, or None.
    `File:<name>` names one exact file. Files in `avoid` (used in earlier episodes) are skipped."""
    base = {"action": "query", "format": "json", "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 1920}
    exact = subject.startswith("File:")
    params = {**base, "titles": subject} if exact else \
        {**base, "generator": "search", "gsrnamespace": 6, "gsrlimit": 25, "gsrsearch": f"{subject} filetype:bitmap"}
    if not exact and is_place(subject):
        return None   # buildings only from photo_pins.yaml: a keyword search matched HUMAIN to a Paris street (W48)
    data = _get(http, params) or {}
    pages = sorted((data.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    need = [] if exact else _name_words(subject)
    for p in pages:
        title = p.get("title", "")
        if title in (avoid or set()) or not names_person(title, need):
            continue
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        lic = _text((meta.get("LicenseShortName") or {}).get("value", ""))
        if not reusable(lic) or (info.get("width") or 0) < min_width:
            continue
        return {"provider": "Wikimedia Commons", "title": title, "license": lic,
                "author": _text((meta.get("Artist") or {}).get("value", "")) or "unknown",
                "url": info.get("descriptionurl", ""), "file": info.get("thumburl") or info.get("url", "")}
    return None


def _wait(resp, least: float) -> float:
    """Seconds to wait after a 429: our own back-off or the server's Retry-After, whichever is longer (2026-12-11:
    a short Retry-After replaced the 20, 60 and 120 s waits, and all four tries were over in about 30 s)."""
    asked = str((getattr(resp, "headers", None) or {}).get("Retry-After", "")).strip()
    return max(float(least), min(float(asked), 180.0)) if asked.isdigit() else float(least)


def _download(url: str, http, waits: tuple[float, ...]):
    """The response for `url`, asked again after each wait while the answer is 429. The caller reads the status."""
    import time
    resp = http.get(url, timeout=60, headers=UA)
    for wait in waits:
        if getattr(resp, "status_code", 200) != 429:
            break
        pause = _wait(resp, wait)
        log.warning("Photo %s: 429 from Wikimedia, asking again in %.0f s", url.split("?")[0].rsplit("/", 1)[-1][:60], pause)
        time.sleep(pause)
        resp = http.get(url, timeout=60, headers=UA)
    return resp


def _scaled(title: str, http, width: int = THUMB_WIDTH) -> str:
    """The link of a standard-size thumbnail of one Commons file, or "" when there is none."""
    data = _get(http, {"action": "query", "format": "json", "prop": "imageinfo", "iiprop": "url", "iiurlwidth": width,
                       "titles": title}) or {}
    for p in (data.get("query") or {}).get("pages", {}).values():
        return str(((p.get("imageinfo") or [{}])[0]).get("thumburl") or "")
    return ""


def local_photo(subject: str, folder: Path) -> tuple[Path, dict[str, Any]] | None:
    """`Local:<file>`: a photo kept in reviewed/<week>/photos/ (founder 2026-12-12: the organiser's own media-centre
    photos for GITEX), credited from photos/credits.yaml. No file or no credit → None (never shown uncredited)."""
    import yaml
    name = subject.removeprefix("Local:").strip()
    path = folder / name
    if not name or Path(name).name != name or not path.is_file():
        return None
    cred_file = folder / "credits.yaml"
    entry = (yaml.safe_load(cred_file.read_text(encoding="utf-8")) or {}).get(name) if cred_file.exists() else None
    if not isinstance(entry, dict) or not entry.get("provider"):
        return None
    return path, {"provider": str(entry["provider"]), "title": name, "license": str(entry.get("license", "")),
                  "author": str(entry.get("author", "")), "url": str(entry.get("url", ""))}


def fetch_photo(subject: str, cache: Path, http=requests, avoid: set[str] | None = None) -> tuple[Path, dict[str, Any]] | None:
    """(file, credit) for the subject's photo, None when Commons has no reusable one; raises when the file exists
    but could not be downloaded (the caller draws a name card and logs why). A file fetched before, by this
    episode or its twin, is read from `cache` and never asked for again."""
    pin = None if subject.startswith("File:") else pinned(subject)
    found = commons_search(pin or subject, http=http, avoid=None if pin else avoid)
    if not found or not found["file"]:
        return None
    cache.mkdir(parents=True, exist_ok=True)
    dest = cache / (re.sub(r"[^\w]+", "_", found["title"])[:80] + Path(found["file"].split("?")[0]).suffix)
    if not dest.exists() or not dest.stat().st_size:
        # Wikimedia answers 429 when several photos are fetched at once (UAE draft 2026-12-01; the 2026-12-11 Shorts
        # rendered two to five at a time from GitHub's shared addresses).
        img = _download(found["file"], http, (20, 60))
        if getattr(img, "status_code", 200) == 429:
            # Still refused: the same picture as a standard thumbnail, which Wikimedia serves from its thumbnail
            # hosts (the refused Sam Jacobs link was the full-size original on upload.wikimedia.org).
            try:
                alt = _scaled(found["title"], http)
            except Exception as exc:  # noqa: BLE001 — the first refusal is the one to report
                log.warning("Photo %s: no thumbnail link (%s)", found["title"], exc)
                alt = ""
            if alt and alt != found["file"]:
                log.warning("Photo %s: still 429 after the waits; trying its %d px thumbnail", found["title"], THUMB_WIDTH)
                img = _download(alt, http, (30,))
        img.raise_for_status()
        part = dest.with_name(dest.name + ".part")
        part.write_bytes(img.content)
        part.replace(dest)
    return dest, found


def generation_pack(shots: list, own: dict[str, list[str]]) -> str:
    """The generated shots still without a clip, as prompts the founder can run (HeyGen, Higgsfield)."""
    todo, seen = [], set()
    for s in shots:
        key = " ".join(s.payload.lower().split())
        if s.kind == "generated" and key not in own and key not in seen:
            seen.add(key)
            todo.append(s.payload)
    if not todo:
        return ""
    lines = ["Generated clips to make (16:9, 5–8 s, no real person, logo or readable text; tech/AI house look):", ""]
    lines += [f"{n}. {p}" for n, p in enumerate(todo, 1)]
    lines += ["", "Then commit reviewed/<week>/visuals.yaml with each prompt as a key and the clip's link as its value. "
              "Until a clip is listed, the shot uses stock footage for the same words."]
    return "\n".join(lines)


def variety_notes(shots: list) -> list[str]:
    """Shot-list notes: a stock search used more than once, and long runs of digital shots with no real one."""
    notes, counts = [], {}
    for s in shots:
        if s.kind == "stock":
            key = " ".join(s.payload.lower().split())
            counts[key] = counts.get(key, 0) + 1
    notes += [f"stock search «{k}» used {n} times" for k, n in counts.items() if n > 1]
    run, longest, has_real = 0, 0, False
    for s in shots:
        if s.kind in DIGITAL:
            run += 1
            longest = max(longest, run)
        elif s.kind in REAL:
            has_real, run = True, 0
    if not has_real and longest:
        notes.append("no real photo shots (aim for one per story with a named person or company)")
    elif longest > 2:
        notes.append(f"{longest} digital shots in a row before a real one (aim for no more than 2)")
    return notes


def record_used(path: Path, week: str, titles: list[str], on: str | None = None) -> None:
    """data/photos_used.json: the Commons files each episode showed, so the next ones pick other angles. `on`
    (YYYY-MM-DD, the day the episode was published) goes into `<file>.dates.json` beside it, so a clip can come
    back once that episode is old enough (founder 2026-12-15, stock: after 4 weeks)."""
    import json
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data[week] = sorted(set(titles))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(sorted(data.items())), ensure_ascii=False, indent=1), encoding="utf-8")
    if on:
        dates_f = _dates_file(path)
        dates = json.loads(dates_f.read_text(encoding="utf-8")) if dates_f.exists() else {}
        dates[week] = on
        dates_f.write_text(json.dumps(dict(sorted(dates.items())), indent=1) + "\n", encoding="utf-8")


def _dates_file(path: Path) -> Path:
    return path.with_name(path.stem + ".dates.json")


def week_date(key: str, dates: dict[str, str]):
    """The day an episode went out: recorded in the dates file, else read from its name (a weekly '2026-W50' is
    that ISO week's Sunday; a Short or wrap-up '2026-12-11-…' its date). None when unknown (an explainer named
    '2026-s2e04-…' before dates were recorded): it then counts as recent."""
    import re
    from datetime import date
    if key in dates:
        return date.fromisoformat(dates[key])
    m = re.match(r"(\d{4})-W(\d{2})", key)
    if m:
        return date.fromisocalendar(int(m.group(1)), int(m.group(2)), 7)
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", key)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None


def used_elsewhere(path: Path, week: str, older_than_days: int | None = None, today=None) -> set[str]:
    """Everything the other weeks recorded. `week` may be an Arabic week: its English cut ("<week>-en") counts as
    the same episode, and so do a breaking Short's English and Arabic twins (founder 2026-12-06).
    `older_than_days`: episodes that went out more than that many days ago no longer count, so their clips may be
    shown again (founder 2026-12-15: stock clips come back after 4 weeks; Pixabay alone had run out)."""
    import json
    from datetime import date, timedelta
    from pipeline.language import story_week
    if not path.exists():
        return set()
    def same(k: str) -> bool:
        return (k in (week, f"{week}-en") or k.removesuffix("-en") == week
                or ("-brk-" in week and story_week(k) == story_week(week)))
    dates_f = _dates_file(path)
    dates = json.loads(dates_f.read_text(encoding="utf-8")) if dates_f.exists() else {}
    cutoff = (today or date.today()) - timedelta(days=older_than_days) if older_than_days else None
    def recent(k: str) -> bool:
        d = week_date(k, dates)
        return cutoff is None or d is None or d >= cutoff
    return {t for k, ts in json.loads(path.read_text(encoding="utf-8")).items() if not same(k) and recent(k) for t in ts}
