"""A few seconds through every picture pass at the publish size, before the long render.

2026-11-29: two 4K renders in a row failed after more than an hour on a fault that only shows at 3840x2160
(the labels came out half size, and the drawn-label check stopped the edit). Previews are 1080p, so nothing
had exercised that size. `run` builds a 6-second cut the way the episode is built (a card and a tech animation
from the browser, the edit's segments, the labels, captions, sting and end card in the final pass) at the
size of this render, and checks the result. It costs about two minutes and no speech or presenter credits.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)


def one_pass_fault(cut: Path, final: Path, labels: list, sting: tuple[float, float] | None, extra: float) -> str:
    """"" when the one-pass final cut kept every frame and shows its latest label; else what went wrong.
    `sting` = (at, seconds); `extra` = seconds the sting and the end card add to the cut."""
    from pipeline.post import overlays
    from pipeline.post.subtitles import _geometry
    num, _, den = str(_geometry(cut)[0]).partition("/")
    had = overlays._frames(cut)
    want = had + round(extra * float(num) / float(den or 1))
    has = overlays._frames(final)
    if had and abs(has - want) > max(3, want * 0.002):
        return f"{has} frames, expected {want}"
    if not overlays.labels_drawn(cut, final, labels, sting=sting):
        return "the latest label is not in the picture"
    return ""


def _clip(dest: Path, seconds: float, size: str, fps: int, tone: int) -> Path:
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size={size}:rate={fps}",
                    "-f", "lavfi", "-i", f"sine=frequency={tone}:sample_rate=48000", "-t", f"{seconds}",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(dest)], check=True)
    return dest


def run(cfg: dict[str, Any], work: Path) -> None:
    """Raises RuntimeError naming the pass that failed. `work` is removed afterwards either way."""
    from pipeline.post import edit, overlays, subtitles, visual_assets, visuals
    from pipeline.script_format import Cue
    v = cfg.get("visuals", {})
    w, h, fps = int(v.get("width", 1920)), int(v.get("height", 1080)), int(v.get("fps", 30))
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    stage = "the test clips"
    try:
        head = _clip(work / "talking_head.mp4", 6.0, f"{w}x{h}", fps, 440)
        sting = _clip(work / "sting.mp4", 1.0, "1920x1080", fps, 880)
        tail = _clip(work / "tail.mp4", 1.0, "1920x1080", fps, 660)
        stage = "the visuals (card and animation from the browser)"
        shots = [visuals.Shot("face", "", "", 0, 2), visuals.Shot("visual", "title", "4K check", 2, 4),
                 visuals.Shot("visual", "motion", "4K check", 4, 6)]
        clips, _ = visual_assets.build(shots, [], {**cfg, "visuals": {**v, "stock": {**v.get("stock", {}), "cache_gb": 1e6}}}, work)
        if set(clips) != {1, 2}:
            raise RuntimeError(f"shots {sorted(set((1, 2)) - set(clips))} were not made")
        stage = "the edited cut"
        cut = edit.compose(head, shots, clips, cfg, work)
        stage = "the labels"
        cue = Cue(kind="onscreen", text="4K check", at_word=0, at_seconds=0.0)
        cards = [overlays.Card(cue, 0.5, 1.5, work / "label_a.png"), overlays.Card(cue, 4.2, 1.5, work / "label_b.png")]
        scale = overlays.label_scale(cut)
        for c in cards:
            overlays.render_card(c.cue.text, c.png, "onscreen", scale=scale)
        stage = "the final pass (labels, captions, sting, end card)"
        srt = work / "s.srt"
        srt.write_text("1\n00:00:00,200 --> 00:00:05,500\n4K check\n", encoding="utf-8")
        post = cfg.get("post", {})
        final = subtitles.burn_in(cut, srt, work / "final.mp4", insert=(3.0, sting), tail=tail, cards=cards,
                                  preset=str(post.get("final_preset", "veryfast")), crf=int(post.get("final_crf", 16)))
        _, fw, fh = subtitles._geometry(final)
        if (fw, fh) != (w, h):
            raise RuntimeError(f"the picture is {fw}x{fh}, expected {w}x{h}")
        why = one_pass_fault(cut, final, cards, (3.0, 1.0), 2.0)
        if why:
            raise RuntimeError(why)
    except RuntimeError as exc:
        raise RuntimeError(f"{w}x{h} test failed at {stage}: {exc}") from exc
    except Exception as exc:  # noqa: BLE001  ffmpeg or the browser failing is exactly what this is for
        detail = (getattr(exc, "stderr", b"") or b"")
        detail = detail.decode(errors="replace")[-300:] if isinstance(detail, bytes) else str(detail)[-300:]
        raise RuntimeError(f"{w}x{h} test failed at {stage}: {exc} {detail}".strip()) from exc
    finally:
        shutil.rmtree(work, ignore_errors=True)
    log.info("Size test passed: every picture pass works at %dx%d", w, h)
