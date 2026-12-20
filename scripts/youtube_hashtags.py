"""Put a week's hashtags on a video that is already uploaded (founder 2026-12-19: W51's hashtags were chosen after
the upload).

    python scripts/youtube_hashtags.py <video id> <week>          → shows the hashtag line before and after
    python scripts/youtube_hashtags.py <video id> <week> apply    → updates the description

Only the hashtag line of the video's own description changes: the last line made of hashtags alone, which the
description builder writes (publish/description.py). The title, the rest of the description, the translations and
everything else stay as they are. The tags come from reviewed/<week>/meta.yaml `hashtags`, cut to `hashtag_limit`."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _is_tag_line(line: str) -> bool:
    words = line.split()
    return bool(words) and all(w.startswith("#") and len(w) > 1 for w in words)


def with_hashtags(description: str, tags: list[str]) -> str:
    """The description with its hashtag line replaced by `tags`; added as a last line when it has none."""
    lines = description.rstrip("\n").split("\n")
    new = " ".join(tags)
    for i in range(len(lines) - 1, -1, -1):
        if _is_tag_line(lines[i]):
            lines[i] = new
            return "\n".join(lines)
    return "\n".join([*lines, "", new])


def week_tags(week: str, root: Path = ROOT) -> list[str]:
    import yaml
    meta = yaml.safe_load((root / "reviewed" / week / "meta.yaml").read_text(encoding="utf-8")) or {}
    tags = [str(t) for t in meta.get("hashtags") or []]
    return tags[: int(meta.get("hashtag_limit") or len(tags))]


def main(video_id: str, week: str, apply: bool) -> int:
    from pipeline.google_auth import client
    tags = week_tags(week)
    if not tags:
        sys.exit(f"reviewed/{week}/meta.yaml has no hashtags")
    yt = client("youtube")
    items = yt.videos().list(part="snippet", id=video_id).execute().get("items") or []
    if not items:
        sys.exit(f"? {video_id}: not found")
    snippet = items[0]["snippet"]
    old = snippet.get("description", "")
    new = with_hashtags(old, tags)
    before = next((ln for ln in reversed(old.split("\n")) if _is_tag_line(ln)), "(none)")
    print(f"{video_id} | {snippet.get('title')}\n  before: {before}\n  after:  {' '.join(tags)}")
    if new == old:
        print("= nothing to change")
        return 0
    if apply:
        body = {"id": video_id, "snippet": {**snippet, "description": new}}
        yt.videos().update(part="snippet", body=body).execute()
        print("✏️ updated")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "apply"]
    if len(args) != 2:
        sys.exit(__doc__)
    sys.exit(main(args[0], args[1], "apply" in sys.argv[1:]))
