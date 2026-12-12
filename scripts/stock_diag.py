"""Why a stock search found nothing: what the provider returned for each search, and which rule dropped each clip.

    python scripts/stock_diag.py "Dubai skyline at dusk|retail staff using a tablet in a shop"

Reads only (the provider's search API; nothing is downloaded, nothing is written). The verdict for every clip comes
from pipeline.post.visual_assets.relevance itself; this script only names the rule that made it say no.
2026-12-12: in the W50 draft 15 of 59 stock searches found nothing, and the one-frame visual check reported a
different handful each run.
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.config import load_settings  # noqa: E402
from pipeline.post import visual_assets as va  # noqa: E402


def reasons(query: str, tags: str) -> list[tuple[str, str]]:
    """[(rule, word)] for every rule that rejects these tags for this search; [] when the clip is accepted."""
    q, t = va._words(query), va._words(tags)
    out = [("off-topic", w) for w in sorted((t & va.OFF_TOPIC) - q - va.asked_for(q))]
    out += [("figures", w) for w in sorted(t & va.NO_FIGURES)]
    out += [("never", w) for w in sorted(t & va.NEVER)]
    out += [("country", w) for w in sorted((t & va.COUNTRIES) - q)]
    if q & va.GULF_PLACES and not (q & va.GULF_PLACES) & t:
        out.append(("gulf-place", "no tag for " + "/".join(sorted(q & va.GULF_PLACES))))
    if not out and va.relevance(query, tags) is None:
        qs, ts = {va._stem(w) for w in q}, {va._stem(w) for w in t}
        out.append(("too-few-shared-words", f"{len(qs & ts)} shared"))
    return out


def main(argv: list[str]) -> int:
    queries = [q.strip() for q in " ".join(argv).split("|") if q.strip()]
    if not queries:
        print(__doc__)
        return 2
    found = va.stock_search(load_settings())
    if not found:
        print("No stock provider key in the environment (PIXABAY_API_KEY).")
        return 1
    name, search = found
    words: Counter[tuple[str, str]] = Counter()
    rules: Counter[str] = Counter()
    empty = 0
    print(f"Provider: {name}. {len(queries)} searches.\n")
    for q in queries:
        hits = search(q)
        kept = 0
        lines = []
        for v in hits:
            tags = v.get("tags") or ""
            why = reasons(q, tags) if tags else []
            if (va.relevance(q, tags) is None) != bool(why) and tags:    # the explanation must agree with the real rule
                why = why or [("unexplained", "?")]
            kept += not why
            for rule, w in why:
                words[(rule, w)] += 1
            for rule in {r for r, _ in why}:
                rules[rule] += 1
            kind = "anim" if v.get("animation") else "film"
            verdict = "KEPT" if not why else "drop: " + ", ".join(f"{r}={w}" for r, w in why)
            lines.append(f"    {v.get('id', '?'):18} {kind} {int(v.get('duration') or 0):3d}s  [{tags[:70]}]  {verdict}")
        empty += kept == 0
        print(f"@@ {q!r}: {len(hits)} returned, {kept} pass the rules" + ("   <-- NOTHING USABLE" if kept == 0 else ""))
        print("\n".join(lines))
    print(f"\n== {empty} of {len(queries)} searches end with nothing usable")
    print("== Clips dropped, by rule (a clip can break several): " + ", ".join(f"{r} {n}" for r, n in rules.most_common()))
    print("== Words that dropped clips, most frequent first:")
    for (rule, w), n in words.most_common(40):
        print(f"   {n:4d}  {rule:10} {w}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
