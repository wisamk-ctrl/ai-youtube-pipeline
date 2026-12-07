"""Open the week's "Community poll" issue (pipeline/publish/community.py). `--dry-run` prints it instead."""
from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.publish import community  # noqa: E402


def main() -> None:
    now = datetime.now(timezone.utc)
    day = now.strftime("%Y-%m-%d")
    body = community.kit(community.candidates(now), day)
    if "--dry-run" in sys.argv:
        print(body)
        return
    subprocess.run(["gh", "issue", "create", "--repo", os.environ["GITHUB_REPOSITORY"],
                    "--title", f"Community poll: {day}", "--body", body], check=True)


if __name__ == "__main__":
    main()
