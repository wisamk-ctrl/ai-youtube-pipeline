"""The Claude session's side of the face orders (docs/FACE_ORDERS.md, pipeline/video/face_orders.py).

  python scripts/face_orders.py claim <week> <credits>      after the founder's yes: the clips to make now, as JSON
  python scripts/face_orders.py made <week> <key> <video id>
  python scripts/face_orders.py failed <week> <key> <reason>
"""
import json
import logging
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import yaml

from pipeline.video import face_orders as fo

ROOT = Path(__file__).resolve().parents[1]


def main(args: list[str]) -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stderr)
    if len(args) == 3 and args[0] == "claim" and args[2].isdigit():
        h = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))["video"]["heygen"]
        image = f"https://raw.githubusercontent.com/{fo.repo()}/main/{str(h['face_image']).lstrip('/')}"
        print(json.dumps(fo.claim(args[1], int(args[2]), image), ensure_ascii=False, indent=1))
    elif len(args) == 4 and args[0] == "made" and re.fullmatch(r"[0-9a-f]{32}", args[3]):
        fo.report(args[1], args[2], {"video_id": args[3]})
        print("recorded")
    elif len(args) == 4 and args[0] == "failed":
        fo.report(args[1], args[2], {"failed": args[3][:200]})
        print("recorded")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
