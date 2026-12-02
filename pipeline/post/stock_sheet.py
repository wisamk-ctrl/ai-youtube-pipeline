"""Review aid: where every stock clip sits in the final cut, and one labelled frame of each.

stock_used.json times are on the edit's own timeline; the sting spliced in after the cold open moves everything
after it by its length (2026-12-01: about 5.5 s, so a frame-by-frame review named the wrong clips and the fix
round had to be checked a second time). This writes the times as they are in the final cut and a contact sheet,
so an off-topic clip is named by id from one look."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path


def final_times(rows: list[dict], sting: tuple[float, float] | None) -> list[dict]:
    """Each row with `final_start` / `final_end`: its time in the final cut (after the sting)."""
    out = []
    for r in rows:
        shift = sting[1] if sting and r["start"] >= sting[0] - 0.05 else 0.0
        out.append(dict(r, final_start=round(r["start"] + shift, 1), final_end=round(r["end"] + shift, 1)))
    return out


def write_stock_sheet(out: Path, final: Path, sting: tuple[float, float] | None, cols: int = 6) -> Path | None:
    """stock_used.final.json and stock_sheet.jpg (one frame per stock clip, its id written on it)."""
    src = out / "stock_used.json"
    if not src.exists() or not Path(final).exists():
        return None
    rows = final_times(json.loads(src.read_text(encoding="utf-8")), sting)
    (out / "stock_used.final.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    if not rows:
        return None
    frames = out / "stock_sheet"
    import shutil
    shutil.rmtree(frames, ignore_errors=True)   # a restored week folder keeps the last render's frames (repeated tiles)
    frames.mkdir()
    for n, r in enumerate(rows):
        t = (r["final_start"] + r["final_end"]) / 2
        label = f"{r['final_start']:.0f}s {str(r['id']).replace('pixabay_', 'px ')}"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{t:.2f}", "-i", str(final),
                        "-frames:v", "1", "-vf", f"scale=320:-2,drawtext=text='{label}':x=6:y=6:fontsize=20:"
                        "fontcolor=yellow:box=1:boxcolor=black@0.7", str(frames / f"{n:03d}.jpg")], check=False)
    rows_n = -(-len(rows) // cols)
    sheet = out / "stock_sheet.jpg"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-pattern_type", "glob", "-i",
                    str(frames / "*.jpg"), "-vf", f"tile={cols}x{rows_n}", "-frames:v", "1", str(sheet)], check=False)
    return sheet if sheet.exists() else None
