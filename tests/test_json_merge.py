import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from json_merge import merge  # noqa: E402

A = {"week": "W1", "video_id": "A", "status": "waiting"}
B = {"week": "W2", "video_id": "B", "status": "waiting"}


def test_both_sides_add_entries():
    assert merge([A], [A, B], [A, {**B, "video_id": "C"}]) == [A, B, {**B, "video_id": "C"}]


def test_an_entry_removed_on_one_side_stays_removed():
    assert merge([A, B], [A, B], [B]) == [B]
    assert merge([A, B], [B], [A, B]) == [B]


def test_a_released_entry_beats_a_waiting_one_when_both_changed_it():
    pub = {**A, "status": "public"}
    noted = {**A, "last_check": "note"}
    assert merge([A], [noted], [pub]) == [pub]
    assert merge([A], [pub], [noted]) == [pub]


def test_dicts_merge_per_key():
    base = {"w1": ["a"]}
    assert merge(base, {"w1": ["a"], "w2": ["b"]}, {"w1": ["a"], "w3": ["c"]}) == \
        {"w1": ["a"], "w2": ["b"], "w3": ["c"]}


def test_driver_writes_the_merge_into_the_current_file(tmp_path):
    o, a, b = (tmp_path / n for n in "oab")
    o.write_text(json.dumps([A])); a.write_text(json.dumps([{**A, "status": "public"}])); b.write_text(json.dumps([A, B]))
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "json_merge.py"), str(o), str(a), str(b)])
    assert r.returncode == 0
    assert json.loads(a.read_text()) == [{**A, "status": "public"}, B]


def test_unparseable_input_leaves_the_conflict_to_git(tmp_path):
    o, a, b = (tmp_path / n for n in "oab")
    o.write_text("[]"); a.write_text("<<<<<<< not json"); b.write_text("[]")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "json_merge.py"), str(o), str(a), str(b)])
    assert r.returncode != 0
