"""Why a stock search found nothing: what the provider returned for each search, and which rule dropped each clip.

    python scripts/stock_diag.py "Dubai skyline at dusk|retail staff using a tablet in a shop"
    python scripts/stock_diag.py --weeks 2026-s2e02-uae-ai-whos-who-en 2026-s2e03-saudi-ai-buildout-en

The second form scans whole scripts before a render: which stock shots would end as a filler.

Reads only (the provider's search API; nothing is downloaded, nothing is written). The verdict for every clip comes
from pipeline.post.visual_assets.relevance itself; this script only names the rule that made it say no.
2026-12-12: in the W50 draft 15 of 59 stock searches found nothing, and the one-frame visual check reported a
different handful each run.
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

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


def scan(weeks: list[str], search, pause: float = 0.7, say=print) -> dict[str, dict]:
    """Before a render (founder 2026-12-17: 73 of about 210 shots in the first S2 ep 6 draft were a plain backdrop):
    for each week's script, which stock shots take a library clip, which searches find a usable clip, and which
    end with nothing and would render as a filler. One search per distinct query; `used` clips are not counted, so
    a search with one or two usable clips may still run dry."""
    import time

    from pipeline.script_format import extract_shots
    lib = va.library_clips()
    answers: dict[str, int] = {}
    out: dict[str, dict] = {}
    for week in weeks:
        f = ROOT / "reviewed" / week / "script.md"
        if not f.exists():
            say(f"## {week}: no reviewed script")
            continue
        shots = [m.payload for m in extract_shots(f.read_text(encoding="utf-8")) if m.kind == "stock" and m.payload]
        library, found, thin, nothing = 0, 0, [], []
        for q in shots:
            if va.library_pick(q, lib):
                library += 1
                continue
            if q not in answers:
                try:
                    answers[q] = sum(1 for v in search(q) if not v.get("tags") or va.relevance(q, v["tags"]) is not None)
                except Exception as exc:  # noqa: BLE001 — one failed search is reported, the scan goes on
                    say(f"   search failed for {q!r}: {str(exc)[:120]}")
                    answers[q] = -1
                time.sleep(pause)
            n = answers[q]
            if n <= 0:
                nothing.append(q)
            else:
                found += 1
                if n <= 2:
                    thin.append(q)
        out[week] = {"stock_shots": len(shots), "library": library, "found": found, "thin": thin, "nothing": nothing}
        say(f"## {week}: {len(shots)} stock shots: {library} library, {found} found ({len(thin)} with 1-2 clips), "
            f"{len(nothing)} NOTHING")
        for q in dict.fromkeys(nothing):
            say(f"   NOTHING x{nothing.count(q)}: {q}")
    total = sum(len(w["nothing"]) for w in out.values())
    say(f"\n== {total} stock shots across {len(out)} scripts would render as a filler")
    return out


def main(argv: list[str]) -> int:
    if argv and argv[0] == "--weeks":
        found = va.stock_search(load_settings())
        if not found:
            print("No stock provider key in the environment (PIXABAY_API_KEY).")
            return 1
        weeks = [w.strip() for w in " ".join(argv[1:]).replace(",", " ").split() if w.strip()]
        print(f"Provider: {found[0]}. {len(weeks)} scripts.\n")
        scan(weeks, found[1])
        return 0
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
