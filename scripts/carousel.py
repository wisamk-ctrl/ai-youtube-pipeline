"""The weekly LinkedIn carousel (pipeline/publish/carousel.py), in two steps (founder 2026-12-07):

    python scripts/carousel.py draft <week> [out.pdf]   write reviewed/<week>/carousel.json and the PDF to check
    python scripts/carousel.py render <week> [out.pdf]  only render the PDF from carousel.json (no model, no post)
    python scripts/carousel.py post <week> [out.pdf]    render the PDF from carousel.json and post it on LinkedIn

The draft's text can be edited in carousel.json before posting. A week's carousel posts once
(data/announced.json, key linkedin_carousel).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.language import week_language  # noqa: E402
from pipeline.publish import announce as an  # noqa: E402
from pipeline.publish import carousel  # noqa: E402

HASHTAGS = {"en": "linkedin_hashtags_en", "ar": "linkedin_hashtags_ar"}


def _link(week: str) -> str:
    f = ROOT / "data" / "releases.json"
    q = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    vid = next((e.get("video_id") for e in q if e.get("week") == week and e.get("video_id")), "")
    return f"https://youtu.be/{vid}" if vid else ""


def post_text(data: dict, cfg: dict, lang: str, link: str) -> str:
    from pipeline.publish.description import hashtag_set
    s = cfg.get("social", {})
    tags = hashtag_set(s.get(HASHTAGS[lang], []), lang, (s.get("hashtag_limits") or {}).get("linkedin", 3))
    more = (f"Full episode: {link}" if lang == "en" else f"الحلقة الكاملة: {link}") if link else ""
    return "\n\n".join(x for x in (data["post"].strip(), more, " ".join(tags)) if x)


def main() -> None:
    import yaml
    action, week = sys.argv[1], sys.argv[2]
    pdf = Path(sys.argv[3]) if len(sys.argv) > 3 else ROOT / f"{week}-carousel.pdf"
    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    lang, week_dir, link = week_language(week), ROOT / "reviewed" / week, _link(week)
    if action == "draft":
        from pipeline import budget, usage
        budget.set_job("carousel", cfg=cfg)
        data = carousel.write(week_dir, cfg, lang)
        usage.write(week_dir, cfg.get("pricing"))   # 2026-12-09: what the carousel's words cost, beside them
    else:
        data = json.loads((week_dir / "carousel.json").read_text(encoding="utf-8"))
    carousel.render_pdf(data, lang, pdf, link)
    text = post_text(data, cfg, lang, link)
    print(f"{week}: {len(data['stories'])} stories, PDF {pdf}\n---\n{text}\n---")
    if data.get("unsupported"):
        print(f"FIGURES NOT IN THE SCRIPT: {', '.join(data['unsupported'])}")
    if action != "post":
        return
    record = ROOT / "data" / "announced.json"
    done = an.load(record, week)
    if done.get("linkedin_carousel"):
        print(f"already posted: {done['linkedin_carousel']}")
        return
    from pipeline.publish.social import LinkedIn
    res = LinkedIn(os.environ["LINKEDIN_TOKEN"], str(cfg.get("social", {}).get("linkedin_version", "202610"))
                   ).post_document(pdf, text, data.get("cover") or an.post_title({}, lang))
    done["linkedin_carousel"] = res.get("url") or res.get("post") or "posted"
    an.save(record, week, done)
    print(f"posted: {done['linkedin_carousel']}")


if __name__ == "__main__":
    main()
