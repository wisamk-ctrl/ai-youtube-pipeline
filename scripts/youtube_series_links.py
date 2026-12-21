"""Put the current series lines on a series episode that is already uploaded (founder 2026-12-21: the presenter says
"the links are below", so the description lists each earlier episode with its link, and the weekly link).

    python scripts/youtube_series_links.py <video id> <week>          → shows the series lines before and after
    python scripts/youtube_series_links.py <video id> <week> apply    → updates the description

Only the series paragraph of the video's own description changes: the lines the description builder writes
(publish/description.py `series_lines`). It is found by its first line ("This video is … the series" /
«هذا الفيديو … سلسلة») and replaced whole; a description without one gets it after its first paragraph. The title,
the rest of the description and the translations stay as they are."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
LIMIT = 4900


def _starts_block(line: str) -> bool:
    return (line.startswith("This video is ") and " series " in line) or (line.startswith("هذا الفيديو ") and "سلسلة" in line)


def with_series_block(description: str, lines: list[str]) -> str:
    """The description with its series paragraph replaced by `lines` (added after the first paragraph when absent)."""
    rows = description.rstrip("\n").split("\n")
    at = next((i for i, r in enumerate(rows) if _starts_block(r)), None)
    if at is None:
        parts = description.strip().split("\n\n", 1)
        return parts[0] + "\n\n" + "\n".join(lines) + ("\n\n" + parts[1] if len(parts) > 1 else "")
    end = at
    while end + 1 < len(rows) and rows[end + 1].strip():
        end += 1
    return "\n".join(rows[:at] + lines + rows[end + 1:])


def week_lines(week: str, root: Path = ROOT) -> list[str]:
    import yaml
    from pipeline.publish.description import series_lines
    cfg = yaml.safe_load((root / "config" / "settings.yaml").read_text(encoding="utf-8"))
    meta = yaml.safe_load((root / "reviewed" / week / "meta.yaml").read_text(encoding="utf-8")) or {}
    return series_lines(meta, cfg, "en" if week.endswith("-en") else "ar")


def main(video_id: str, week: str, apply: bool) -> int:
    from pipeline.google_auth import client
    lines = week_lines(week)
    if not lines:
        sys.exit(f"{week} is not a series episode (no series_badge in its meta.yaml)")
    yt = client("youtube")
    items = yt.videos().list(part="snippet", id=video_id).execute().get("items") or []
    if not items:
        sys.exit(f"? {video_id}: not found")
    snippet = items[0]["snippet"]
    old = snippet.get("description", "")
    new = with_series_block(old, lines)
    rows = old.split("\n")
    at = next((i for i, r in enumerate(rows) if _starts_block(r)), None)
    print(f"{video_id} | {snippet.get('title')}\n  before:")
    for r in (rows[at:at + 6] if at is not None else ["(no series paragraph)"]):
        if not r.strip():
            break
        print("    " + r)
    print("  after:")
    for r in lines:
        print("    " + r)
    if new == old:
        print("= nothing to change")
        return 0
    if len(new) > LIMIT:
        sys.exit(f"the description would be {len(new)} characters, over YouTube's limit")
    if apply:
        yt.videos().update(part="snippet", body={"id": video_id, "snippet": {**snippet, "description": new}}).execute()
        print("✏️ updated")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "apply"]
    if len(args) != 2:
        sys.exit(__doc__)
    sys.exit(main(args[0], args[1], "apply" in sys.argv[1:]))
