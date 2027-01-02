"""The weekly LinkedIn carousel (pipeline/publish/carousel.py), in two steps (founder 2026-12-07):

    python scripts/carousel.py draft <week> [out.pdf]   write reviewed/<week>/carousel.json and the PDF to check
    python scripts/carousel.py render <week> [out.pdf]  only render the PDF from carousel.json (no model, no post)
    python scripts/carousel.py post <week> [out.pdf]    render the PDF from carousel.json and post it on LinkedIn
    python scripts/carousel.py instagram <week> [out.pdf]  the same slides as JPEGs, posted as an Instagram carousel
                                                        (2026-12-13), once (data/announced.json, instagram_carousel)

A stand-alone carousel (reviewed/<name>/carousel.json with `slides` and its own `caption`, founder 2027-01-01) has no
script and goes to Instagram only: `render` shows it and checks the Instagram sign-in, `instagram` posts it, with
`first_comment` under it.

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


def instagram_text(data: dict, cfg: dict, lang: str) -> str:
    """The Instagram caption: the post's text (it ends on the question), the bio-link line and place tags."""
    if data.get("slides"):
        return data["caption"].strip()      # approved word for word, hashtags included
    from pipeline.publish.description import hashtag_set
    s = cfg.get("social", {})
    tags = hashtag_set([*data.get("hashtags", []), *s.get(f"hashtags_{lang}", [])], lang,
                       (s.get("hashtag_limits") or {}).get("instagram", 5))
    more = "Full episode on YouTube: link in bio" if lang == "en" else "الحلقة الكاملة على يوتيوب: الرابط في الصفحة"
    return "\n\n".join(x for x in (data["post"].strip(), more, " ".join(tags)) if x)


def _instagram(cfg: dict):
    from pipeline.publish.social import FB_GRAPH, Instagram
    s = cfg.get("social", {})
    return Instagram(os.environ["INSTAGRAM_GRAPH_TOKEN"], s.get("instagram_api_version", "v23.0"), base=FB_GRAPH,
                     uid=str(s.get("instagram_user_id") or ""))


def post_instagram(week: str, data: dict, cfg: dict, lang: str, link: str) -> str:
    """Render the slides, put them on the preview-media release (public links Instagram fetches), post them."""
    import tempfile
    sys.path.insert(0, str(ROOT / "scripts"))
    import preview_media as pm
    with tempfile.TemporaryDirectory() as tmp:
        imgs = carousel.render_images(data, lang, Path(tmp), f"{week}-carousel", link)
        pm.release_id()
        pm._gh(["release", "upload", pm.TAG, "--repo", pm.repo(), "--clobber", *map(str, imgs)])
        urls = [pm.url(f.name) for f in imgs]
    ig = _instagram(cfg)
    mid = ig.post_carousel(urls, instagram_text(data, cfg, lang))
    if data.get("first_comment") and not ig.comment(mid, data["first_comment"]):
        print("first comment not posted: add it by hand")
    return ig.permalink(mid) or mid


def standalone(action: str, week: str, pdf: Path, cfg: dict, lang: str) -> None:
    if action not in ("render", "instagram"):
        sys.exit(f"{week} is a stand-alone Instagram carousel: use render or instagram, not {action}")
    data = json.loads((ROOT / "reviewed" / week / "carousel.json").read_text(encoding="utf-8"))
    if data.get("hold") and action == "instagram":
        sys.exit(f"{week} is on hold, nothing posted: {data['hold']}")
    if not 2 <= len(data["slides"]) <= 10:
        sys.exit(f"an Instagram carousel takes 2 to 10 slides, not {len(data['slides'])}")
    carousel.render_pdf(data, lang, pdf)
    print(f"{week}: {len(data['slides'])} slides, PDF {pdf}\n---\n{instagram_text(data, cfg, lang)}\n---\n"
          f"First comment: {data.get('first_comment', '')}")
    record = ROOT / "data" / "announced.json"
    done = an.load(record, week)
    if done.get("instagram_carousel"):
        print(f"already posted: {done['instagram_carousel']}")
        return
    if action == "render":
        if os.environ.get("INSTAGRAM_GRAPH_TOKEN"):
            print(f"Instagram answers: @{_instagram(cfg).whoami()}. Nothing was posted.")
        return
    done["instagram_carousel"] = post_instagram(week, data, cfg, lang, "")
    an.save(record, week, done)
    print(f"posted: {done['instagram_carousel']}")


def main() -> None:
    import yaml
    action, week = sys.argv[1], sys.argv[2]
    pdf = Path(sys.argv[3]) if len(sys.argv) > 3 else ROOT / f"{week}-carousel.pdf"
    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    lang, week_dir, link = week_language(week), ROOT / "reviewed" / week, _link(week)
    if (week_dir / "carousel.json").exists() and "slides" in json.loads((week_dir / "carousel.json").read_text(encoding="utf-8")):
        return standalone(action, week, pdf, cfg, lang)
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
    if action not in ("post", "instagram"):
        return
    record = ROOT / "data" / "announced.json"
    done = an.load(record, week)
    if action == "instagram":
        if done.get("instagram_carousel"):
            print(f"already posted: {done['instagram_carousel']}")
            return
        print(instagram_text(data, cfg, lang))
        done["instagram_carousel"] = post_instagram(week, data, cfg, lang, link)
        an.save(record, week, done)
        print(f"posted: {done['instagram_carousel']}")
        return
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
