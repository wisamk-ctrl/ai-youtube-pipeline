"""Make the Arabic twin of a breaking Short that was drafted without one (founder 2026-12-15: Copilot's failed its checks
on 12 Dec). Rebuilds the English draft from reviewed/<week>/ (pipeline/breaking.load_draft) and runs the same
translation and checks as the news watch (pipeline/breaking_ar.run). Run by .github/workflows/breaking-twin.yml.

Prints BREAKING_AR=<twin folder>, empty when the translation failed its checks again. Needs ANTHROPIC_API_KEY."""
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def mark(done: dict, week: str, twin: str) -> None:
    """data/breaking.json: the story drafted as `week` now has its twin."""
    for entry in done.get("stories", {}).values():
        if entry.get("week") == week:
            entry["twin"] = twin
            entry.pop("twin_skipped", None)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    from pipeline import breaking, breaking_ar, budget
    from pipeline.config import load_settings
    week = sys.argv[1].strip()
    folder = ROOT / "reviewed" / week
    if not week.endswith("-en") or not (folder / "breaking.yaml").exists():
        sys.exit(f"{week}: not an English breaking Short in reviewed/")
    if (ROOT / "reviewed" / breaking_ar.twin_week(week) / "breaking.yaml").exists():
        sys.exit(f"{week} already has its Arabic twin")
    cfg = load_settings()
    budget.set_job("news-watch", cfg=cfg)
    twin = breaking_ar.run(breaking.load_draft(folder), week, cfg, budget.anthropic_client(max_retries=2),
                           datetime.now(timezone.utc))
    if twin:
        breaking.keep_usage(ROOT / "reviewed" / twin, cfg.get("pricing"))
        done = breaking.load_done()
        mark(done, week, twin)
        breaking.DONE.write_text(json.dumps(done, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"BREAKING_AR={twin or ''}")
