"""Three-way merge of the JSON data files two jobs save to main at once (git merge driver `jsonq`).

2026-12-13 (run 49081565147): the publish run queued W50-en in data/releases.json while the release job had rewritten
the queue on main. Both sides edit one JSON array, so git saw a conflict on every pull, scripts/push_main.sh gave up
after three tries and the uploaded episode was never queued to go public. This merges entry by entry instead:
list items by `video_id` (whole item otherwise), objects by key. A side that left an entry as it was takes the other
side's version, removal included. When both changed one entry, a released one (status not "waiting") wins, else the
incoming commit's (in `git pull --rebase` that is this run's own change).

Registered by scripts/push_main.sh; .gitattributes names the files.
    python3 scripts/json_merge.py <base> <current> <other>    (git's %O %A %B; the result is written to <current>)
Exits 1 on anything it cannot read, so git reports the conflict as before."""
from __future__ import annotations

import json
import sys

_GONE = object()


def _key(item):
    if isinstance(item, dict) and "video_id" in item:
        return ("video_id", item["video_id"])
    return ("item", json.dumps(item, sort_keys=True))


def _pick(b, c, o):
    if c == b:
        return o
    if o == b or o == c:
        return c
    if c is _GONE or o is _GONE:          # changed on one side, removed on the other: keep the change
        return o if c is _GONE else c
    waiting = lambda v: isinstance(v, dict) and v.get("status") in ("waiting", "approved")  # noqa: E731
    # "approved" (data/facebook.json, 2026-12-25): a late approval must not turn a post that went out back into a queued one
    if waiting(o) and not waiting(c):
        return c
    return o


def merge(base, current, other):
    if isinstance(current, dict) and isinstance(other, dict):
        base = base if isinstance(base, dict) else {}
        out = {}
        for k in [*current, *(k for k in other if k not in current)]:
            v = _pick(base.get(k, _GONE), current.get(k, _GONE), other.get(k, _GONE))
            if v is not _GONE:
                out[k] = v
        return out
    if isinstance(current, list) and isinstance(other, list):
        base = base if isinstance(base, list) else []
        b, c, o = ({_key(x): x for x in seq} for seq in (base, current, other))
        out = []
        for k in [*c, *(k for k in o if k not in c)]:
            v = _pick(b.get(k, _GONE), c.get(k, _GONE), o.get(k, _GONE))
            if v is not _GONE:
                out.append(v)
        return out
    raise ValueError("both sides must be JSON arrays or both objects")


def main(argv: list[str]) -> int:
    try:
        base, cur, oth = (json.loads(open(p, encoding="utf-8").read() or "null") for p in argv[1:4])
        result = merge(base, cur, oth)
    except Exception as e:  # noqa: BLE001 - any failure leaves the conflict to git
        print(f"json_merge: {e}", file=sys.stderr)
        return 1
    with open(argv[2], "w", encoding="utf-8") as f:
        f.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
