"""Should a rendered breaking Short post on its own, without the founder's `post <week>`? (founder 2026-11-25)

The founder asked for breaking Shorts to go out as soon as the news lands, unless the pipeline is not sure,
as a test until `breaking.auto_post_until`. "Sure" means the script already passed its figure and source
checks (no draft exists otherwise) and the finished video passed scripts/short_check.py with nothing flagged.
Explainer Shorts still wait for the founder.

    python scripts/breaking_auto.py <week> "<short_check report>"   → exit 0 = post now, 1 = hold; prints why"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
PASSED = "✅ **Automatic check passed**"


def decide(week: str, qc: str, settings: dict, now: datetime | None = None,
           drafted: str = "automatically", script: str = "") -> tuple[bool, str]:
    now = now or datetime.now(timezone.utc)
    if str(week).endswith("-ar"):
        # Founder rule 2026-11-30: a voice is heard before it goes out. The Arabic twin (founder 2026-12-06) is a new
        # voice every time, so it never posts on its own, whatever the checks say.
        return False, "the Arabic twin waits for your listen and your `post`: it goes out an hour after the English one"
    if "by hand" in str(drafted).lower():   # founder 2026-12-02: a Short made by hand waits for `post`
        return False, "made by hand, so it waits for your `post`"
    from pipeline.breaking import paused
    word = paused(script, (settings.get("breaking") or {}).get("pause_words"))
    if word:   # founder 2027-01-02: nothing on the regional conflict goes out on its own
        return False, f"it mentions \"{word}\", a paused subject (breaking.pause_words), so it waits for your `post`"
    until = (settings.get("breaking") or {}).get("auto_post_until")
    if not until:
        return False, "auto-posting is off: waiting for your `post`"
    forever = str(until).strip().lower() == "never"   # founder 2026-12-02: on for good, no end date
    end = None if forever else until if isinstance(until, datetime) else datetime.fromisoformat(str(until))
    if end and now >= end:
        return False, f"the auto-post test ended {end:%a %d %b %H:%M}: waiting for your `post`"
    if "-brk-" not in week:
        return False, "only breaking Shorts post on their own: waiting for your `post`"
    if not qc.strip().startswith(PASSED):
        flagged = "\n".join(ln for ln in qc.splitlines() if ln.startswith("- ")) or "no automatic check result"
        return False, f"not sure, so held for you:\n{flagged}"
    return True, ("posting now on its own" if forever else f"posting now on its own (your test until {end:%a %d %b %H:%M})")


if __name__ == "__main__":
    s = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8")) or {}
    meta = ROOT / "reviewed" / sys.argv[1] / "breaking.yaml"
    drafted = (yaml.safe_load(meta.read_text(encoding="utf-8")) or {}).get("drafted", "") if meta.exists() else ""
    script = ROOT / "reviewed" / sys.argv[1] / "script.md"
    ok, why = decide(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "", s, drafted=drafted,
                     script=script.read_text(encoding="utf-8") if script.exists() else "")
    print(why)
    sys.exit(0 if ok else 1)
