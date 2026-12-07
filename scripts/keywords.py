"""The episode's keyword list (pipeline/publish/keywords.py), posted on the week's Review issue.

    python scripts/keywords.py <week> [--dir <folder>] [--dry-run]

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

from pipeline.publish import keywords  # noqa: E402


def main() -> None:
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
