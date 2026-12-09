"""The visual check's one-line result for the review issue and the auto-post decision.

    python scripts/visual_check.py line output/<week>     ✅ … only when every shot was looked at and none flagged
    python scripts/visual_check.py gate output/<week>     exit 1 when the gate (post.visual_gate) holds the preview
    python scripts/visual_check.py recheck <folder> <video> <en|ar>
                                                          look at a render that already exists (the folder holds
                                                          shots.json or shotlist.md, subtitles.srt, timeline.json)
"""

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import budget  # noqa: E402
from pipeline.post import visual_check  # noqa: E402


def line(out: Path) -> str:
    f = out / "visual_check.json"
    if not f.exists():
        return visual_check.one_line({"ran": False, "why": "this render has no visual_check.json"})
    return visual_check.one_line(json.loads(f.read_text(encoding="utf-8")))


if __name__ == "__main__":
    what, out = sys.argv[1], Path(sys.argv[2])
    if what == "line":
        print(line(out))
    elif what == "gate":
        cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8")) or {}
        ok, msg = visual_check.gate(out, ROOT, str(cfg.get("post", {}).get("visual_gate", "warn")))
        print(msg)
        sys.exit(0 if ok else 1)
    elif what == "recheck":
        import os

        from pipeline import usage
        cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8")) or {}
        client = None
        if os.environ.get("ANTHROPIC_API_KEY"):
            import anthropic
            client = budget.anthropic_client(max_retries=4)
        res = visual_check.recheck(out, Path(sys.argv[3]), cfg, client, sys.argv[4] if len(sys.argv) > 4 else "en")
        print((out / "visual_check.md").read_text(encoding="utf-8"))
        print(f"finder doubted {res.get('doubted', 0)} shot(s); {len(res['flags'])} stood after the second look")
        cost = usage.summary(cfg.get("pricing"))
        for step, st in cost["steps"].items():
            print(f"{step}: {st['calls']} calls, {st['input']:,} in / {st['output']:,} out, ${st['cost_usd']}")
        print(f"cost of this check: ${cost['cost_usd']}")
    else:
        sys.exit(__doc__)
