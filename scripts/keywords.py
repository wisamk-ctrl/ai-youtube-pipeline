"""The episode's keyword list (pipeline/publish/keywords.py), posted on the week's Review issue.

    python scripts/keywords.py <week> [--dir <folder>] [--dry-run]

    python scripts/keywords.py --terms "phrase one; phrase two"   any phrases: term | score | suggestions

`--dir`: the week's folder with plan.json (default reviewed/<week>, else output/<week>): the weekly run passes
output/<week> right after the script is written (founder 2026-12-07: on every new episode).
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.publish import keywords, search_volume  # noqa: E402


def terms_mode(terms: list[str], cfg: dict) -> None:
    """Any phrases, not an episode: each with every suggestion YouTube gives (to learn how people word a search)."""
    regions = (cfg.get("keywords") or {}).get("regions") or ["AE", "SA"]
    for t in terms:
        per = {g: keywords.suggest(t, keywords.language(t), g) for g in regions}
        low = t.lower()
        n = sum(1 for v in per.values() for x in v if x.lower() == low or x.lower().startswith(low + " "))
        alls = list(dict.fromkeys(x for v in per.values() for x in v))
        print(f"{t} | {n} | {'; '.join(alls[:8]) if alls else 'NO ANSWER'}")
    volumes = search_volume.lookup(terms, regions, cfg.get("keywords") or {})
    print("\n".join(search_volume.lines(terms, volumes, "", regions)))


def main() -> None:
    if sys.argv[1] == "--terms":
        cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
        terms_mode([t.strip() for t in " ".join(sys.argv[2:]).split(";") if t.strip()], cfg)
        return
    week = sys.argv[1]
    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    if "--dir" in sys.argv:
        folder = Path(sys.argv[sys.argv.index("--dir") + 1])
    else:
        folder = next((d for d in (ROOT / "reviewed" / week, ROOT / "output" / week) if (d / "plan.json").exists()),
                      ROOT / "reviewed" / week)
    _, text = keywords.run(folder, cfg)
    print(text)
    if "--dry-run" not in sys.argv:
        subprocess.run([sys.executable, str(ROOT / "scripts" / "review_issue.py"), "note", week, text], check=False)


if __name__ == "__main__":
    main()
