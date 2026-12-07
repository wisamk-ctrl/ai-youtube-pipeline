"""The episode's keyword list (pipeline/publish/keywords.py), posted on the week's Review issue.

    python scripts/keywords.py <week> [--dry-run]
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
    _, text = keywords.run(ROOT / "reviewed" / week, cfg)
    print(text)
    if "--dry-run" not in sys.argv:
        subprocess.run([sys.executable, str(ROOT / "scripts" / "review_issue.py"), "note", week, text], check=False)


if __name__ == "__main__":
    main()
