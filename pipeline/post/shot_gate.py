"""The render gate on the shot list (founder 2026-12-12).

The GITEX wrap-up was written by hand with its own [Visual] lines. A script with shot markers counts as directed, so
the director never ran, and the episode rendered with 40 of its 43 shots as cards; cards whose narration ran past the
card hold were padded with a generic house animation. The founder found it plain and it took three renders to fix.

Assemble now checks the shot list itself, whoever wrote it, before anything is voiced or rendered:
- a long video (20+ visual shots) may be at most `post.shot_gate_max_card_share` cards (directed weeks: 31-61 %);
- no card may carry more narration than the card hold plus one shot (`visuals.max_card_seconds` +
  `visuals.min_shot_seconds`): the rest would be generic filler, so the line is split and given its own shot.
"""
from __future__ import annotations

from pipeline.script_format import count_spoken_words, extract_shots

CARDS = ("title", "number", "source", "timeline", "map", "list")
LONG_VIDEO_SHOTS = 20


def faults(script: str, cfg: dict) -> list[str]:
    """What is wrong with this shot list, in words the founder can act on; [] when it may render."""
    shots = extract_shots(script)
    visual = [s for s in shots if s.mode != "face"]
    out: list[str] = []
    share_max = float(cfg.get("post", {}).get("shot_gate_max_card_share", 0.75))
    cards = [s for s in visual if s.kind in CARDS]
    if len(visual) >= LONG_VIDEO_SHOTS and len(cards) > share_max * len(visual):
        out.append(f"{len(cards)} of {len(visual)} visual shots are cards (at most {share_max:.0%}): run phase "
                   "direct, or replace cards with photos and on-topic animations")
    wpm = float(cfg.get("scripting", {}).get("words_per_minute", 130)) or 130.0
    vis = cfg.get("visuals", {})
    hold = float(vis.get("max_card_seconds", 11)) + float(vis.get("min_shot_seconds", 3.0))
    total = count_spoken_words(script)
    for i, s in enumerate(shots):
        if s.mode == "face" or s.kind not in CARDS:
            continue
        end = shots[i + 1].at_word if i + 1 < len(shots) else total
        secs = (end - s.at_word) / wpm * 60
        if secs > hold:
            out.append(f"[Visual: {s.kind} {s.payload}] carries about {secs:.0f} s of narration (a card holds "
                       f"{hold - float(vis.get('min_shot_seconds', 3.0)):g} s, then generic filler): split it at a "
                       "sentence and give the rest its own photo or animation")
    return out


def publish_faults(out, root) -> list[str]:
    """The shots of the finished render that fell back to a house animation or the purple backdrop
    (<out>/fallbacks.json, written by visual_assets.build). Founder 2026-12-12: such a render never goes out unseen;
    reviewed/<week>/visuals_ok.txt with the founder's reason lets it pass."""
    import json
    from pathlib import Path
    out, root = Path(out), Path(root)
    rec = out / "fallbacks.json"
    ok = root / "reviewed" / out.name / "visuals_ok.txt"
    if not rec.exists() or (ok.exists() and ok.read_text(encoding="utf-8").strip()):
        return []

    def ts(x: float) -> str:
        return f"{int(x // 60)}:{int(x % 60):02d}"
    return [f"{ts(float(f.get('start', 0)))}–{ts(float(f.get('end', 0)))} {f.get('kind', '')} «{f.get('payload', '')}»: "
            f"{f.get('why', '')} → {f.get('result', '')}" for f in json.loads(rec.read_text(encoding="utf-8"))
            if str(f.get("result", "")).startswith("house")   # an on-topic library clip is real footage
            and not (f.get("why") == "house shot" and f.get("result") == "house network animation")]
    # ↑ a deliberate house shot (the presenter's own line with no face clip, founder 2026-12-02) that got the moving
    # network animation passes; a failed photo or stock search, or any still purple backdrop, does not


def fallbacks_md(out, root) -> str:
    """The same list as publish_faults, for the draft's report on the review issue (W51 draft, 2026-12-14: ten filler
    shots, about 50 s of empty backdrop, and the draft report named none). "" when nothing fell back."""
    faults = publish_faults(out, root)
    if not faults:
        return ""
    n = len(faults)
    return (f"\n⚠️ **{n} shot{'s' if n != 1 else ''} fell back to filler** (the stock search or photo found nothing on "
            "topic). Give each a new search, a library clip or a card before publishing; publish refuses them "
            "unless reviewed/<week>/visuals_ok.txt says why they stay:\n" + "\n".join(f"- {f}" for f in faults) + "\n")
