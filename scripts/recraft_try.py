"""Try Recraft recipes side by side before one becomes the episode default (founder 2026-12-19: "try more variants").

Reads a JSON spec from $SPEC (the recraft-check workflow's `spec` input):

    {"refs": [{"url": "<our B-roll mp4>", "at": 5}, ...],          # optional: style references from our own clips
     "items": [{"name": "lawsuit-houseref", "model": "recraftv4_1_pro_raster", "refs": true,
                "prompt": "..."}, ...]}

Each item is bought once through the Recraft API ($RECRAFT_API_TOKEN, paid units, so the result is ours to use) in
the house colours, saved to recraft-try/recraft-try-<name>.<png|svg>, and its cost is printed. At most 8 items a run.
"""
from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline.post import illustrations as ill          # noqa: E402
from pipeline.post.theme import load_theme              # noqa: E402

API = "https://external.api.recraft.ai/v1/images/generations"
MAX_ITEMS = 8


def frame_data_url(url: str, at: float, work: Path) -> str:
    """One frame of a clip as a JPEG data URL, 1024 px wide (a style reference)."""
    clip, jpg = work / "clip.mp4", work / "frame.jpg"
    clip.write_bytes(requests.get(url, timeout=120).content)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(at), "-i", str(clip), "-frames:v", "1",
                    "-vf", "scale=1024:-2", "-q:v", "4", str(jpg)], check=True)
    return "data:image/jpeg;base64," + base64.b64encode(jpg.read_bytes()).decode()


def safe(name: str) -> str:
    return re.sub(r"[^a-z0-9-]+", "-", name.lower()).strip("-")[:40] or "item"


def main() -> int:
    spec = json.loads(os.environ["SPEC"])
    token = os.environ["RECRAFT_API_TOKEN"]
    out = Path("recraft-try")
    out.mkdir(exist_ok=True)
    refs: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        for r in spec.get("refs", [])[:5]:
            refs.append(frame_data_url(r["url"], float(r.get("at", 5)), Path(tmp)))
    total = 0
    for item in spec["items"][:MAX_ITEMS]:
        model = item.get("model", "recraftv4_1_pro_raster")
        body = {"prompt": item["prompt"], "model": model, "size": item.get("size", "16:9"), "n": 1}
        if item.get("colors", True):
            body["controls"] = ill.palette(load_theme())
        if not model.endswith("_vector"):
            body["image_format"] = "png"
        if item.get("refs") and refs:
            body["style_reference_urls"] = refs
        r = requests.post(API, headers={"Authorization": f"Bearer {token}"}, json=body, timeout=300)
        if not r.ok:
            print(f"{item['name']}: refused {r.status_code}: {r.text[:300]}")
            continue
        data = r.json()
        got = requests.get(data["data"][0]["url"], timeout=120)
        got.raise_for_status()
        ext = "svg" if model.endswith("_vector") else "png"
        (out / f"recraft-try-{safe(item['name'])}.{ext}").write_bytes(got.content)
        units = int(data.get("credits", 0))
        total += units
        print(f"{item['name']}: {model}{' + our style refs' if body.get('style_reference_urls') else ''} · {units} units")
    print(f"Total: {total} units (${total / 1000:.2f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
