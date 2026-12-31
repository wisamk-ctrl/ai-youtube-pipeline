"""Put an approved note (an update or a correction) at the top of a published episode's description, both editions
(founder 2026-12-31: DIFC changed its data rules nine days before the episode that explains them went out).

    python scripts/youtube_description_note.py <week>          → shows what would change (nothing is written)
    python scripts/youtube_description_note.py <week> apply    → updates the descriptions

<week> is either edition's folder. Each edition's approved words are in reviewed/<week>/description_note.txt; both must
be there. The video ids come from data/releases.json (the public one, never a replaced upload). A translated
description (`localizations`) gets the note in its own language; one in a third language is left as it is, and named.
Only the note is added: the title, the rest of the description and the tags stay. Running it twice changes nothing.
Every video is checked before the first one is written. A comment cannot be pinned through the API: that is by hand."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
LIMIT = 4900
NOTE_FILE = "description_note.txt"


def with_note(description: str, note: str) -> str:
    """The description with the note on top. Unchanged when the note is there already; an error when another version
    of the same note (same opening words, up to the first colon) is there, so two versions never stand together."""
    note = note.strip()
    if note in description:
        return description
    head = note.split(":", 1)[0] + ":"
    if head in description:
        raise ValueError(f"another version of this note is already there («{head}»): take it out in YouTube Studio first")
    new = f"{note}\n\n{description.lstrip()}".rstrip()
    if len(new) > LIMIT:
        raise ValueError(f"the description would be {len(new)} characters, over the limit of {LIMIT}")
    return new


def editions(week: str, root: Path = ROOT) -> list[tuple[str, str, str]]:
    """(language, video id, note) for the English and the Arabic edition."""
    base = week.removesuffix("-en")
    releases = json.loads((root / "data" / "releases.json").read_text(encoding="utf-8"))
    out = []
    for lang, name in (("en", f"{base}-en"), ("ar", base)):
        path = root / "reviewed" / name / NOTE_FILE
        note = path.read_text(encoding="utf-8").strip() if path.is_file() else ""
        if not note:
            raise ValueError(f"no note in reviewed/{name}/{NOTE_FILE}")
        ids = [r["video_id"] for r in releases if r["week"] == name and r["status"] == "public"]
        if len(ids) != 1:
            raise ValueError(f"{name}: {len(ids)} public videos in data/releases.json, expected one")
        out.append((lang, ids[0], note))
    return out


def plan(item: dict[str, Any], notes: dict[str, str], lang: str) -> tuple[dict[str, Any], str, list[str]]:
    """(update body, its parts, languages left alone) for one video; an empty body when nothing changes."""
    sn, loc = item["snippet"], item.get("localizations") or {}
    new = with_note(sn.get("description", ""), notes[lang])
    new_loc, skipped = {}, []
    for code, text in loc.items():
        note = notes.get(code.split("-")[0].lower())
        if note is None:
            skipped.append(code)
        new_loc[code] = {**text, "description": with_note(text.get("description", ""), note)} if note else text
    body: dict[str, Any] = {}
    if new != sn.get("description", ""):
        body["snippet"] = {**sn, "description": new}
    if new_loc != loc:
        body["localizations"] = new_loc
    parts = ",".join(body)
    return ({"id": item["id"], **body} if body else {}), parts, skipped


def main(week: str, apply: bool) -> int:
    from pipeline.google_auth import client
    yt = client("youtube")
    try:
        rows = editions(week)
        notes = {lang: note for lang, _, note in rows}
        todo = []
        for lang, vid, _ in rows:
            items = yt.videos().list(part="snippet,localizations", id=vid).execute().get("items") or []
            if not items:
                raise ValueError(f"{vid}: not found on YouTube")
            body, parts, skipped = plan(items[0], notes, lang)
            old = items[0]["snippet"].get("description", "")
            print(f"{lang} {vid} | {items[0]['snippet'].get('title')}")
            if skipped:
                print(f"  no note in these languages, left as they are: {', '.join(skipped)}")
            if not body:
                print("  = nothing to change")
                continue
            new = body.get("snippet", {}).get("description", old)
            print(f"  → {parts}: description {len(old)} → {len(new)} characters. It would start:\n")
            print("\n".join("    " + r for r in new[:len(notes[lang]) + 200].split("\n")) + "\n")
            todo.append((vid, body, parts))
    except ValueError as e:
        sys.exit(f"? {e}. Nothing was changed.")
    for vid, body, parts in todo if apply else []:
        yt.videos().update(part=parts, body=body).execute()
        print(f"✏️ {vid} updated")
    if todo and not apply:
        print("Preview only: nothing was changed.")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "apply"]
    if len(args) != 1:
        sys.exit(__doc__)
    sys.exit(main(args[0], "apply" in sys.argv[1:]))
