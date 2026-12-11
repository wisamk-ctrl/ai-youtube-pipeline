"""Does the hourly posting run have anything to do? Prints `run=true` or `run=false` for $GITHUB_OUTPUT.
Standard library only: it runs before Python's packages are installed (.github/workflows/social.yml)."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.publish.pending import anything_to_do  # noqa: E402

if __name__ == "__main__":
    q = ROOT / "data" / "social_queue.json"
    queue = json.loads(q.read_text(encoding="utf-8")) if q.exists() else []
    print(f"run={'true' if anything_to_do(queue, datetime.now(timezone.utc)) else 'false'}")
