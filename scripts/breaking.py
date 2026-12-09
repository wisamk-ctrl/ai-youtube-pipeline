"""Draft a breaking-news Short from what the news watch flagged (pipeline/breaking.py), and its Arabic twin
(pipeline/breaking_ar.py, founder 2026-12-06).

Prints the new folder names (reviewed/<name>/) on the last lines: BREAKING=<English> and BREAKING_AR=<Arabic twin>,
either empty. Needs ANTHROPIC_API_KEY.

2026-12-09: Claude's spend is capped per run (pipeline/budget.py, job news-watch) and an empty balance fails the run
with a plain message instead of a quiet "nothing drafted" (56 runs stayed green while every draft crashed). A spend
problem met after the English Short was drafted (its Arabic twin) is written to breaking_error.txt: the workflow saves
and renders the Short first, then fails on it."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    from pipeline import breaking, breaking_ar, budget
    from pipeline.config import load_settings
    from pipeline.ingestion import news_watch
    cfg = load_settings()
    budget.set_job("news-watch", cfg=cfg)
    week = breaking.run(cfg, news_watch.load(), budget.anthropic_client(max_retries=2),
                        canary=lambda: budget.canary(cfg))
    twin = breaking_ar.twin_week(week) if week else ""
    print(f"BREAKING={week or ''}")
    print(f"BREAKING_AR={twin if twin and (ROOT / 'reviewed' / twin / 'breaking.yaml').exists() else ''}")
    if breaking.SPEND_ERRORS:
        (ROOT / "breaking_error.txt").write_text("\n".join(breaking.SPEND_ERRORS) + "\n", encoding="utf-8")
