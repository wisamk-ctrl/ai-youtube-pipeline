"""List the HeyGen avatars and voices the API key can use, so the IDs can be chosen
without pasting the key anywhere. Writes heygen_assets.json and prints a markdown report
(custom avatars and talking photos first, Arabic voices first). Never prints the key."""

from __future__ import annotations

import json
import os
import re
import sys

import requests

BASE = "https://api.heygen.com"


def get_all(session: requests.Session, path: str, **params: str | int) -> list[dict]:
    """Every item of a v3 list (cursor pages: has_more + next_token)."""
    items: list[dict] = []
    while True:
        r = session.get(f"{BASE}{path}", params=params, timeout=60)
        if r.status_code != 200:
            sys.exit(f"{path} → HTTP {r.status_code}: {r.text[:300]}")
        body = r.json()
        items += body.get("data") or []
        if not body.get("has_more") or not body.get("next_token"):
            return items
        params["token"] = body["next_token"]


def main() -> None:
    key = os.environ.get("HEYGEN_API_KEY", "")
    if not key:
        sys.exit("HEYGEN_API_KEY is not set")
    s = requests.Session()
    s.headers.update({"X-Api-Key": key, "Accept": "application/json"})
    groups = get_all(s, "/v3/avatars", ownership="private", limit=50)
    looks = get_all(s, "/v3/avatars/looks", ownership="private", limit=50)
    public = get_all(s, "/v3/avatars/looks", ownership="public", limit=50)
    own_voices = get_all(s, "/v3/models/audio/voices", type="private", limit=100)
    voices = own_voices + get_all(s, "/v3/models/audio/voices", type="public", limit=50)
    json.dump({"avatar_groups": groups, "looks": looks, "public_looks": public, "voices": voices},
              open("heygen_assets.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    custom = [a for a in looks if a.get("avatar_type") != "photo_avatar"]
    photos = [a for a in looks if a.get("avatar_type") == "photo_avatar"]
    arabic = [v for v in voices if (v.get("language") or "").lower().startswith("ar")]   # "ar", "ar-JO" or "Arabic"
    other = [v for v in voices if v not in arabic]

    # Your own uploads, and anything whose name matches HEYGEN_MATCH (default: the presenter's names).
    pat = re.compile(os.environ.get("HEYGEN_MATCH") or r"wiss?am|وسام|kishek|\bsam\b", re.I)
    mine = ["### Yours (uploaded to this account)\n", f"Avatar groups you own: {len(groups)}"]
    for g in groups:
        mine.append(f"- group `{g.get('id')}` · {g.get('name')} · {g.get('looks_count')} look(s)")
        mine += [f"  - look `{a.get('id')}` · {a.get('name')} · {a.get('avatar_type')} · engines "
                 f"{', '.join(a.get('supported_api_engines') or []) or '?'} · default voice `{a.get('default_voice_id')}`"
                 for a in looks if a.get("group_id") == g.get("id")]
    mine.append(f"\nVoices you own: {len(own_voices)}")
    mine += [f"- voice `{v.get('voice_id')}` · {v.get('name')} · {v.get('language')} · {v.get('mode')}" for v in own_voices]
    named = [("look", a.get("id"), a.get("name")) for a in looks if pat.search(a.get("name") or "")]
    named += [("voice", v.get("voice_id"), f"{v.get('name')} · {v.get('language')}") for v in voices if pat.search(v.get("name") or "")]
    mine.append("\nNamed like you:" if named else "\nNothing named like you.")
    mine += [f"- {k} `{i}` · {n}" for k, i, n in named]
    unlabeled = [v for v in voices if not v.get("language")]
    if unlabeled:
        mine.append(f"\nVoices with no language set ({len(unlabeled)}; a fresh clone often looks like this):")
        mine += [f"- voice `{v.get('voice_id')}` · {v.get('name')}" for v in unlabeled[:30]]

    out = ["\n".join(mine) + "\n", f"## HeyGen assets\n\n{len(custom) + len(public)} avatars · {len(photos)} talking photos · {len(voices)} voices "
           f"({len(arabic)} Arabic). Full list in the `heygen-assets` artifact.\n"]
    out.append("### Your avatars (custom / instant)\n")
    out.append("| avatar_id | name | gender |\n|---|---|---|")
    out += [f"| `{a.get('id')}` | {a.get('name')} | {a.get('gender')} |" for a in custom] or ["| — | none | |"]
    out.append(f"\n### Your talking photos (use `avatar_type: talking_photo`; first 40 of {len(photos)}, rest in the artifact)\n")
    out.append("| talking_photo_id | name |\n|---|---|")
    out += [f"| `{p.get('id')}` | {p.get('name')} |" for p in photos[:40]] or ["| — | none | |"]
    out.append(f"\n### Public avatars (first 40 of {len(public)})\n")
    out.append("| avatar_id | name | gender |\n|---|---|---|")
    out += [f"| `{a.get('id')}` | {a.get('name')} | {a.get('gender')} |" for a in public[:40]]
    out.append("\n### Arabic voices\n")
    out.append("| voice_id | name | gender | language | preview |\n|---|---|---|---|---|")
    out += [f"| `{v.get('voice_id')}` | {v.get('name')} | {v.get('gender')} | {v.get('language')} | "
            f"{('[listen](' + v['preview_audio_url'] + ')') if v.get('preview_audio_url') else ''} |" for v in arabic] or ["| — | none | | | |"]
    out.append(f"\n<details><summary>Other voices ({len(other)})</summary>\n\n| voice_id | name | language |\n|---|---|---|")
    out += [f"| `{v.get('voice_id')}` | {v.get('name')} | {v.get('language')} |" for v in other[:150]]
    out.append("</details>")
    report = "\n".join(out)
    open("heygen_assets.md", "w", encoding="utf-8").write(report)
    print(report[:4000])


if __name__ == "__main__":
    main()
