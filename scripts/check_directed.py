"""Check a hand-directed explainer script before it is committed to reviewed/<week>/script.md.

    python scripts/check_directed.py <week> <directed.md>

The original is the committed reviewed/<week>/script.md. Runs the director's own acceptance
checks (spoken words unchanged, known source ids, chart ids, English on screen), the stock NEVER
words, and the visual-standard shot list, so a hand-directed script meets the same bar as one the
director pass made.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.explainer_episode import load_items  # noqa: E402
from pipeline.post.charts import load_charts  # noqa: E402
from pipeline.post.visual_assets import NEVER  # noqa: E402
from pipeline.script_format import extract_shots, is_directed  # noqa: E402
from pipeline.language import week_language  # noqa: E402
from pipeline.scripting.director import check, wrong_language  # noqa: E402


def main(week: str, directed_path: str) -> int:
    rev = ROOT / "reviewed" / week
    original = (rev / "script.md").read_text(encoding="utf-8")
    directed = Path(directed_path).read_text(encoding="utf-8")
    items = load_items(rev) if (rev / "items.json").exists() else []
    charts = load_charts(rev / "charts.yaml") if (rev / "charts.yaml").exists() else {}
    problems = check(original, directed, items, charts)
    problems += wrong_language(directed, {"language": week_language(week)})   # an Arabic folder shows Arabic cards
    shots = extract_shots(directed)
    for s in shots:
        if s.kind == "stock":
            bad = {w for w in s.payload.lower().replace(",", " ").split() if w in NEVER}
            if bad:
                problems.append(f"stock «{s.payload}» uses a NEVER word: {', '.join(sorted(bad))}")
    stock = [s.payload for s in shots if s.kind == "stock"]
    dupes = sorted({q for q in stock if stock.count(q) > 1})
    if not is_directed(directed):
        problems.append("not dense enough to count as directed (is_directed is false)")
    kinds: dict[str, int] = {}
    for s in shots:
        kinds[s.kind] = kinds.get(s.kind, 0) + 1
    print(f"{week}: {len(shots)} shots {kinds}; {len(set(stock))} distinct stock searches")
    if dupes:
        print("  repeated stock searches (fine if intended):", "; ".join(dupes[:8]))
    for p in problems:
        print("  PROBLEM:", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
