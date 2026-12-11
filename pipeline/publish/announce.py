"""The episode's announcement on LinkedIn and the Facebook Page, once it is public (run_pipeline.py phase announce).

2026-11-23: a run that posted to LinkedIn and then failed on Facebook kept no record, so running it again would have
posted the episode to LinkedIn twice; an empty announcement text posted nowhere and said nothing. Each channel is
posted once and written to data/announced.json; whatever did not go out is returned as a problem, and the phase
fails on it so the run is reported.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Callable


def announce(text: str, done: dict[str, str], posters: dict[str, Callable[[], str]]) -> tuple[dict[str, str], list[str]]:
    """Post on every channel in `posters` not yet in `done`. Returns the updated record and what did not go out."""
    done, todo = dict(done), [c for c in posters if not done.get(c)]
    if todo and not text.strip():
        return done, [f"no announcement text (plan.json → linkedin_post_en / linkedin_post_ar is empty): "
                      f"nothing posted to {', '.join(todo)}"]
    problems = []
    for channel in todo:
        try:
            done[channel] = str(posters[channel]() or "posted")
        except Exception as exc:  # noqa: BLE001 — one channel must not stop the other, and must not go unreported
            problems.append(f"{channel}: not posted ({exc})")
    return done, problems


def load(path: Path, week: str) -> dict[str, str]:
    return json.loads(path.read_text(encoding="utf-8")).get(week, {}) if path.exists() else {}


def save(path: Path, week: str, done: dict[str, str]) -> None:
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data[week] = done
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


SHOW_NAME = {"ar": "أسبوع الذكاء الاصطناعي", "en": "AI This Week"}


def post_key(lang: str) -> str:
    """The meta.yaml key holding the announcement in the episode's own language (founder 2026-12-07: the Arabic
    edition's LinkedIn post went out with the English text and title; the Arabic one is all Arabic, title included,
    since the English edition has its own post). No fallback to the other language. The Arabic text is written in
    Modern Standard Arabic, not the spoken Ammani (founder 2026-12-08)."""
    return "linkedin_post_ar" if lang == "ar" else "linkedin_post_en"


def post_text(plan: dict, lang: str, link: str = "") -> str:
    return str(plan.get(post_key(lang)) or "").replace("{url}", link).strip()


def post_title(plan: dict, lang: str, cfg: dict | None = None) -> str:
    """The video title shown on the LinkedIn/Facebook post: the episode's title in its own language."""
    show = (cfg or {}).get("publish", {}).get(f"show_name_{lang}") if lang == "ar" else None
    return str(plan.get(f"episode_title_{lang}") or show or SHOW_NAME.get(lang, SHOW_NAME["en"])).strip()


def text_fault(plan: dict, breaking: bool = False, lang: str = "en") -> str:
    """"" when the episode has its announcement text; else what to do about it. Asked before the publish render
    (2026-11-30: W48-en went public with no text, and the LinkedIn and Facebook step failed only afterwards)."""
    key = post_key(lang)
    if breaking or str(plan.get(key) or "").strip():
        return ""
    return (f"no announcement text for LinkedIn and Facebook: add `{key}` (with {{url}} where the link goes) "
            "to reviewed/<week>/meta.yaml, or set publish.require_announcement: false to publish without one")


HOOK_CHARS = 140       # what LinkedIn shows before "…more"
_ANNOUNCES = re.compile(r"^\W*(new episode|this week'?s episode|episode \d+ is (out|live)|out now|now live|"
                        r"حلقة جديدة|الحلقة الجديدة|حلقة هذا الأسبوع)", re.I)
_AR, _LATIN = re.compile(r"[\u0600-\u06FF]"), re.compile(r"[A-Za-z]")
_LINK = re.compile(r"https?://|\{url\}")


def text_notes(text: str, lang: str = "en", max_hashtags: int = 3) -> list[str]:
    """What to look at in a written post before it goes out (channel strategy 2026-12-06): notes for the founder,
    never a refusal, and nothing is rewritten. The opening must be the claim, not "new episode"; LinkedIn uses at
    most three hashtags; and an Arabic post is laid out right to left by its first strong letter, so a line that
    opens in Latin letters, or carries a link beside Arabic words, shows with its punctuation on the wrong side."""
    notes = []
    text = text.strip()
    if _ANNOUNCES.search(text[:HOOK_CHARS]):
        notes.append(f"the first {HOOK_CHARS} characters announce an episode: open with the story's claim instead")
    tags = re.findall(r"#\w+", text)
    if len(tags) > max_hashtags:
        notes.append(f"{len(tags)} hashtags: {max_hashtags} at most")
    if lang == "ar":
        latin_tags = [t for t in tags if not _AR.search(t)]
        if latin_tags:
            notes.append("Latin hashtags in an Arabic post: " + " ".join(latin_tags))
        for n, line in enumerate(text.splitlines(), 1):
            first = next((c for c in line if _AR.match(c) or _LATIN.match(c)), "")
            if not _AR.search(line) or not first:
                continue
            if _LINK.search(line):
                notes.append(f"line {n}: a link beside Arabic words; put the link on its own line")
            elif _LATIN.match(first):
                notes.append(f"line {n}: opens in Latin letters, so it is laid out left to right; start it with an Arabic word")
    return notes
