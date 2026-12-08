"""The episode's announcement on LinkedIn and the Facebook Page, once it is public (run_pipeline.py phase announce).

2026-11-23: a run that posted to LinkedIn and then failed on Facebook kept no record, so running it again would have
posted the episode to LinkedIn twice; an empty announcement text posted nowhere and said nothing. Each channel is
posted once and written to data/announced.json; whatever did not go out is returned as a problem, and the phase
fails on it so the run is reported.
"""
from __future__ import annotations

import json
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
