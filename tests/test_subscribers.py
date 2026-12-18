"""The private subscriber record (founder 2026-12-18): new names, probable leavers, and never a mass 'left'."""
import importlib.util
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("subscribers", ROOT / "scripts" / "subscribers.py")
subs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(subs)


def test_first_snapshot_is_a_baseline_then_new_gone_and_back(tmp_path):
    rec: dict = {}
    assert subs.update(rec, {"a": "Ann", "b": "Bob"}, "2026-12-18") == []          # baseline: nobody is "new"
    assert rec["a"]["note"] == "in the first snapshot"
    ch = subs.update(rec, {"a": "Ann", "c": "Cy"}, "2026-12-19")
    assert [(c["change"], c["name"]) for c in ch] == [("subscribed", "Cy")]         # Bob missing under a day: not yet
    ch = subs.update(rec, {"a": "Ann", "c": "Cy"}, "2026-12-20")
    assert [(c["change"], c["name"]) for c in ch] == [("probably left", "Bob")]
    assert rec["b"]["status"] == "probably left" and rec["b"]["gone_since"] == "2026-12-20"
    ch = subs.update(rec, {"a": "Ann", "b": "Bob", "c": "Cy"}, "2026-12-21")
    assert [(c["change"], c["name"]) for c in ch] == [("came back", "Bob")] and "gone_since" not in rec["b"]
    subs.write(tmp_path, rec, ch)
    assert (tmp_path / "subscribers.csv").read_text(encoding="utf-8").count("\n") == 4
    assert "came back,Bob" in (tmp_path / "changes.csv").read_text(encoding="utf-8")


def test_names_stay_out_of_the_public_repo():
    """The step writes to a checkout of the private repo, is skipped without its token, and never adds the folder."""
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "channel.yml").read_text(encoding="utf-8"))
    steps = next(iter(wf["jobs"].values()))["steps"]
    step = next(s for s in steps if s.get("name") == "Keep the subscriber list (private repo)")
    assert "PRIVATE_DATA_TOKEN" in step["if"] and "ai-this-week-private" in step["run"]
    assert "$RUNNER_TEMP" in step["run"]                      # outside the public checkout
    keep = next(s for s in steps if s.get("name") == "Keep the numbers")
    assert "private" not in keep["run"]
