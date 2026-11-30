"""Listen first: the lines voiced again, as one audio file, before any video is made.

2026-11-30: W48-en needed a 90-minute 4K render to find out that the founder's name was said wrong and that the
livelier delivery was not wanted. Both are heard in the audio alone. Phase `voicelisten` runs the voice step
(unchanged lines keep their audio, so only the changed ones are voiced and paid for), makes no presenter clip
and no picture, and hands back the changed lines in order with a short gap between them. The render that
follows finds the same lines already voiced and keeps them.
"""

from __future__ import annotations

import hashlib
import logging
import subprocess
from pathlib import Path
from typing import Any, Callable

from pipeline.video.common import download

log = logging.getLogger(__name__)


def read(path: Path) -> dict[str, dict[str, Any]]:
    """voice.yaml as chunk id → entry; {} when it is missing or unreadable."""
    import yaml
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return {}
    return {str(k): v for k, v in data.items() if isinstance(v, dict)} if isinstance(data, dict) else {}


def changed(before: dict[str, dict[str, Any]], after: dict[str, dict[str, Any]]) -> list[str]:
    """Chunk ids, in order, whose audio is not the one the last voicing had."""
    return [cid for cid, e in after.items() if e.get("audio") and e.get("audio") != (before.get(cid) or {}).get("audio")]


def build(ids: list[str], after: dict[str, dict[str, Any]], out_dir: Path, gap: float = 0.6,
          fetch: Callable[[str, Path], Path] = download) -> Path | None:
    """voice_listen-<key>.mp3: the lines in `ids`, in order, `gap` s of silence after each. None when `ids` is empty."""
    if not ids:
        return None
    work = out_dir / "listen"
    work.mkdir(parents=True, exist_ok=True)
    files = [fetch(str(after[cid]["audio"]), work / f"{cid}.audio") for cid in ids]
    key = hashlib.sha256("|".join(str(after[cid]["audio"]) for cid in ids).encode()).hexdigest()[:8]
    dest = out_dir / f"voice_listen-{key}.mp3"
    inputs = [x for f in files for x in ("-i", str(f))]
    graph = ";".join(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,apad=pad_dur={gap:.2f}[a{k}]"
                     for k in range(len(files)))
    graph += ";" + "".join(f"[a{k}]" for k in range(len(files))) + f"concat=n={len(files)}:v=0:a=1[out]"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *inputs, "-filter_complex", graph,
                    "-map", "[out]", "-c:a", "libmp3lame", "-b:a", "128k", str(dest)], check=True)
    return dest


def note(ids: list[str], after: dict[str, dict[str, Any]], chunks: list[dict[str, Any]], week: str, url: str) -> str:
    """voice_listen.md: what to listen to, and the words of each line in it."""
    if not ids:
        return (f"# Listen first ({week})\n\nNo line was voiced again: every line still has the audio of the last "
                f"render, so there is nothing new to hear.\n")
    text = {c["id"]: " ".join(str(c["text"]).split()) for c in chunks}
    lines = [f"# Listen first ({week})", "",
             f"{len(ids)} of {len(chunks)} lines were voiced again. No video has been made yet.", "",
             f"**Audio:** {url}" if url else "**Audio:** in this run's artifact (the link could not be made).", "",
             "The render that follows keeps exactly this audio.", ""]
    lines += [f"{k}. `{cid}` ({float(after[cid].get('duration') or 0):.1f} s): {text.get(cid, '')}"
              for k, cid in enumerate(ids, 1)]
    return "\n".join(lines) + "\n"
