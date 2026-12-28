"""The founder's OK for a breaking Short: approve its social queue entry, due now, with its LinkedIn post.

An Arabic twin (`<id>-ar`, founder 2026-12-06) is approved the same way, by its own `post <id>-ar`, but it is due
`breaking.arabic_twin.stagger_minutes` (0: as soon as approved, founder 2026-12-06) after its English Short and never before it: the entry names the English
one in `after`, and social.post_due holds it until that one is approved and its time plus the stagger has come.

Usage: python scripts/breaking_post.py <week>   (after `social.py plan <week>`)"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))   # `python scripts/breaking_post.py` must find the pipeline package

TEXT = {
    "en": {"note": "Presented by my AI digital twin, with my consent. Informational only.",
           "tiktok_from": "Full episode on YouTube: link in bio",
           "more": "More on this in Sunday's episode of AI This Week.",
           "tiktok_to": "More on this in Sunday's episode of AI This Week. Follow so you don't miss it.",
           "latest": "Latest full episode", "channel": "Channel"},
    "ar": {"note": "يقدّم هذا المقطع توأمي الرقمي المولَّد بالذكاء الاصطناعي، بموافقتي. للمعلومات فقط.",
           "tiktok_from": "الحلقة الكاملة على يوتيوب",
           "more": "المزيد عن هذا الخبر في حلقة الأحد من «أسبوع الذكاء الاصطناعي».",
           "tiktok_to": "المزيد عن هذا الخبر في حلقة الأحد من «أسبوع الذكاء الاصطناعي». تابعونا حتى لا يفوتكم.",
           "latest": "آخر حلقة كاملة", "channel": "القناة"},
}
FMT = "%Y-%m-%dT%H:%M:%SZ"


def approve(week: str, queue: Path = ROOT / "data" / "social_queue.json", root: Path = ROOT, now: datetime | None = None) -> int:
    now = now or datetime.now(timezone.utc)
    meta = yaml.safe_load((root / "reviewed" / week / "breaking.yaml").read_text(encoding="utf-8")) or {}
    if meta.get("sample"):     # 2026-12-03: a sample made for a company to see is never posted on our accounts
        return 0               # (no UAE Advertiser Permit; and it is their announcement, not our news)
    cfg = yaml.safe_load((root / "config" / "settings.yaml").read_text(encoding="utf-8")) or {}
    s = cfg.get("social", {})
    lang = "ar" if week.endswith("-ar") else "en"
    t = TEXT[lang]
    tags = " ".join(s.get(f"linkedin_hashtags_{lang}", []) or s.get("linkedin_hashtags_en", []))
    q, n = json.loads(queue.read_text(encoding="utf-8")), 0
    due, after, stagger = now, "", 0
    if lang == "ar":   # an hour after the English Short, never before it
        from pipeline.breaking_ar import english_week, opts
        stagger = int(opts(cfg)["stagger_minutes"])
        after = f"{english_week(week)}#1"
        first = next((e for e in q if e.get("id") == after), None)
        base = (datetime.strptime(first["due"], FMT).replace(tzinfo=timezone.utc)
                if first and first.get("approved") else now)
        due = max(now, base + timedelta(minutes=stagger))
    for e in q:
        if e["week"] != week:
            continue
        e["approved"], e["due"] = True, due.strftime(FMT)
        if after:
            e["after"], e["after_minutes"] = after, stagger
        tt = e["captions"].get("tiktok", "")
        e["captions"]["tiktok"] = tt.replace(t["tiktok_from"], t["tiktok_to"])
        if meta.get("linkedin") and "linkedin" in e["captions"]:
            from pipeline.publish import playlists
            from pipeline.publish.social import follow_line
            ep = playlists.latest_episode_url(lang=lang)   # founder 2026-11-28: YouTube first, then Instagram and TikTok
            links = "".join([f"\n{t['latest']}: {ep}" if ep else "",
                             f"\n{t['channel']}: {s['channel_url']}" if s.get("channel_url") else "", follow_line(s, lang)])
            e["captions"]["linkedin"] = (f"{meta['linkedin'].strip()}\n\n{t['more']}"
                                         f"{links}\n\n{t['note']}\n\n{tags}").strip()
        n += 1
    queue.write_text(json.dumps(q, ensure_ascii=False, indent=2), encoding="utf-8")
    return n


if __name__ == "__main__":
    print(f"approved {approve(sys.argv[1])} entr(ies) for {sys.argv[1]}")
