"""The presenter saying each Short's outro, made once (founder 2026-11-30: his face on the closing card).

For every assets/brand/shorts_outro*_en.wav with no clip beside it, HeyGen animates the presenter's picture to
that recording and the clip is saved next to it under the same name (.mp4), where post/shorts.py looks for it.
Each clip costs money by the second, so this runs only on the founder's word (workflow outro-faces) and never
remakes a clip that is already there.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def todo(brand: Path) -> list[Path]:
    """The outro recordings that have no presenter clip yet."""
    return [w for w in sorted(brand.glob("shorts_outro*_en.wav")) if not w.with_suffix(".mp4").exists()]


def main() -> None:
    import yaml

    from pipeline.video import faces
    from pipeline.video.common import download
    key = os.environ.get("HEYGEN_API_KEY", "")
    if not key:
        sys.exit("HEYGEN_API_KEY is not set")
    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    h = cfg["video"]["heygen"]
    raw = f"https://raw.githubusercontent.com/{os.environ.get('GITHUB_REPOSITORY', 'wisamk-ctrl/ai-youtube-pipeline')}/main"
    waiting = todo(ROOT / "assets" / "brand")
    if not waiting:
        print("Every outro recording already has its presenter clip: nothing made.")
        return
    for wav in waiting:
        rel = wav.relative_to(ROOT).as_posix()
        url = faces.make_face(f"{raw}/{h['face_image']}", f"{raw}/{rel}", key, engine=h.get("face_engine") or None)
        download(url, wav.with_suffix(".mp4"))
        print(f"Made {wav.with_suffix('.mp4').name}")


if __name__ == "__main__":
    main()
