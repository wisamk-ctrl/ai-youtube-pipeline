"""Blind script test between Claude models (founder 2026-12-23): the same stories, plan and prompts, written once by
each arm. Nothing is saved to an episode; the drafts are printed for the founder to judge without the names.

    python scripts/model_test.py 2026-W51 2026-W48 --arms claude-opus-5-5:high,claude-opus-5-6:medium,claude-opus-5-6:high

One plan per week (written by the first arm) is shared, so only the writer differs. Each draft is then scored by the
same critic (settings scripting.critic.model, one sample) and by the code checks. One draft an arm and week: a
direction, not a measurement. Output: one `@@RESULT` line of JSON a draft (gzip + base64), then a table.
"""
from __future__ import annotations

import argparse
import base64
import copy
import gzip
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import budget, usage  # noqa: E402
from pipeline.config import load_settings  # noqa: E402
from pipeline.ranking import rank  # noqa: E402
from pipeline.script_format import count_spoken_words, lint_opening, lint_voice  # noqa: E402
from pipeline.scripting import critic as critic_mod  # noqa: E402
from pipeline.scripting.script_engine import ScriptEngine  # noqa: E402


def arms(text: str) -> list[tuple[str, str]]:
    out = [tuple(a.strip().split(":")) for a in text.split(",") if a.strip()]
    if any(len(a) != 2 for a in out):
        raise SystemExit("--arms takes model:effort, comma separated")
    return out


def engine(cfg: dict, model: str, effort: str) -> ScriptEngine:
    c = copy.deepcopy(cfg)
    c["scripting"].update(model=model, effort=effort)
    return ScriptEngine(c)


def draft(cfg: dict, week: str, plan, items, model: str, effort: str) -> dict:
    row = {"week": week, "model": model, "effort": effort}
    e, seen = engine(cfg, model, effort), {}
    stream = e.client.beta.messages.stream

    class Watch:                       # the writer's own call, with its answer kept for the token count
        def __init__(self, **kw):
            self.m = stream(**kw)

        def __enter__(self):
            self.s = self.m.__enter__()
            return self

        def __exit__(self, *a):
            return self.m.__exit__(*a)

        def get_final_message(self):
            seen["msg"] = self.s.get_final_message()
            return seen["msg"]
    e.client = type("C", (), {"beta": type("B", (), {"messages": type("M", (), {"stream": staticmethod(Watch)})})})
    t = time.time()
    try:
        script = e.write(plan, items)
    except Exception as exc:  # noqa: BLE001  one arm failing is a result, not the end of the test
        budget.reraise_billing(exc)
        return {**row, "error": str(exc)[:400]}
    msg = seen["msg"]
    entry = usage.entry("", model, msg.usage)
    row.update(seconds=round(time.time() - t), served_by=msg.model, output_tokens=msg.usage.output_tokens,
               usd=round(usage._cost(entry, cfg["pricing"].get(model)) or 0, 3), words=count_spoken_words(script),
               target=e.target_words, lint=[f.rule for f in lint_voice(script)],
               opening=[f.rule for f in lint_opening(script)], script=script)
    return row


def score(cfg: dict, row: dict) -> dict:
    if "script" not in row:
        return row
    e = ScriptEngine(cfg)
    model = cfg["scripting"]["critic"].get("model", cfg["scripting"]["model"])
    try:
        c = critic_mod.critique(row["script"], e.style_guide, model, e.client, e.rubric)
        row.update(critic=c.scores, critic_min=c.minimum, defects=len(c.defects), verdict=c.verdict)
    except Exception as exc:  # noqa: BLE001
        budget.reraise_billing(exc)
        row["critic_error"] = str(exc)[:200]
    return row


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("weeks", nargs="+")
    ap.add_argument("--arms", default="claude-opus-5-5:high,claude-opus-5-6:medium,claude-opus-5-6:high")
    a = ap.parse_args()
    cfg, todo = load_settings(), arms(a.arms)
    missing = sorted({m for m, _ in todo} - set(cfg["pricing"]))
    if missing:
        raise SystemExit(f"no price in settings.yaml for {missing}: the spend guard could not count them")
    budget.set_job("script-test", cfg=cfg)
    jobs = []
    for week in a.weeks:
        r = json.loads((ROOT / "data" / "ranking" / f"{week}.json").read_text(encoding="utf-8"))
        items = rank.slotted_items(r)
        e = engine(cfg, *todo[0])
        e.ranking, e.ranking_brief, e.covered = r, rank.brief(r, cfg), []
        plan = e.plan(items, week)          # once: every arm writes from the same plan
        jobs += [(week, plan, items, m, x) for m, x in todo]
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(lambda j: draft(cfg, *j), jobs))
        rows = list(pool.map(lambda r: score(cfg, r), rows))
    for r in rows:
        print("@@RESULT " + base64.b64encode(gzip.compress(json.dumps(r, ensure_ascii=False).encode())).decode())
    print("\n| week | model | effort | words / target | seconds | output tokens | USD | lint | opening | critic min | defects |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['week']} | {r['model']} | {r['effort']} | " + (r.get("error") or
              f"{r['words']} / {r['target']} | {r['seconds']} | {r['output_tokens']} | {r['usd']} | {len(r['lint'])} | "
              f"{len(r['opening'])} | {r.get('critic_min', '?')} | {r.get('defects', '?')}") + " |")
    print(f"\nTotal spent: ${budget.anthropic_spent():.2f}")
    return 1 if all("error" in r for r in rows) else 0


if __name__ == "__main__":
    raise SystemExit(main())
