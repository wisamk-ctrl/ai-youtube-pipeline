"""A dry run of the script checks on a week that is already in reviewed/: the founder's rules as a checklist
(scripting/rules.py) and the source map with the second look (scripting/second_look.py). Prints the reports and
what they cost. Saves nothing and opens no issue.

    python scripts/checks_dry.py <week> [git-ref]     the script as it stood at that ref (default: the working tree)
"""

import json
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import budget, usage  # noqa: E402
from pipeline.models import NewsItem  # noqa: E402
from pipeline.scripting import rules, second_look  # noqa: E402
from pipeline.scripting import source_map as smap  # noqa: E402


def main() -> int:
    import anthropic
    week, ref = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] else "")
    folder = ROOT / "reviewed" / week
    rel = f"reviewed/{week}/script.md"
    script = (subprocess.run(["git", "show", f"{ref}:{rel}"], capture_output=True, text=True, check=True, cwd=ROOT).stdout
              if ref else (folder / "script.md").read_text(encoding="utf-8"))
    show = lambda spec: subprocess.run(["git", "show", spec], capture_output=True, text=True, check=True, cwd=ROOT).stdout  # noqa: E731
    raw = ((folder / "items.json").read_text(encoding="utf-8") if (folder / "items.json").exists()
           else show(f"origin/previews:{week}-files/items.json"))       # an English week keeps its items with the preview
    items = [NewsItem.from_dict(d) for d in json.loads(raw)]
    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    lang = "en" if week.endswith("-en") else "ar"
    client = budget.anthropic_client(max_retries=4)
    usage.reset()
    print(f"## Checks dry run: {week}" + (f" at `{ref}`" if ref else "") + f" ({lang}, {len(items)} items)\n")
    ropts = rules.options(cfg)
    print(rules.render_md(rules.check(script, rules.load(), ropts["model"], client, lang)) if ropts else "rules: off")
    sopts = second_look.options(cfg)
    sents, m = smap.build(script, items, cfg["scripting"].get("aux_model", cfg["scripting"]["model"]), client,
                          lang=lang, second=sopts)
    md = smap.render_md(sents, m, items)
    print(md.split("| # | sentence")[0])          # the summary and the lists, not the whole table
    cost = usage.summary(cfg.get("pricing"))
    for step, st in cost["steps"].items():
        print(f"- {step}: {st['calls']} calls, {st['input']:,} in ({st['cache_read']:,} from cache) / "
              f"{st['output']:,} out, ${st['cost_usd']}")
    print(f"\nCost of this dry run: ${cost['cost_usd']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
