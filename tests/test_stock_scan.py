"""The shot-list scan before a render (founder 2026-12-17)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import stock_diag  # noqa: E402


def test_scan_sorts_stock_shots_into_library_found_and_nothing(tmp_path, monkeypatch):
    week = tmp_path / "reviewed" / "wk"
    week.mkdir(parents=True)
    (week / "script.md").write_text(
        "[Visual: stock Drone over a Gulf corniche at blue hour]\nOne.\n"
        "[Visual: stock engineer soldering a circuit board]\nTwo.\n"
        "[Visual: stock inspector reviewing files at a desk]\nThree.\n"
        "[Visual: stock inspector reviewing files at a desk]\nFour.\n"
        "[Visual: title A card]\nFive.\n", encoding="utf-8")
    monkeypatch.setattr(stock_diag, "ROOT", tmp_path)
    asked = []

    def search(q):
        asked.append(q)
        return [{"id": "p1", "tags": "engineer, soldering, circuit"}] if "soldering" in q else [{"id": "p2", "tags": "cat, kitten"}]
    lines = []
    got = stock_diag.scan(["wk", "missing"], search, pause=0, say=lines.append)["wk"]
    assert got["stock_shots"] == 4 and got["library"] == 1 and got["found"] == 1
    assert got["nothing"] == ["inspector reviewing files at a desk"] * 2 and got["thin"] == ["engineer soldering a circuit board"]
    assert asked.count("inspector reviewing files at a desk") == 1          # one search per distinct query
    text = "\n".join(lines)
    assert "NOTHING x2: inspector reviewing files at a desk" in text and "## missing: no reviewed script" in text
    assert "2 stock shots across 1 scripts would render as a filler" in text
