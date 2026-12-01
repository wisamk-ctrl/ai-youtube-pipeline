"""The previews-branch prune loop in scripts/preview.sh must end, folders included (2026-12-01: `ls chaintest*`
listed a folder's contents, so the loop never removed anything and every preview hung for hours)."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_prune_loop_ends_and_keeps_the_week(tmp_path):
    src = (ROOT / "scripts" / "preview.sh").read_text(encoding="utf-8")
    loop = re.search(r"\n(  cap=.*?\n  done)\n", src, re.S).group(1).replace("2500 * 1000 * 1000", "3000")
    (tmp_path / "chaintest-en-files" / "cards").mkdir(parents=True)
    (tmp_path / "chaintest-en-files" / "cards" / "a.png").write_bytes(b"x" * 1000)
    for name in ["2026-W45.mp4", "2026-s1e01-x-en.mp4", "2026-s2e01-y-en.mp4"]:
        (tmp_path / name).write_bytes(b"x" * 1000)
    script = "set -euo pipefail\nweek=2026-s2e01-y-en\n" + loop
    subprocess.run(["bash", "-c", script], cwd=tmp_path, check=True, timeout=20)
    left = sorted(p.name for p in tmp_path.iterdir())
    assert "chaintest-en-files" not in left and "2026-s2e01-y-en.mp4" in left
