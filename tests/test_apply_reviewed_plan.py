import importlib.util
import json
from pathlib import Path


def _mod():
    spec = importlib.util.spec_from_file_location("apply_reviewed", Path(__file__).parents[1] / "scripts" / "apply_reviewed.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_reviewed_plan_wins_over_an_older_output_plan(tmp_path, monkeypatch):
    # GITEX 2026-12-12: the Arabic title was fixed in reviewed/<week>/plan.json, but the render kept the output
    # folder's older plan.json and uploaded the old spelling in the title and a chapter line
    mod = _mod()
    monkeypatch.chdir(tmp_path)
    (tmp_path / "reviewed/W").mkdir(parents=True)
    (tmp_path / "output/W").mkdir(parents=True)
    (tmp_path / "reviewed/W/script.md").write_text("نص\n", encoding="utf-8")
    (tmp_path / "reviewed/W/plan.json").write_text(json.dumps({"episode_title_ar": "جيتكس"}), encoding="utf-8")
    (tmp_path / "output/W/plan.json").write_text(json.dumps({"episode_title_ar": "جايتكس"}), encoding="utf-8")
    mod.main("W")
    assert json.loads((tmp_path / "output/W/plan.json").read_text(encoding="utf-8"))["episode_title_ar"] == "جيتكس"


def test_the_reviewed_plan_wins_when_the_directed_copy_is_kept(tmp_path, monkeypatch):
    mod = _mod()
    monkeypatch.chdir(tmp_path)
    (tmp_path / "reviewed/W").mkdir(parents=True)
    (tmp_path / "output/W").mkdir(parents=True)
    (tmp_path / "reviewed/W/script.md").write_text("نص واحد.\n", encoding="utf-8")
    (tmp_path / "output/W/script.md").write_text("[Face]\nنص واحد.\n", encoding="utf-8")
    (tmp_path / "reviewed/W/plan.json").write_text(json.dumps({"t": "new"}), encoding="utf-8")
    (tmp_path / "output/W/plan.json").write_text(json.dumps({"t": "old"}), encoding="utf-8")
    mod.main("W")
    assert json.loads((tmp_path / "output/W/plan.json").read_text(encoding="utf-8"))["t"] == "new"


def test_merge_items_drops_news_watch_fields(tmp_path):
    """2026-12-18 (W51): items copied from data/news_watch.json crashed NewsItem.from_dict on first_seen, and
    the failed run had saved them, so both the saved items and the new ones are cleaned."""
    import json
    from scripts.apply_reviewed import _merge_items
    cur, rev = tmp_path / "cur.json", tmp_path / "rev.json"
    cur.write_text(json.dumps([{"url": "a", "title": "A", "first_seen": "x", "flagged": True}]), encoding="utf-8")
    rev.write_text(json.dumps([{"url": "a", "title": "A"}, {"url": "b", "title": "B", "first_seen": "y"}]), encoding="utf-8")
    _merge_items(rev, cur)
    assert json.loads(cur.read_text(encoding="utf-8")) == [{"url": "a", "title": "A"}, {"url": "b", "title": "B"}]
