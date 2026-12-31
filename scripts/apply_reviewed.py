"""Put reviewed/<week>/script.md in place for a render-side phase.

The hand-edited script wins, except when the week's script.md is that same text with shot
markers added by the director (identical spoken words): then the directed copy is kept, so a
re-run never throws away an approved shot list. Usage: python scripts/apply_reviewed.py <week>
"""

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline.script_format import has_shots, spoken_text  # noqa: E402


def main(week: str) -> str:
    reviewed = Path("reviewed") / week / "script.md"
    if not reviewed.exists():
        return "no reviewed script"
    current = Path("output") / week / "script.md"
    current.parent.mkdir(parents=True, exist_ok=True)
    # The reviewed plan wins over an older one in the output folder (GITEX 2026-12-12: a title fixed in
    # reviewed/<week>/plan.json went out with the old spelling, because the render kept the earlier run's plan).
    if (reviewed.parent / "plan.json").exists():
        shutil.copy(reviewed.parent / "plan.json", current.parent / "plan.json")
    if current.exists():
        cur, rev = current.read_text(encoding="utf-8"), reviewed.read_text(encoding="utf-8")
        if has_shots(cur) and not has_shots(rev) and spoken_text(cur).split() == spoken_text(rev).split():
            return "kept the directed copy of the reviewed script"
    shutil.copy(reviewed, current)
    for name in ("items.json",):   # a breaking-news Short has no script run: its sources come from here
        src = reviewed.parent / name
        if src.exists() and not (current.parent / name).exists():
            shutil.copy(src, current.parent / name)
    cur_items = current.parent / "items.json"
    # An English week also takes the Arabic week's reviewed sources: they can be added after the translation
    # (W47-en, 2026-11-20: three source cards came out blank).
    sources = [reviewed.parent / "items.json"] + ([Path("reviewed") / week[:-3] / "items.json"] if week.endswith("-en") else [])
    for rev_items in sources:
        _merge_items(rev_items, cur_items)
    return "using reviewed script"


def _merge_items(rev_items: Path, cur_items: Path) -> None:
    if rev_items.exists() and cur_items.exists():   # a story added by hand brings its source (W47 California, 2026-11-20)
        import json
        # Items copied from data/news_watch.json carry two fields the item loader refuses (2026-12-18: W51's score
        # run crashed on first_seen, and the failed run had already saved them into the week's files).
        def clean(i: dict) -> dict:
            return {k: v for k, v in i.items() if k not in ("first_seen", "flagged")}
        before = json.loads(cur_items.read_text(encoding="utf-8"))
        have = [clean(i) for i in before]
        urls = {i.get("url") for i in have}   # saved items carry no "id": it is computed from the url
        extra = [clean(i) for i in json.loads(rev_items.read_text(encoding="utf-8")) if i.get("url") not in urls]
        if extra or have != before:
            cur_items.write_text(json.dumps(have + extra, ensure_ascii=False, indent=1), encoding="utf-8")


def apply_meta(week: str, out_dir: Path | None = None) -> str:
    """reviewed/<week>/meta.yaml (title, description, thumbnail text) wins over the generated plan.json:
    the plan is written before a story is added by hand (W46-en: the title left out the lead story)."""
    import json
    import yaml
    meta, plan = Path("reviewed") / week / "meta.yaml", (out_dir or Path("output") / week) / "plan.json"
    if not meta.exists() or not plan.exists():
        return "no reviewed title or description"
    data = json.loads(plan.read_text(encoding="utf-8"))
    over = yaml.safe_load(meta.read_text(encoding="utf-8")) or {}
    # a number too (hashtag_limit, founder 2026-12-13), not a nested block
    data.update({k: v for k, v in over.items() if isinstance(v, (str, list, int)) and not isinstance(v, bool)})
    # The other edition's hashtags, for this video's description in the other language (publish/description.py).
    other, lang = (week[:-3], "ar") if week.endswith("-en") else (f"{week}-en", "en")
    sibling = Path("reviewed") / other / "meta.yaml"
    if sibling.exists() and not over.get(f"hashtags_{lang}"):
        theirs = yaml.safe_load(sibling.read_text(encoding="utf-8")) or {}
        if theirs.get("hashtags"):
            data[f"hashtags_{lang}"] = theirs["hashtags"][:int(theirs.get("hashtag_limit") or 3)]
    plan.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return "using reviewed " + ", ".join(sorted(over))


if __name__ == "__main__":
    print(main(sys.argv[1]))
    print(apply_meta(sys.argv[1]))
