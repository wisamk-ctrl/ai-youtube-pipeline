"""Every JSON file the publish run saves beside the release queue is merged entry by entry (2027-01-02: both of S2 ep 2's
English uploads went up but were not queued, because data/stock_used.dates.json clashed with main)."""
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_every_file_saved_with_the_release_queue_has_the_merge_rule():
    wf = (ROOT / ".github/workflows/weekly.yml").read_text(encoding="utf-8")
    step = wf.split("- name: Save the release queue (publish)")[1].split("- name:")[0]
    files = re.findall(r"git add (data/\S+\.json)", step)
    assert "data/stock_used.dates.json" in files
    rules = (ROOT / ".gitattributes").read_text(encoding="utf-8")
    assert [f for f in files if f"{f} merge=jsonq" not in rules] == []


def test_two_episodes_dates_are_both_kept(tmp_path):
    def git(*a):
        subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)
    git("init", "-q", "-b", "main")
    git("config", "user.email", "a@b")
    git("config", "user.name", "a")
    git("config", "merge.jsonq.driver", f'python3 "{ROOT / "scripts/json_merge.py"}" %O %A %B')
    (tmp_path / "data").mkdir()
    shutil.copy(ROOT / ".gitattributes", tmp_path)
    f = tmp_path / "data/stock_used.dates.json"
    f.write_text('{\n  "a": "2026-12-01"\n}\n')
    git("add", "-A"); git("commit", "-qm", "base"); git("checkout", "-qb", "run")
    f.write_text('{\n  "a": "2026-12-01",\n  "en": "2027-01-07"\n}\n')
    git("commit", "-qam", "en"); git("checkout", "-q", "main")
    f.write_text('{\n  "a": "2026-12-01",\n  "ar": "2027-01-07"\n}\n')
    git("commit", "-qam", "ar"); git("cherry-pick", "run")
    assert '"en"' in f.read_text() and '"ar"' in f.read_text()
