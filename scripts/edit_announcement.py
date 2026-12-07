"""Rewrite the text of an episode's LinkedIn post that is already live, from reviewed/<week>/meta.yaml.

    python scripts/edit_announcement.py <week> [--dry-run]

The text is the week's own-language announcement (`linkedin_post_ar` for an Arabic week, `linkedin_post_en` for an
English one) with {url} filled from data/releases.json; the post is the one data/announced.json recorded. Only the
post's text changes. Founder 2026-12-07: the Arabic W49 post had gone out in English.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.language import week_language  # noqa: E402
from pipeline.publish import announce as an  # noqa: E402


def plan_edit(week: str, root: Path = ROOT) -> tuple[str, str]:
    """(the LinkedIn post, its new text) for a week, or SystemExit saying what is missing."""
    lang = week_language(week)
    meta = yaml.safe_load((root / "reviewed" / week / "meta.yaml").read_text(encoding="utf-8")) or {}
    releases = json.loads((root / "data" / "releases.json").read_text(encoding="utf-8"))
    video = next((e.get("video_id") for e in releases if e.get("week") == week and e.get("video_id")), "")
    post = an.load(root / "data" / "announced.json", week).get("linkedin", "")
    text = an.post_text(meta, lang, f"https://youtu.be/{video}")
    missing = [w for w, ok in ((f"`{an.post_key(lang)}` in reviewed/{week}/meta.yaml", text),
                               ("a video id in data/releases.json", video),
                               ("a LinkedIn post in data/announced.json", post)) if not ok]
    if missing:
        raise SystemExit(f"{week}: nothing edited, missing " + "; ".join(missing))
    return post, text


def main() -> None:
    week, dry = sys.argv[1], "--dry-run" in sys.argv
    post, text = plan_edit(week)
    print(f"{week}: LinkedIn post {post}\n---\n{text}\n---")
    if dry:
        print("dry run: not sent")
        return
    from pipeline.publish.social import LinkedIn
    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    LinkedIn(os.environ["LINKEDIN_TOKEN"], str(cfg.get("social", {}).get("linkedin_version", "202610"))).edit_text(post, text)
    print("LinkedIn post text replaced")


if __name__ == "__main__":
    main()
