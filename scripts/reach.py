"""Record the weekly browser read of reach on TikTok, Instagram, Facebook and LinkedIn.

    python scripts/reach.py <reading.json> [--date YYYY-MM-DD]

`reading.json` holds what the pages printed, as text:
    {"tiktok":    [{"id": "<video id>", "value": "1.2K", "title": "..."}],
     "instagram": [{"id": "<reel shortcode>", "value": "22"}],
     "facebook":  [{"id": "<reel id>", "value": "16"}],
     "linkedin":  [{"value": "74", "context": "<the post's text just before '74 impressions'>"}]}

Writes data/reach.json, data/dashboard/reach.csv and data/dashboard/reach_history.csv, prints the totals, and
exits 1 naming any platform that gave no numbers (its last numbers are kept).
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.publish import reach  # noqa: E402

STORE = ROOT / "data" / "reach.json"
QUEUE = ROOT / "data" / "social_queue.json"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("reading")
    ap.add_argument("--date", default=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    a = ap.parse_args()
    read = json.loads(Path(a.reading).read_text(encoding="utf-8"))
    queue = json.loads(QUEUE.read_text(encoding="utf-8")) if QUEUE.exists() else []
    queue = queue if isinstance(queue, list) else queue.get("queue", [])
    store = json.loads(STORE.read_text(encoding="utf-8")) if STORE.exists() else {}
    store = reach.record(store, read, queue, a.date)
    STORE.write_text(json.dumps(store, indent=1, ensure_ascii=False), encoding="utf-8")
    reach.write_files(ROOT / "data" / "dashboard", store)
    for t in store["history"][-1]["totals"]:
        print(f"{t['platform']}: {t['total']} {t['metric']} over {t['posts']} posts, median {t['median']}, "
              f"best {t['best']}, {t['at_100_plus']} at 100+")
    gone = reach.missing(read)
    if gone:
        print(f"NO NUMBERS from: {', '.join(gone)} (signed out or the page changed); last numbers kept",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
