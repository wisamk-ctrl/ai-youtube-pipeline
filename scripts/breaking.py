"""Draft a breaking-news Short from what the news watch flagged (pipeline/breaking.py), and its Arabic twin
(pipeline/breaking_ar.py, founder 2026-12-06).

Prints the new folder names (reviewed/<name>/) on the last lines: BREAKING=<English> and BREAKING_AR=<Arabic twin>,
either empty. Needs ANTHROPIC_API_KEY."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    import anthropic
    from pipeline import breaking, breaking_ar
    from pipeline.config import load_settings
    from pipeline.ingestion import news_watch
    week = breaking.run(load_settings(), news_watch.load(), anthropic.Anthropic())
    twin = breaking_ar.twin_week(week) if week else ""
    print(f"BREAKING={week or ''}")
    print(f"BREAKING_AR={twin if twin and (ROOT / 'reviewed' / twin / 'breaking.yaml').exists() else ''}")
