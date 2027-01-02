#!/usr/bin/env python3
"""
Weekly Arabic AI-news roundup — orchestrator.

Every phase reads its input from, and writes its output to, a per-week folder
(output/2026-W41/ ...), so phases can run separately, be re-run after a fix,
or be reviewed by a human in between:

    output/<week>/
      items.json          Phase 1  scored + filtered news items (with score breakdowns)
      ranking.md          Phase 1b the week's stories ranked into deep / quick / radar slots, for approval
      plan.json           Phase 2  editorial plan (structured)
      script.md           Phase 2  Arabic script with pacing markers  ← review / edit this
      tts_text.txt        Phase 3  exactly what the voice engine receives
      cue_sheet.json      Phase 3  B-roll / on-screen cues with estimated timestamps
      talking_head.mp4    Phase 3  the rendered digital-twin video
      talking_head.job.txt         provider job ID, for --resume-video-id

Usage:
    python run_pipeline.py ingest
    python run_pipeline.py script
    python run_pipeline.py video [--dry-run]
    python run_pipeline.py all            # stops after the script for human review
    python run_pipeline.py all --approve  # fully unattended (not recommended for a face-and-voice clone)
"""

from __future__ import annotations

import argparse
import json
import os
import logging
import sys
from datetime import date
from pathlib import Path

from pipeline import usage
from pipeline.config import ROOT, load_settings
from pipeline.models import NewsItem

log = logging.getLogger("pipeline")


def week_dir(week: str | None) -> Path:
    if not week:
        y, w, _ = date.today().isocalendar()
        week = f"{y}-W{w:02d}"
    path = ROOT / "output" / week
    path.mkdir(parents=True, exist_ok=True)
    return path


def phase_ingest(cfg: dict, out: Path) -> None:
    from pipeline.ingestion.engine import run_ingestion

    items = run_ingestion(cfg, week=out.name, out_dir=out)
    (out / "items.json").write_text(
        json.dumps([i.to_dict() for i in items], ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("Phase 1 done → %s (%d items)", out / "items.json", len(items))


def _ranking(cfg: dict, out: Path) -> dict | None:
    """This week's story ranking (data/ranking/<week>.json), when the ranking stage is on."""
    from pipeline.ranking import rank
    return rank.load(out.name) if rank.opts(cfg)["enabled"] else None


def phase_rank(cfg: dict, out: Path) -> None:
    """Cluster the week's scored items into stories, judge, gate and slot them (pipeline/ranking). Decisions the
    founder already took this week are kept; a fresh ranking needs a fresh approval."""
    from pipeline.ingestion import covered as cov
    from pipeline.ranking import rank
    from pipeline.ranking.cluster import cluster

    src = out / "pool.json" if (out / "pool.json").exists() else out / "items.json"
    if not src.exists():
        sys.exit(f"{src} not found — run the ingest phase first.")
    items = [NewsItem.from_dict(d) for d in json.loads(src.read_text(encoding="utf-8"))]
    flagged = set(json.loads((out / "flagged.json").read_text(encoding="utf-8"))) if (out / "flagged.json").exists() else set()
    done = cov.recent(cov.STATE, out.name)
    stories = cluster(items, cfg, flagged=flagged, covered=done)
    from pipeline.ranking.picks import add_picks
    stories = add_picks(stories, out.name, cfg, covered=done)     # the founder's own candidates, always on the list
    ranking = rank.build(stories, cfg, out.name, covered=done, previous=rank.load(out.name))
    saved = rank.save(ranking)
    (out / "ranking.md").write_text(rank.to_md(ranking, cfg), encoding="utf-8")
    log.info("Ranking: %d items → %d stories (%s) → %s; report %s", len(items), len(stories), ranking["judge"],
             saved, out / "ranking.md")


def phase_script(cfg: dict, out: Path) -> None:
    from pipeline.scripting.script_engine import ScriptEngine

    items_path = out / "items.json"
    ranking = _ranking(cfg, out)
    if ranking:
        # The episode is written from the ranked stories only, so items.json becomes their articles (the source
        # map, the numbers gate and the legal check all read it). The ingest's own top 30 is kept beside it.
        from pipeline.ranking import rank
        if rank.awaiting_approval(ranking, cfg):
            sys.exit(f"The {out.name} ranking is not approved yet: comment `approve` on its Ranking issue "
                     f"(or set ranking.require_approval: false).")
        if not any(s["slot"] in ("deep", "quick") for s in ranking["stories"]):
            sys.exit(f"The {out.name} ranking has no deep or quick story: promote some with `/story <id> deep because …`.")
        if items_path.exists() and not (out / "items_ingest.json").exists():
            items_path.rename(out / "items_ingest.json")
        items_path.write_text(json.dumps([i.to_dict() for i in rank.slotted_items(ranking)], ensure_ascii=False, indent=2),
                              encoding="utf-8")
        (out / "ranking.md").write_text(rank.to_md(ranking, cfg), encoding="utf-8")
    if not items_path.exists():
        sys.exit(f"{items_path} not found — run the ingest phase first.")
    items = [NewsItem.from_dict(d) for d in json.loads(items_path.read_text(encoding="utf-8"))]

    from pipeline.ingestion import covered as cov
    engine = ScriptEngine(cfg)
    if ranking:
        engine.ranking, engine.ranking_brief = ranking, rank.brief(ranking, cfg)
    engine.covered = cov.recent(cov.STATE, out.name)
    result = engine.run(items, week_label=out.name)
    _write_script_result(cfg, out, result, plan_too=True)
    from pipeline.scripting import council
    council.run_safely(out, cfg, result.script)      # the review panel's verdict → council.md (advisory)
    used = {i for s in result.plan.segments for i in s.item_ids}
    cov.record(cov.STATE, out.name, [i.title for i in items if i.id in used])
    if cfg.get("visuals", {}).get("enabled"):
        script = _directed(cfg, out, result.script)
        from pipeline.video.voicefirst import write_voice_pack
        write_voice_pack(script, cfg, out)          # for the voice-first route (needs the shot markers)
        from pipeline.script_format import count_spoken_words
        _shotlist(cfg, out, script, count_spoken_words(script) / cfg["scripting"]["words_per_minute"] * 60, None)


def _write_script_result(cfg: dict, out: Path, result, plan_too: bool) -> None:
    if plan_too:
        (out / "plan.json").write_text(
            json.dumps(result.plan.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
    from pipeline.script_format import ensure_host_intro
    result.script = ensure_host_intro(result.script, cfg.get("publish", {}).get("host_intro_ar", ""), lang="ar")
    (out / "script.md").write_text(result.script + "\n", encoding="utf-8")
    (out / "critique.json").write_text(json.dumps(result.critique_rounds, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "source_map.md").write_text(result.source_map_md, encoding="utf-8")
    if getattr(result, "rules_md", ""):
        (out / "rules.md").write_text(result.rules_md, encoding="utf-8")
    from pipeline.scripting import legal
    log.info("Legal: %s", legal.write(out, _items(out)))
    from pipeline.video.manual import write_paste_pack
    write_paste_pack(result.script, cfg, out)   # for the manual HeyGen web-app route
    from pipeline.video.voicefirst import write_voice_pack
    write_voice_pack(result.script, cfg, out)   # voice-first route; skipped until the script is directed
    log.info("Quality: critic %s · sources: %s",
             " → ".join(str(r["minimum"]) for r in result.critique_rounds) or "n/a", result.source_stats)
    minutes = result.word_count / cfg["scripting"]["words_per_minute"]
    log.info("Script → %s (%d words ≈ %.1f min; target %d)",
             out / "script.md", result.word_count, minutes, result.target_words)


def _load_week(out: Path):
    from pipeline.scripting.script_engine import EditorialPlan
    for name in ("items.json", "plan.json", "script.md", "critique.json"):
        if not (out / name).exists():
            sys.exit(f"{out / name} not found — run the script phase first.")
    items = [NewsItem.from_dict(d) for d in json.loads((out / "items.json").read_text(encoding="utf-8"))]
    plan = EditorialPlan.model_validate(json.loads((out / "plan.json").read_text(encoding="utf-8")))
    script = (out / "script.md").read_text(encoding="utf-8").rstrip("\n")
    rounds = json.loads((out / "critique.json").read_text(encoding="utf-8"))
    return items, plan, script, rounds


def _items(out: Path) -> list[NewsItem]:
    p = out / "items.json"
    return [NewsItem.from_dict(d) for d in json.loads(p.read_text(encoding="utf-8"))] if p.exists() else []


def _charts(out: Path) -> tuple[dict, str]:
    """(the week's explainer charts, the error when reviewed/<week>/charts.yaml is wrong)."""
    from pipeline.post.charts import ChartError, charts_path, load_charts
    try:
        return load_charts(charts_path(out)), ""
    except ChartError as exc:
        log.warning("Charts: %s", exc)
        return {}, str(exc)


def director_key(cfg: dict, script: str, charts: dict) -> str:
    """What the director's answer depends on: the undirected script, the model, the language, the charts, and the
    director's own instructions (its code and the visual standard), so a change to any of them asks again."""
    import hashlib
    from pipeline.scripting import director as dmod
    v = cfg.get("visuals", {})
    model = v.get("director_model") or cfg["scripting"].get("aux_model", cfg["scripting"]["model"])
    h = hashlib.sha256()
    for part in (script.strip(), str(model), str(cfg.get("language", "ar")), json.dumps(charts, sort_keys=True, default=str),
                 Path(dmod.__file__).read_text(encoding="utf-8"), dmod.STANDARD_PATH.read_text(encoding="utf-8")):
        h.update(part.encode("utf-8") + b"\0")
    return h.hexdigest()[:20]


def _directed(cfg: dict, out: Path, script: str, fresh: bool = False) -> str:
    """The script with shot markers: as written if it has them, otherwise through the director pass.

    2026-12-09: the director's answer is kept by a key of the undirected script (director_cache.yaml in the week's
    folder and on its voice-<week> release), so assemble, voicelisten or post on a hand-edited script that has not
    changed reuse the same shots instead of asking (and paying) again. `fresh` (phase direct) asks again anyway."""
    from pipeline.script_format import is_directed
    if is_directed(script):
        return script
    from pipeline.scripting.director import auto_direct, direct
    from pipeline.video import store
    charts = _charts(out)[0]
    key = director_key(cfg, script, charts)
    cache_f, tag = out / "director_cache.yaml", f"voice-{out.name}"
    cache = store.load(cache_f, tag)
    from pipeline import local
    if not fresh and isinstance(cache.get(key), str) and is_directed(cache[key]):
        log.info("Director: this script was directed before (%s), its shots are kept", key)
        directed = cache[key]
    elif local.on():   # the founder's Mac asks no model: without the kept shots the rule-based ones would differ
        local.stop(f"the director's shots for this script are not kept (director_cache.yaml, key {key}; the script, "
                   "the director's code or the visual standard changed after GitHub's prepare run)", out.name)
    else:
        directed = direct(script, _items(out), cfg, charts=charts)
        if directed != auto_direct(script):   # never keep the rule-based fallback: the next run asks the model again
            cache[key] = directed
            store.save(cache_f, cache, tag)
    (out / "script.md").write_text(directed.rstrip("\n") + "\n", encoding="utf-8")
    return directed


def _shotlist(cfg: dict, out: Path, script: str, duration: float, srt: Path | None,
              hides: list | None = None, face_only: list | None = None) -> list:
    from pipeline.post import visuals
    v = cfg.get("visuals", {})
    shots = visuals.plan(script, duration, srt, cfg["scripting"]["words_per_minute"],
                         max_visual=float(v.get("max_visual_seconds", 12)),
                         min_shot=float(v.get("min_shot_seconds", 1.5)),
                         card_max=float(v.get("max_card_seconds", 5)),
                         corner=bool(v.get("corner", {}).get("enabled", False)),
                         face_mode=str(v.get("face_mode", "normal")),
                         face_keep=float(v.get("face_keep_seconds", 8)), hide=hides,
                         face_only=face_only, chart_min=float(v.get("chart_min_seconds", 6)),
                         chart_max=float(v.get("chart_max_seconds", 10)))
    report = visuals.lint(shots, v)
    from pipeline.post import photos              # variety + generated clips (founder 2026-11-20)
    from pipeline.post.visual_assets import own_clips
    from pipeline.script_format import extract_shots
    marks = extract_shots(script)
    from pipeline.post.charts import marker_problems
    report["warnings"] = list(report.get("warnings", [])) + photos.variety_notes(marks) + \
        marker_problems(marks, *_charts(out))
    titles = {i.id: f"{i.source}: {i.title[:90]}" for i in _items(out)}
    md = visuals.shotlist_md(shots, report, estimated=srt is None, titles=titles)
    pack = photos.generation_pack(marks, own_clips(out))
    (out / "shotlist.md").write_text(md + (f"\n\n## Generated clips to make\n\n{pack}\n" if pack else ""), encoding="utf-8")
    (out / "shotlist.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("Shot list: face %.0f%%, %d shots, %d warnings", report["face_share"] * 100, report["shots"], len(report["warnings"]))
    return shots


def phase_score(cfg: dict, out: Path) -> None:
    """Score the script as it stands (critic + source map), without rewriting it.

    Reads reviewed/<week>/script.md when present, so a hand-edited script is what gets scored."""
    from pipeline.scripting.script_engine import ScriptEngine

    if _no_script_run(out):
        return audit_explainer(cfg, out)
    items, plan, script, rounds = _load_week(out)
    reviewed = ROOT / "reviewed" / out.name / "script.md"
    if reviewed.exists():
        script = reviewed.read_text(encoding="utf-8").rstrip("\n")
        log.info("Scoring the reviewed script %s", reviewed)
    result = ScriptEngine(cfg).score(plan, script, items, rounds, week=out.name)
    _write_script_result(cfg, out, result, plan_too=False)


def _no_script_run(out: Path) -> bool:
    """An explainer: written outside the weekly script phase, so its plan names no segments."""
    plan = out / "plan.json"
    return plan.exists() and not json.loads(plan.read_text(encoding="utf-8")).get("segments")


def audit_explainer(cfg: dict, out: Path, client=None) -> dict:
    """The source map and the legal flags of an Arabic explainer, and nothing else (2026-12-29).

    No Arabic explainer had ever been audited: phase score wants critique.json and a weekly plan, would have checked
    the script against no sources (its plan names none), and would have added the host line to an approved script.
    Checked against every item in items.json, as the English editions are. The script is only read."""
    from pipeline.budget import anthropic_client
    from pipeline.scripting import legal, second_look, translate
    from pipeline.scripting import source_map as smap_mod

    reviewed = ROOT / "reviewed" / out.name / "script.md"
    script = (reviewed if reviewed.exists() else out / "script.md").read_text(encoding="utf-8").rstrip("\n")
    items = _items(out)
    if not items:
        sys.exit(f"{out / 'items.json'} not found or empty: there is nothing to check the script against.")
    sources = translate._sources(json.loads((out / "plan.json").read_text(encoding="utf-8")), items, script)
    scfg = cfg["scripting"]
    sents, smap = smap_mod.build(script, sources, scfg.get("aux_model", scfg["model"]),
                                 client or anthropic_client(max_retries=4), lang="ar", second=second_look.options(cfg))
    (out / "source_map.md").write_text(smap_mod.render_md(sents, smap, sources), encoding="utf-8")
    stats = smap_mod.stats(smap)
    log.info("Sources: %s (checked against %d items)", stats, len(sources))
    log.info("Legal: %s", legal.write(out, items))
    return stats


def phase_polish(cfg: dict, out: Path) -> None:
    """Apply the last critique's fixes to the existing script and score it again (no regeneration)."""
    from pipeline.scripting.script_engine import ScriptEngine

    items, plan, script, rounds = _load_week(out)
    (out / f"script.before-polish-{len(rounds)}.md").write_text(script + "\n", encoding="utf-8")
    result = ScriptEngine(cfg).polish(plan, script, items, rounds, week=out.name)
    _write_script_result(cfg, out, result, plan_too=False)


def _sources_gate(out: Path, phase: str, warn_only: bool = False) -> None:
    """No render or import while the week's source map shows unsourced claims (review Tier 1 #8)."""
    from pipeline.scripting import legal
    from pipeline.scripting.source_map import gate
    ok, msg = gate(out)
    if ok:
        (log.warning if "not audited" in msg else log.info)("Sources: %s", msg)
        ok, msg = legal.gate(out)          # legal flags (founder 2026-11-20) gate the same phases
        if ok:
            (log.warning if "not checked" in msg else log.info)("Legal: %s", msg)
            return
    if warn_only:
        log.warning("Sources (dry run, not blocking): %s", msg)
        return
    sys.exit(f"phase {phase}: {msg}")


def phase_video(cfg: dict, out: Path, dry_run: bool, resume_id: str | None) -> None:
    from pipeline.video.engine import resume_video, run_video

    if resume_id:
        # Accept either the bare ID or the "provider:id" line from talking_head.job.txt.
        # A render already paid for is collected; the gate applies to new renders.
        resume_video(resume_id.split(":", 1)[-1], cfg, out)
        return
    _sources_gate(out, "video", warn_only=dry_run)

    script_path = out / "script.md"
    if not script_path.exists():
        sys.exit(f"{script_path} not found — run the script phase first.")
    plan_path = out / "plan.json"
    title = json.loads(plan_path.read_text(encoding="utf-8"))["episode_title_ar"] if plan_path.exists() else out.name

    # Reads script.md from disk, so any manual edits made during review are what gets rendered.
    path = run_video(script_path.read_text(encoding="utf-8"), title, cfg, out, dry_run=dry_run)
    if path:
        log.info("Phase 3 done → %s", path)


def _repair_speech(cfg: dict, out: Path, video: Path, spoken: str):
    """Re-voice the phrases the render got wrong (post/repair.py). Returns (video, face-hide spans,
    heard words or None). The original talking_head.mp4 is left untouched so the edit can re-run."""
    if not cfg.get("post", {}).get("repair", {}).get("enabled", True):
        return video, [], None
    from pipeline.post import repair
    from pipeline.post.subtitles import transcribe_words
    plan = repair.load_voice(ROOT / "reviewed" / out.name)
    if plan is None:
        return video, [], None
    src = out / "talking_head.source.txt"
    if src.exists() and src.read_text(encoding="utf-8").startswith("voice-first"):
        log.info("Voice-first or own-voice recording: no speech repair (repairs.yaml is for avatar renders)")
        for stale in ("repairs.md", "repairs.json"):   # an earlier avatar run's report must not be posted again
            (out / stale).unlink(missing_ok=True)
        return video, [], None
    if plan["render"] and src.exists() and plan["render"] not in src.read_text(encoding="utf-8"):
        log.warning("repairs.yaml is for render %s, not this one; no speech repair", plan["render"])
        return video, [], None
    heard = transcribe_words(video)
    repairs, skipped = repair.find(spoken, heard, cfg, plan["fix"])
    for r in repairs:
        # Nothing left to say (a dropped gloss): cut it to a short pause, no clip needed.
        r.audio = plan["voice"].get(repair.key(r.say), "") or ("" if repair.key(r.say) else "silence:0.15")
    (out / "repairs.json").write_text(json.dumps([vars(r) for r in repairs], ensure_ascii=False, indent=2),
                                      encoding="utf-8")
    fps = int(cfg.get("visuals", {}).get("fps", 30))
    video, hides, heard = repair.apply(video, repairs, heard, out, fps)
    (out / "repairs.md").write_text(repair.report_md(repairs, skipped), encoding="utf-8")
    log.info("Speech repair: %d found, %d re-voiced, %d left", len(repairs), sum(1 for r in repairs if r.audio), len(skipped))
    return video, hides, heard


def _dur(path: Path) -> float:
    from pipeline.post.edit import duration
    return duration(path)


def _check_length(stage: str, path: Path, expected: float, tolerance: float = 1.5) -> None:
    """Every stage must keep the programme's length. W45 (2026-11-07) came out 6:21 instead of ~9:20
    with no error anywhere; a short stage now stops the run and says which one."""
    got = _dur(path)
    log.info("Length check — %s: %.1f s (expected %.1f s)", stage, got, expected)
    if got < expected - tolerance:
        sys.exit(f"{stage} is {got:.1f} s, expected {expected:.1f} s: the edit lost {expected - got:.1f} s "
                 f"({path.name}). Not publishing a truncated episode.")


def _breaking(out: Path) -> dict | None:
    """reviewed/<id>/breaking.yaml marks a breaking-news Short (founder 2026-11-18: a Short goes out within a
    couple of hours of the news; the weekly episode carries the fuller story on Sunday). Its keys: title,
    end_text, outro (a wav under assets/)."""
    f = ROOT / "reviewed" / out.name / "breaking.yaml"
    if not f.exists():
        return None
    import yaml
    data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
    if data.get("outro"):
        data["outro"] = str(ROOT / data["outro"])
    return data


def phase_post(cfg: dict, out: Path, shorts_arg: str | None) -> None:
    from pipeline.post.subtitles import run_post
    from pipeline.script_format import spoken_text

    video = out / "talking_head.mp4"
    if not video.exists():
        sys.exit(f"{video} not found — run the video phase first.")
    shorts = [tuple(map(float, s.split("-"))) for s in shorts_arg.split(",")] if shorts_arg else []
    script = (out / "script.md").read_text(encoding="utf-8")
    from pipeline.post import repair
    plan = repair.load_voice(ROOT / "reviewed" / out.name)
    if plan and plan["correct"]:
        script = repair.apply_corrections(script, plan["correct"])
        (out / "script.md").write_text(script, encoding="utf-8")
    from pipeline.post.subtitles import burn_in
    from pipeline.timing import TIMER
    with TIMER.stage("captions (Whisper + script alignment)"):
        video, hides, heard = _repair_speech(cfg, out, video, spoken_text(script))
        result = run_post(video, spoken_text(script), out, [], burn=False, heard=heard)   # Shorts: post/shorts.py below
    base, skip, accents, on_screen = video, [], [], []
    if cfg.get("visuals", {}).get("enabled"):
        # The premium cut (config/visual_standard.md): face for ~a quarter, visuals for the rest.
        from pipeline.post import edit, visual_assets
        script = _directed(cfg, out, script)
        from pipeline.video.voicefirst import face_spans
        with TIMER.stage("visuals (stock, photos, cards)"):
            shots = _shotlist(cfg, out, script, edit.duration(video), result["srt"], hides, face_spans(out))
            clips, _ = visual_assets.build(shots, _items(out), cfg, out)
        from pipeline.post.audio import section_times
        with TIMER.stage("edited cut"):
            base = edit.compose(video, shots, clips, cfg, out,
                                sections=section_times(script, result["srt"], cfg["scripting"]["words_per_minute"]))
        skip = [(s.start, s.end) for n, s in enumerate(shots) if n in clips and s.kind in ("number", "title", "source", "timeline", "map",
                                                                                          "list", "gulfmap")]
        on_screen = [(s.start, s.end) for n, s in enumerate(shots) if n not in clips]     # the presenter himself
        accents = [s.start for n, s in enumerate(shots) if n in clips and s.kind in ("number", "title") and s.start > 1.0]
        _check_length("edited cut", base, edit.duration(video))
    brk = _breaking(out)
    # The Arabic twin of a breaking Short (founder 2026-12-06): the voice is Ammani, the captions read on screen are
    # MSA (reviewed/<week>/captions_msa.txt), each line's MSA over that line's time in the voiced captions.
    cap_srt = result["srt"]
    from pipeline import breaking_ar
    # A hand-made Arabic Short (2027-01-02) gets the same when its folder holds that file.
    has_msa = (ROOT / "reviewed" / out.name / "captions_msa.txt").exists()
    if brk and (breaking_ar.is_twin(out.name) or has_msa) and cap_srt:
        cap_srt = breaking_ar.msa_srt(cap_srt, (out / "script.md").read_text(encoding="utf-8"),
                                      ROOT / "reviewed" / out.name, out / "subtitles.msa.srt")
        log.info("Captions in MSA: %s", cap_srt.name)
    # A breaking Short is cut from the edit before the labels (it has its own title band), so it skips them.
    labels: list = []
    ov = cfg.get("post", {}).get("overlays", {})
    if ov.get("enabled", True) and not brk:
        from pipeline.post import overlays as overlays_mod
        from pipeline.video.voicefirst import face_spans as _faces
        with TIMER.stage("cue cards"):
            if ov.get("one_pass", True):
                # 2026-11-30: the labels go on in the final pass (one full-length encode fewer, 13 minutes at 4K)
                labels = overlays_mod.plan_overlays(base, script, cfg, out, result["srt"], _faces(out), skip, on_screen)
            else:
                base = overlays_mod.run_overlays(base, script, cfg, out, result["srt"], face=_faces(out), skip_spans=skip,
                                                 on_screen=on_screen)
                _check_length("with cue cards", base, _dur(video))
    # Final audio (music bed, whooshes, loudness) and the sting, then the one high-quality encode.
    from pipeline.post import audio
    with TIMER.stage("audio master (music, sting, loudness)"):
        sting = None if brk else audio.sting_plan(cfg, script, result["srt"], base, ROOT)
        mix = audio.master(base, out / "final_audio.wav", cfg, out / "audio",
                           insert=sting, cuts=audio.section_times(script, result["srt"], cfg["scripting"]["words_per_minute"]),
                           accents=accents)
    from pipeline.post import packaging, shorts as shorts_mod
    tail = None if brk else packaging.end_card(cfg, out)   # 15 s branded end card (post.end_card), no captions over it
    post_cfg = cfg.get("post", {})
    up = int(post_cfg.get("upload_height", 0) or 0)
    big, master = None, None
    if up > int(cfg.get("visuals", {}).get("height", 1080)) and not brk:
        # The file for YouTube: the finished cut scaled up (founder 2026-11-13: at least 4K). YouTube gives a
        # 4K upload its better codec and bitrate; the detail is still what the 1080p sources hold.
        # W46-en: two edits in a row died at about two hours, the second with "the hosted runner lost
        # communication" (starved of memory, CPU or disk). The working folders go first, and the 4K encoder
        # runs on a lighter preset with a short look-ahead (YouTube re-encodes the upload; crf 18 keeps the
        # quality). 2026-11-21: it is written in the same pass as the 1080p cut (post/subtitles.burn_in).
        import shutil
        for tmp in ("segments", "visuals", "repair"):      # audio/ and endcard/ are still read below
            shutil.rmtree(out / tmp, ignore_errors=True)
        log.info("Before the final pass: %.1f GB free on disk", shutil.disk_usage(out).free / 1e9)
        big = out / f"final_{up}p.mp4"
        master = (big, up, str(post_cfg.get("upload_preset", "superfast")))
    extra = (audio.duration_of(sting[1]) if sting else 0) + (audio.duration_of(tail) if tail else 0)

    enc = dict(audio=mix, insert=sting, tail=tail, master=master, preset=str(post_cfg.get("final_preset", "veryfast")),
               crf=int(post_cfg.get("final_crf", 16)))

    def final_pass(src: Path, cards: list, whole: bool = False) -> Path:
        dest = out / "final_subtitled.mp4"
        if post_cfg.get("segment_render", True) and not whole:
            # Founder 2026-11-22: a review change re-makes only the segment it touches. The final cut is made in
            # pieces at the section starts; a piece unchanged since the week's last final is copied from it.
            from pipeline.post import pieces
            try:
                cuts = audio.section_times(script, result["srt"], cfg["scripting"]["words_per_minute"])
                return pieces.render(src, cap_srt, dest, cuts=cuts, cards=cards or None, **enc)["final"]
            except Exception as e:  # noqa: BLE001 — the one-pass encode below is the proven path
                log.warning("Segment render failed (%s); encoding the final cut in one pass", e)
        (out / "final_pieces.json").unlink(missing_ok=True)    # no record may point at a one-pass final
        return burn_in(src, cap_srt, dest, cards=cards or None, **enc)
    with TIMER.stage("final pass (labels, captions, sting, end card)"):
        result["final"] = final_pass(base, labels)
        if labels:
            # The checks the separate label pass made (W46-en: frames lost at the joins, labels gone after the
            # first presenter clip). If the one pass fails either, the labels get their own pass as before.
            from pipeline.post.smoke import one_pass_fault
            why = one_pass_fault(base, result["final"], labels,
                                 (sting[0], audio.duration_of(sting[1])) if sting else None, extra)
            if why:
                log.warning("One-pass final cut: %s; laying the labels in their own pass instead", why)
                base = overlays_mod.overlay(base, labels, out / "with_cards.mp4", enc=overlays_mod.intermediate(cfg))
                _check_length("with cue cards", base, _dur(video))
                result["final"] = final_pass(base, [], whole=True)
    _check_length("final (programme + sting + end card)", result["final"], _dur(video) + extra)
    if big:
        import shutil
        log.info("After the final pass: %.1f GB free on disk", shutil.disk_usage(out).free / 1e9)
        _check_length(f"{up}p upload master", big, _dur(result["final"]))
    sting_span = (sting[0], audio.duration_of(sting[1])) if sting else None
    if sting:   # the captions as they sit in the final cut (for a caption-track upload)
        audio.shift_srt(result["srt"], sting[0], sting_span[1], out / "subtitles.final.srt")
    try:   # every stock clip at its place in the final cut, named by id (founder reviews block clips by id)
        from pipeline.post.stock_sheet import write_stock_sheet
        write_stock_sheet(out, result["final"], sting_span)
    except Exception as e:  # noqa: BLE001 — a review aid; never sinks the episode
        log.warning("Stock contact sheet failed: %s", e)
    # The YouTube package: chapters' timeline, thumbnail, native vertical Shorts (from the edit, pre-sting).
    packaging.write_timeline(out, script, result["srt"], cfg, sting_span,
                             audio.duration_of(tail) if tail else None, audio.duration_of(result["final"]))
    if cfg.get("visuals", {}).get("enabled") and cfg.get("visual_check", {}).get("enabled", True):
        with TIMER.stage("visual check (a frame of every shot, looked at)"):
            _visual_check(cfg, out, result["final"], shots, clips, result["srt"], sting_span)
    try:
        if not brk:
            with TIMER.stage("thumbnails"):
                packaging.render_thumbnail(out, cfg, talking_head=out / "talking_head.mp4")
    except Exception as e:  # noqa: BLE001 — a thumbnail must not sink the episode
        log.warning("Thumbnail failed: %s", e)
    try:
        if brk:   # the whole cut is the Short
            shorts = [(0.0, round(edit_len - 0.05, 2))] if (edit_len := _dur(out / "edited.mp4" if (out / "edited.mp4").exists() else base)) else []
        # From the edit before the lower-thirds: a Short has its own title band, and the episode's topic chips
        # and question cards from the neighbouring story leaked into its first second (W45 clip 3).
        clean_cut = out / "edited.mp4" if (out / "edited.mp4").exists() else base
        with TIMER.stage("shorts"):
            result["shorts"] = shorts_mod.build(clean_cut, script, cap_srt, shorts, cfg, out, sting=sting_span,
                                                breaking=brk)
        if brk and base != video:     # TikTok's own full-screen cut (founder 2026-12-31), from the same shots
            from pipeline.post import tiktok_cut
            with TIMER.stage("shorts: the TikTok cut"):
                tiktok_cut.add(result["shorts"], clean_cut, cap_srt, shots, clips, cfg, out)
    except Exception as e:  # noqa: BLE001
        log.warning("Shorts failed: %s", e)
    import shutil  # intermediates are as large as the video itself; keep the artifact lean
    (out / "talking_head.repaired.mp4").unlink(missing_ok=True)
    if mix:
        mix.unlink(missing_ok=True)
    for tmp in ("segments", "visuals", "repair", "audio", "endcard"):
        shutil.rmtree(out / tmp, ignore_errors=True)
    TIMER.write(out / "timings.json")
    log.info("Phase 4 done → %s (similarity %.2f, %d shorts)", result["final"], result["similarity"], len(result["shorts"]))
    from pipeline.post import visual_check        # last, so a held preview still leaves every file to look at
    ok, msg = visual_check.gate(out, ROOT, str(cfg.get("post", {}).get("visual_gate", "warn")))
    (log.info if ok and "flagged" not in msg and "did not run" not in msg else log.warning)("Visual gate: %s", msg)
    if not ok:
        sys.exit(f"phase post: {msg}")


def _visual_check(cfg: dict, out: Path, final: Path, shots: list, clips: dict, srt: Path | None, sting) -> None:
    """A frame of every shot, looked at beside its line (post/visual_check.py). Never sinks the edit: a check
    that fails to run is written down as not run, and the gate at the end of the phase reads that."""
    from pipeline.post import visual_check, visuals
    from pipeline import budget
    try:
        client = None
        if os.environ.get("ANTHROPIC_API_KEY"):
            client = budget.anthropic_client(max_retries=4)
        visual_check.check(out, Path(final), shots, clips, visuals.read_srt(srt), cfg, client,
                           str(cfg.get("language", "ar")), sting=sting)
    except Exception as e:  # noqa: BLE001
        budget.reraise_billing(e)   # 2026-12-09: no credit is not "the check did not run": the run fails, loudly
        log.warning("Visual check failed: %s", e)
        (out / "visual_check.json").write_text(json.dumps(
            {"ran": False, "why": f"the check crashed: {str(e)[:200]}", "shots": len(shots), "flags": [],
             "unchecked": []}), encoding="utf-8")


def phase_shorts(cfg: dict, out: Path) -> None:
    """Rebuild only the vertical clips from the finished edit (with_cards.mp4), minutes instead of the full edit."""
    from pipeline.post import audio, shorts as shorts_mod
    base, srt = out / "edited.mp4", out / "subtitles.srt"
    if not base.exists():
        base = out / "with_cards.mp4"
    if not base.exists():
        sys.exit(f"{base} not found — run assemble or post first.")
    script = (out / "script.md").read_text(encoding="utf-8")
    sting = audio.sting_plan(cfg, script, srt if srt.exists() else None, base, ROOT)
    span = (sting[0], audio.duration_of(sting[1])) if sting else None
    made = shorts_mod.build(base, script, srt if srt.exists() else None, [], cfg, out, sting=span)
    log.info("Shorts rebuilt: %d", len(made))
    try:   # the thumbnail too: its text can change after the edit (reviewed/<week>/meta.yaml)
        from pipeline.post import packaging
        packaging.render_thumbnail(out, cfg, talking_head=out / "talking_head.mp4")
    except Exception as e:  # noqa: BLE001
        log.warning("Thumbnail failed: %s", e)


def phase_import(cfg: dict, out: Path, video_ref: str | None) -> None:
    """Manual route: bring in a video rendered in HeyGen's web app, then run post-production."""
    from pipeline.video.manual import import_video

    if not video_ref:
        sys.exit("phase import needs --video-url (a HeyGen video ID or link, Drive, Dropbox or direct MP4 URL)")
    if not (out / "script.md").exists():
        sys.exit(f"{out / 'script.md'} not found — the week needs its script for subtitles and cue cards.")
    _sources_gate(out, "import")
    import_video(video_ref, out)
    phase_post(cfg, out, None)


def phase_direct(cfg: dict, out: Path) -> None:
    """Run the director on the week's approved script and write the shot list, before any video exists."""
    from pipeline.script_format import count_spoken_words
    if not (out / "script.md").exists():
        sys.exit(f"{out / 'script.md'} not found — run the script phase first.")
    from pipeline.script_format import strip_shots
    # Always a fresh plan: an earlier one (perhaps the rule-based fallback) is discarded.
    script = _directed(cfg, out, strip_shots((out / "script.md").read_text(encoding="utf-8"), keep_titles=True),
                       fresh=True)
    from pipeline.video.voicefirst import write_voice_pack
    write_voice_pack(script, cfg, out)
    _shotlist(cfg, out, script, count_spoken_words(script) / cfg["scripting"]["words_per_minute"] * 60, None)


def _face_words_from_style(cfg: dict, out: Path) -> None:
    """reviewed/<week>/speech.yaml `face_words_max`: the most words one face chunk holds this week, set before the
    voice pack is cut (founder 2026-12-15: his personal view, about 60 words, on camera; the channel's 32 cut it at
    11 s and the rest fell back to the house animation)."""
    import yaml
    f = ROOT / "reviewed" / out.name / "speech.yaml"
    words = (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("face_words_max") if f.exists() else None
    if words:
        cfg.setdefault("video", {}).setdefault("voicefirst", {})["face_words_max"] = float(words)


def _timing_from_style(cfg: dict, style: dict) -> None:
    """The timing keys of reviewed/<week>/speech.yaml shape the edit, not the speech: moved into the settings and
    out of `style`. lead_in / lead_out (founder 2026-11-25, the trailer's start), music_fade_in, and tempo (founder
    2026-12-13, W50: "speed up the narration by 1.2"; pitch kept, nothing voiced again), which wins over the
    channel's tempo in this week's language."""
    vf = cfg["video"].setdefault("voicefirst", {})
    for k in ("lead_in", "lead_out"):
        if k in style:
            vf[k] = float(style.pop(k))
    for k in ("open_clip", "open_seconds"):     # the cinematic opening shot, per week (founder 2026-12-13)
        if k in style:
            vf[k] = style.pop(k)
    if "tempo" in style:
        vf[f"tempo_{cfg.get('language', 'ar')}"] = float(style.pop("tempo"))
    if "tempo_short" in style:      # a Short the founder heard and approved at this pace (2027-01-02): it plays so throughout
        vf[f"tempo_short_{cfg.get('language', 'ar')}"] = float(style.pop("tempo_short"))
        vf["pace_short_ends"] = 1.0
    if "min_shot_seconds" in style:  # a Short's quick line keeps its own picture (2027-01-02: 2.8 s of printer was folded into a card)
        cfg.setdefault("visuals", {})["min_shot_seconds"] = float(style.pop("min_shot_seconds"))
    if "face_words_max" in style:   # a longer face passage for one week (founder 2026-12-15: his view on camera)
        vf["face_words_max"] = float(style.pop("face_words_max"))
    if "lift" in style:             # {chunk id: dB}: a line that fades next to its neighbour (founder 2027-01-02, W53's goodbye)
        vf["lift"] = {str(k): float(v) for k, v in (style.pop("lift") or {}).items()}
    if "hush" in style:             # {chunk id: [from, to]}: seconds of its recording to silence (founder 2027-01-02, a laugh)
        vf["hush"] = {str(k): [float(x) for x in v] for k, v in (style.pop("hush") or {}).items()}
    if "music_fade_in" in style:
        cfg.setdefault("post", {}).setdefault("audio", {})["music_fade_in"] = float(style.pop("music_fade_in"))


def phase_voicepack(cfg: dict, out: Path) -> None:
    """Voice-first route, step 1: the speech chunks of the directed script (voice_pack.md)."""
    from pipeline.video.voicefirst import write_voice_pack
    if not (out / "script.md").exists():
        sys.exit(f"{out / 'script.md'} not found — run the script phase first.")
    write_voice_pack(_directed(cfg, out, (out / "script.md").read_text(encoding="utf-8")), cfg, out)


def _numbers_gate(cfg: dict, out: Path) -> None:
    """Every figure on screen is checked a second time, mechanically (scripts/number_check.py)."""
    mode = str(cfg.get("post", {}).get("numbers_gate", "warn"))
    script = out / "script.md"
    if mode == "off" or not script.exists():
        return
    from scripts.number_check import approved_text, check, source_text
    ok = ROOT / "reviewed" / out.name / "numbers_ok.txt"
    cleared = ok.read_text(encoding="utf-8") if ok.exists() else ""
    cited = source_text(out / "items.json") + "\n" + approved_text(ROOT / "reviewed" / out.name)
    bad = [b for b in check(script.read_text(encoding="utf-8"), cited)
           if b.split(":")[-1].split()[0] not in cleared.split()]
    for b in bad:
        log.warning("On-screen figure: %s", b)
    if bad and mode == "block":
        sys.exit("phase assemble: on-screen figures failed the second check (see above). Fix the script, or "
                 f"name each figure in {ok.relative_to(ROOT)} with the source that carries it.")


def _shot_gate(cfg: dict, out: Path) -> None:
    """The shot list is checked before anything is voiced or rendered (founder 2026-12-12: the hand-written GITEX
    wrap-up skipped the director and rendered as cards and filler; pipeline/post/shot_gate.py)."""
    mode = str(cfg.get("post", {}).get("shot_gate", "block"))
    script = out / "script.md"
    if mode == "off" or not script.exists():
        return
    from pipeline.post.shot_gate import advice, faults
    for tip in advice(script.read_text(encoding="utf-8")):
        log.warning("Shot list (advice): %s", tip)
    bad = faults(script.read_text(encoding="utf-8"), cfg)
    for b in bad:
        log.warning("Shot list: %s", b)
    ok = ROOT / "reviewed" / out.name / "visuals_ok.txt"
    if bad and mode == "block" and not (ok.exists() and ok.read_text(encoding="utf-8").strip()):
        sys.exit("phase assemble: the shot list is not ready to render (see above). Fix reviewed/"
                 f"{out.name}/script.md, or write the founder's reason to keep it in {ok.relative_to(ROOT)}.")


def phase_assemble(cfg: dict, out: Path, check_only: bool = False, listen_only: bool = False,
                   prepare_only: bool = False) -> None:
    """Voice-first route, step 3: speech chunks + face videos (reviewed/<week>/voice.yaml) →
    talking_head.mp4, then post-production. `listen_only` (phase voicelisten): the voice step alone, and the
    lines voiced again as one audio file to hear before any video is made. `prepare_only` (phase prepare): the voice
    and the face clips bought and kept, the stock answers recorded, and no picture made (pipeline/local.py)."""
    from pipeline.video import voicefirst
    import hashlib
    src = hashlib.sha256((out / "script.md").read_bytes()).hexdigest() if (out / "script.md").exists() else ""
    stamp = out / "voice_pack.src"   # the script the pack was cut from: a changed script gets a new pack
    _face_words_from_style(cfg, out)  # the pack is cut with this week's face length
    # No stamp: the pack came from a script or score run, so the script may have been edited since (W53, 2027-01-01:
    # two lines reworded after the score run were voiced in their old words).
    if not (out / "voice_pack.json").exists() or not stamp.exists() or stamp.read_text().strip() != src:
        phase_voicepack(cfg, out)
        stamp.write_text(hashlib.sha256((out / "script.md").read_bytes()).hexdigest() + "\n")
    _sources_gate(out, "assemble")
    _numbers_gate(cfg, out)
    from pipeline import breaking_ar
    twin = breaking_ar.is_twin(out.name) and bool(_breaking(out))
    if not listen_only and not _breaking(out):   # a listen run renders nothing; Shorts are a handful of shots
        _shot_gate(cfg, out)
    if twin:   # the MSA captions must fit the script before any credit is spent (founder 2026-12-06)
        why = breaking_ar.caption_fault((out / "script.md").read_text(encoding="utf-8"), ROOT / "reviewed" / out.name)
        if why:
            sys.exit(f"phase assemble: {why}. Nothing was voiced or rendered.")
    voice = ROOT / "reviewed" / out.name / "voice.yaml"
    chunks = json.loads((out / "voice_pack.json").read_text(encoding="utf-8"))["chunks"]
    from pipeline.video import listen
    voiced_before = listen.read(voice if voice.exists() else out / "voice.yaml")
    # Optional delivery for this folder only (founder 2026-11-25: the trailer "much more excited"):
    # reviewed/<week>/speech.yaml with tag (an audio tag such as excited), speed, pitch_variance.
    import yaml
    style_file = ROOT / "reviewed" / out.name / "speech.yaml"
    style = (yaml.safe_load(style_file.read_text(encoding="utf-8")) or {}) if style_file.exists() else None
    if style:   # the timing keys in the same file shape the edit, not the speech (founder 2026-11-25: the trailer's start)
        _timing_from_style(cfg, style)
    h_ = cfg["video"]["heygen"]
    if (cfg.get("language") == "en" and not (style or {}).get("voice_id") and h_.get("voice_id_en")
            and h_.get("voice_id_en") != h_.get("voice_id_en_before")):
        # The voice is part of what a line was voiced with: after a change of voice (founder 2026-12-04, the clean
        # voice everywhere) a line kept from the old voice would sit beside new ones, so every line is voiced again.
        style = {**(style or {}), "voice_id": h_["voice_id_en"]}
    if not voice.exists() and (out / "voice.yaml").exists():
        from pipeline.video.tts import is_current
        if is_current(out / "voice.yaml", chunks, style, cfg, names=heygen_names(out, cfg, style)):
            voice = out / "voice.yaml"      # voiced automatically on an earlier run, same text
        else:
            log.info("The script changed since the last automatic voice: voicing it again")
    # reviewed/<week>/speech.yaml `provider: elevenlabs` voices one week with ElevenLabs (founder 2026-12-05: the
    # Arabic edition and the Arabic evergreens in the trained voice), whatever video.voice_provider says.
    provider = (style or {}).get("provider") or cfg["video"].get("voice_provider")
    from pipeline import local
    # On the founder's Mac (no keys, 2026-12-11) the provider decides as it does on GitHub; a key is only asked for
    # when something must be bought (tts / eleven_tts / faces), and there the local render stops instead.
    eleven = provider == "elevenlabs" and (os.environ.get("ELEVENLABS_API_KEY") or local.on())
    if twin and not voice.exists() and not eleven:
        # The Arabic twin is the founder's trained voice or nothing: no silent fall-back to the HeyGen Arabic clone.
        sys.exit("phase assemble: the Arabic twin is voiced only through ElevenLabs (reviewed/<week>/speech.yaml "
                 "provider: elevenlabs, and ELEVENLABS_API_KEY). Nothing was voiced or rendered.")
    hand_made = voice == ROOT / "reviewed" / out.name / "voice.yaml" and voice.exists()
    heygen_key = bool(os.environ.get("HEYGEN_API_KEY") or local.on())
    faces_on = bool(not listen_only and not hand_made and cfg["video"]["heygen"].get("auto_faces") and heygen_key)
    heygen_voice = bool(not voice.exists() and not eleven and heygen_key)
    if faces_on or heygen_voice:   # founder 2026-12-09: the whole HeyGen bill is checked before anything is bought
        from pipeline import budget
        try:
            _heygen_preflight(cfg, out, chunks, style, heygen_voice, bool(eleven), faces_on)
        except budget.BudgetStop as exc:
            sys.exit(f"phase assemble: {exc}")
    if not voice.exists() and eleven:   # founder 2026-11-26: narration from ElevenLabs, HeyGen only for the faces
        from pipeline.video.eleven_tts import voice_week as eleven_week
        from pipeline.script_format import latin_name_map   # founder 2026-12-06: names in Latin for this voice
        names = latin_name_map((out / "script.md").read_text(encoding="utf-8")) if (out / "script.md").exists() else {}
        voice = eleven_week(chunks, cfg, out / "voice.yaml", out.name, style=style, names=names)
        log.info("Voice step done automatically through ElevenLabs → %s", voice)
    if not voice.exists():
        if not heygen_key:
            sys.exit(f"{voice} not found — make the speech and face videos from voice_pack.md first.")
        from pipeline.video.tts import voice_week   # no one in the loop: voice it through the HeyGen API
        voice = voice_week(chunks, cfg, out / "voice.yaml", style=style, names=heygen_names(out, cfg, style))
        log.info("Voice step done automatically → %s", voice)
    if listen_only:
        if voice == out / "voice.yaml" and cfg["video"]["heygen"].get("auto_faces") and os.environ.get("HEYGEN_API_KEY") \
                and cfg["video"]["heygen"].get("face_image"):
            # 2026-12-11: a face line whose clip an earlier episode bought (voice-shared) takes that clip's own audio
            # in the render (faces.face_week); it is taken now, so the listen file plays what the render will keep.
            from pipeline.video import faces
            repo = os.environ.get("GITHUB_REPOSITORY", "wisamk-ctrl/ai-youtube-pipeline")
            base = f"https://raw.githubusercontent.com/{repo}/main"
            faces.adopt_shared_file(voice, chunks, cfg, base)
            import yaml
            from pipeline.video import face_orders
            secs = faces.pending_seconds(yaml.safe_load(voice.read_text(encoding="utf-8")) or {}, chunks, cfg, base, voice)
            # What to ask the founder for with the narration (2026-12-28): every spend of plan credits needs a yes.
            log.info("Face clips still to make: %.0f s, about %d HeyGen plan credits or $%.2f from the prepaid wallet",
                     secs, face_orders.credits(secs), faces.cost(secs, cfg, out.name))
        _voice_listen(out, voiced_before, listen.read(voice), chunks)
        return
    if voice == out / "voice.yaml" and cfg["video"]["heygen"].get("auto_faces") and heygen_key:
        # No one in the loop: the presenter clips too, through the HeyGen API (pipeline/video/faces.py). Only for a
        # voice file made automatically; one committed under reviewed/ is used exactly as it is.
        from pipeline.video import faces
        repo = os.environ.get("GITHUB_REPOSITORY", "wisamk-ctrl/ai-youtube-pipeline")
        try:
            made = faces.face_week(voice, chunks, cfg, f"https://raw.githubusercontent.com/{repo}/main")
        except faces.WalletShort as exc:
            sys.exit(f"phase assemble: {exc}")
        log.info("Face clips made automatically: %s", ", ".join(made) or "none needed")
    if cfg.get("visuals", {}).get("require_face"):
        import yaml
        faceless = voicefirst.missing_faces(yaml.safe_load(voice.read_text(encoding="utf-8")) or {}, chunks)
        if faceless:
            sys.exit(f"phase assemble: no presenter video for {', '.join(faceless)} (founder 2026-11-20: the face is "
                     f"shown in every episode). Make the face clips from voice_pack.md and add them to {voice}, "
                     f"or set visuals.require_face: false for this run.")
    try:
        entries = voicefirst.load_voice(voice, chunks)
    except ValueError as exc:
        sys.exit(f"phase assemble: {exc}")
    if prepare_only:   # phase prepare: everything bought and kept; the picture is made elsewhere (the founder's Mac)
        _prepare_rest(cfg, out)
        return
    from pipeline.script_format import spoken_text
    spoken = spoken_text((out / "script.md").read_text(encoding="utf-8"))
    read = ROOT / "reviewed" / out.name / "read_script.md"
    if read.exists():   # the own-voice edit follows what the founder read from (names as said, no glosses)
        from pipeline.video.guided import reading_text
        spoken = reading_text(read.read_text(encoding="utf-8")) or spoken
    if check_only:
        try:
            voicefirst.voice_check(entries, cfg, out, spoken)
        except ValueError as exc:
            sys.exit(f"phase voicecheck: {exc}")
        return
    from pipeline.timing import TIMER
    with TIMER.stage("talking head (voice + face chunks)"):
        voicefirst.assemble(entries, voicefirst.for_short(cfg) if _breaking(out) else cfg, out, spoken)
    phase_post(cfg, out, None)


def _voice_listen(out: Path, before: dict, after: dict, chunks: list) -> None:
    """voice_listen.md and the audio of the lines voiced again (pipeline/video/listen.py). The audio goes to a
    release so it plays from a link; if that fails it is still in the run's artifact."""
    from pipeline.video import listen
    ids = listen.changed(before, after)
    mp3, url = listen.build(ids, after, out), ""
    if mp3:
        try:
            from pipeline.video.eleven_tts import publish
            url = publish([mp3], f"listen-{out.name}")[mp3.name]
        except Exception as exc:  # noqa: BLE001  the file is in the artifact either way
            log.warning("Listen first: the link could not be made (%s); %s is in the artifact", str(exc)[:160], mp3.name)
    (out / "voice_listen.md").write_text(listen.note(ids, after, chunks, out.name, url), encoding="utf-8")
    log.info("Listen first: %d of %d lines voiced again%s", len(ids), len(chunks), f" → {url}" if url else "")


def _prepare_rest(cfg: dict, out: Path) -> None:
    """Phase prepare, after the voice and the face clips: the stock answers the Mac's render will read, and the kit's
    manifest. The workflow then uploads the kit (pipeline/local.py) as the artifact kit-week-<week>."""
    from pipeline import local
    from pipeline.post.visual_assets import write_stock_index
    script = (out / "script.md").read_text(encoding="utf-8")
    if cfg.get("visuals", {}).get("enabled"):
        # 2026-12-11: the searches are those of the directed script, the one the Mac renders. Read from a script with
        # no shots yet, only the house searches were recorded and the Mac stopped on the first real one.
        write_stock_index(_directed(cfg, out, script), cfg, out)
    else:
        (out / local.STOCK_INDEX).write_text('{"version": 1, "searches": {}, "ids": {}}\n', encoding="utf-8")
    local.write_manifest(out, ROOT)
    log.info("Prepared for a local render: the voice, the face clips and the director's shots are kept on the "
             "voice-%s release, the stock answers in %s. Nothing was rendered.", out.name, local.STOCK_INDEX)


def phase_prepare(cfg: dict, out: Path) -> None:
    """Everything a render on the founder's Mac needs that costs money or a key (founder 2026-12-11), made here on
    GitHub, where the keys are: the voice, the face clips, the director's shots, the stock answers. No picture."""
    _announcement_gate(cfg, out)
    phase_assemble(cfg, out, prepare_only=True)


def _announcement_gate(cfg: dict, out: Path) -> None:
    """The publish render: everything the release needs is asked for now, not after the video is public."""
    if not cfg.get("publish", {}).get("require_announcement", True):
        return
    from pipeline.language import week_language
    from pipeline.publish.announce import text_fault
    plan_f = out / "plan.json"
    why = text_fault(json.loads(plan_f.read_text(encoding="utf-8")) if plan_f.exists() else {}, bool(_breaking(out)),
                     week_language(out.name))
    if why:
        sys.exit(f"phase assemble: {why}. Nothing was voiced or rendered.")


def phase_translate(cfg: dict, out: Path) -> None:
    """English version: output/<week> (directed Arabic script) → output/<week>-en (same sources and
    shot plan; English words, voice, captions, on-screen text). --week may name either folder."""
    import copy
    from pipeline.language import apply_language, english_week, source_week
    from pipeline.scripting import translate
    src, dst = ROOT / "output" / source_week(out.name), ROOT / "output" / english_week(out.name)
    try:
        summary = translate.run(src, dst, cfg)
    except (FileNotFoundError, translate.TranslationError) as exc:
        sys.exit(f"phase translate: {exc}")
    cfg_en = apply_language(copy.deepcopy(cfg), dst.name)
    script = (dst / "script.md").read_text(encoding="utf-8")
    from pipeline.video.manual import write_paste_pack
    write_paste_pack(script, cfg_en, dst)              # manual route, with the English voice clone
    if cfg.get("visuals", {}).get("enabled"):
        from pipeline.script_format import count_spoken_words
        _shotlist(cfg_en, dst, script, count_spoken_words(script) / cfg["scripting"]["words_per_minute"] * 60, None)
    from pipeline.scripting import council
    council.run_safely(dst, cfg_en, script)           # the review panel on the English edition (advisory)
    log.info("English version → %s: %s", dst, summary)


def phase_publish(cfg: dict, out: Path) -> None:
    used = out / "photos_used.json"          # published: the next episodes pick other photos (founder 2026-11-21)
    if used.exists():
        from pipeline.post.photos import record_used
        record_used(ROOT / "data" / "photos_used.json", out.name, json.loads(used.read_text(encoding="utf-8")))
    clips = out / "stock_used.json"          # and other stock clips (founder 2026-11-28)
    if clips.exists():
        from pipeline.post.photos import record_used
        from datetime import date
        record_used(ROOT / "data" / "stock_used.json", out.name,
                    [str(c["id"]) for c in json.loads(clips.read_text(encoding="utf-8")) if c.get("id")],
                    on=date.today().isoformat())   # its clips may come back 4 weeks on (visuals.stock.reuse_after_days)
    from pipeline.publish.youtube_upload import run_publish

    plan = json.loads((out / "plan.json").read_text(encoding="utf-8"))
    video_id = str(plan.get("youtube_video_id") or "")
    if video_id:   # already on YouTube (reviewed meta): only the other channels are left to post
        log.info("Already on YouTube: https://youtu.be/%s, not uploading again", video_id)
    else:
        # The x10 review's final stage (founder 2026-12-16): clear-cut faults (loudness far off, dead air, black,
        # filler shots, an unreadable file) hold the upload; reviewed/<week>/x10_ok.txt with a reason lets it pass.
        from pipeline.review import x10
        ok, msg = x10.publish_gate(out, cfg, ROOT)
        (log.info if ok else log.error)("%s", msg)
        if not ok:
            sys.exit(f"phase publish: {msg}")
        video_id = run_publish(out, cfg)
        log.info("Phase 5 done → https://youtu.be/%s", video_id)
    if plan.get("youtube_video_id") or not cfg["publish"].get("chapter_gate", False):
        phase_announce(cfg, out, video_id)
    else:   # scripts/release.py announces it on LinkedIn and Facebook once YouTube makes it public
        log.info("LinkedIn and Facebook wait for the release (phase announce)")


def phase_announce(cfg: dict, out: Path, video_id: str = "") -> list[str]:
    """The episode on LinkedIn (native video) and the Facebook Page (native video, or a link post through Composio or
    Buffer), once it is public on YouTube. Each channel once: data/announced.json keeps what went out
    (pipeline/publish/announce.py). Returns what did not go out."""
    import subprocess
    from pipeline.publish import announce as an
    plan = json.loads((out / "plan.json").read_text(encoding="utf-8"))
    video_id = video_id or os.environ.get("VIDEO_URL", "").strip() or str(plan.get("youtube_video_id") or "")
    if not video_id:
        sys.exit("phase announce: no YouTube video id (pass it as video_url)")
    link = f"https://youtu.be/{video_id}"
    from pipeline.language import week_language
    lang = week_language(out.name)   # the Arabic edition is announced in Arabic, title included (founder 2026-12-07)
    text, title = an.post_text(plan, lang, link), an.post_title(plan, lang, cfg)
    light = out / "linkedin_episode.mp4"

    def lighter() -> Path:   # LinkedIn takes up to 500 MB, so a lighter 1080p copy is made (Facebook gets the same)
        if not light.exists():
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(out / "final_subtitled.mp4"),
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-maxrate", "5M", "-bufsize", "10M",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(light)],
                           check=True)
        return light

    posters, e = {}, os.environ
    if e.get("LINKEDIN_TOKEN"):   # founder 2026-11-18: "release the main video to all channels"
        def linkedin() -> str:
            from pipeline.publish.social import LinkedIn
            res = LinkedIn(e["LINKEDIN_TOKEN"], str(cfg.get("social", {}).get("linkedin_version", "202610"))
                           ).post_video(lighter(), text, title, wait_s=1500)
            return res.get("url") or res.get("post") or ""
        posters["linkedin"] = linkedin
    from pipeline.publish.social import relay
    via = relay()
    if e.get("FACEBOOK_PAGE_TOKEN") and e.get("FACEBOOK_PAGE_ID"):
        def facebook() -> str:
            from pipeline.publish.social import facebook_page
            return facebook_page().post_video(lighter(), title, text)
        posters["facebook"] = facebook
    elif via:   # no Page token (Meta's developer sign-up is blocked): a link post through Composio or Buffer
        def facebook() -> str:
            res = via.post("facebook", text, link=link)
            return res.get("url") or res.get("via") or ""
        posters["facebook"] = facebook
    for channel in ("linkedin", "facebook"):
        if channel not in posters:
            log.info("%s: not connected, the episode is not announced there", channel)
    record = ROOT / "data" / "announced.json"
    done = an.load(record, out.name)
    for channel, key in (("linkedin", "linkedin_post_url"), ("facebook", "facebook_post_id")):   # reviewed meta
        if plan.get(key):
            done.setdefault(channel, str(plan[key]))
    before = dict(done)
    done, problems = an.announce(text, done, posters)
    an.save(record, out.name, done)
    for channel, ref in done.items():
        log.info("%s: %s %s", channel, "already announced" if before.get(channel) else "episode posted", ref)
    for p in problems:
        log.error("announce: %s", p)
    if cfg.get("newsletter", {}).get("enabled", True) and not (out / "newsletter.md").exists():
        try:   # LinkedIn's newsletter cannot be posted by an app: the issue goes on the Review issue, ready to paste
            from pipeline.publish import newsletter
            issue, bad = newsletter.write(out, cfg, link)
            subprocess.run([sys.executable, str(ROOT / "scripts" / "review_issue.py"), "note", out.name,
                            newsletter.review_comment(issue, bad)], check=False)
        except Exception as exc:  # noqa: BLE001 — the episode is announced; the newsletter is a draft for the founder
            from pipeline import budget
            budget.reraise_billing(exc)   # an empty balance fails the run (2026-12-09), it is not a skipped draft
            log.error("newsletter issue not written: %s", exc)
    return problems



def _heygen_preflight(cfg: dict, out: Path, chunks: list, style: dict | None, heygen_voice: bool, eleven: bool,
                      faces_on: bool) -> float:
    """Before any HeyGen spend (founder 2026-12-09): what this render would buy, the speech characters the week's
    sentence store does not hold and the seconds of face clips its face store does not hold, priced and checked
    against the API wallet, the per-run cap and the day's cap (pipeline/budget.py). Raises budget.BudgetStop."""
    import yaml
    from pipeline import budget
    from pipeline.video import faces, tts
    dest = out / "voice.yaml"
    wpm = float(cfg.get("scripting", {}).get("words_per_minute_en" if cfg.get("language") == "en"
                                            else "words_per_minute", 150) or 150)

    def guess(text: str) -> float:   # a line not voiced yet: its length from the words
        return len(text.split()) / wpm * 60

    chars, entries = 0, {}
    if heygen_voice:
        names = heygen_names(out, cfg, style)
        chars = tts.pending_chars(chunks, cfg, dest, style, names)
        for p in tts.plan(chunks, cfg, dest, style, names):
            entries[p["chunk"]["id"]] = p["kept"] or {"text_sha": p["sha"], "duration": guess(p["chunk"]["text"])}
    elif dest.exists() and not eleven:
        entries = yaml.safe_load(dest.read_text(encoding="utf-8")) or {}
    elif eleven:
        from pipeline.script_format import latin_name_map
        from pipeline.video.eleven_tts import eleven_fixes, voice_text
        script = out / "script.md"
        fixes = {**(latin_name_map(script.read_text(encoding="utf-8")) if script.exists() else {}), **eleven_fixes()}
        old = tts._previous(dest)
        for c, said in zip(chunks, voice_text(chunks, fixes, style, out.name)):
            sha = tts.text_sha(said["text"], style)
            entries[c["id"]] = old.get(sha) or {"text_sha": sha, "duration": guess(c["text"])}
    secs = 0.0
    if faces_on and cfg["video"]["heygen"].get("face_image"):
        repo = os.environ.get("GITHUB_REPOSITORY", "wisamk-ctrl/ai-youtube-pipeline")
        secs = faces.pending_seconds(entries, chunks, cfg, f"https://raw.githubusercontent.com/{repo}/main", dest)
    from pipeline.video import face_orders
    if secs > 0:
        log.info("Face clips still to make: %.0f s, about %d HeyGen plan credits (face_credits, ask the founder first) or "
                 "$%.2f from the prepaid wallet", secs, face_orders.credits(secs), faces.cost(secs, cfg, out.name))
        if face_orders.enabled(out.name):
            if why := face_orders.too_few(secs):
                raise budget.BudgetStop(why)
            secs = 0.0     # the wallet pays none of them (faces.face_week)
    from pipeline import local
    if local.on() and (chars > 0 or secs > 0):   # the founder's Mac buys nothing (2026-12-11): say what is missing
        usd = budget.heygen_speech_usd(chars, cfg) + (faces.cost(secs, cfg, out.name) if secs > 0 else 0.0)
        local.needs_purchase(f"HeyGen speech ({chars:,} characters) and {secs:.0f} s of face clips (about ${usd:.2f})",
                             out.name)
    return budget.heygen_preflight(chars, secs, cfg, os.environ.get("HEYGEN_API_KEY"), week=out.name)


def heygen_names(out: Path, cfg: dict, style: dict | None) -> dict[str, str] | None:
    """The Latin names the HeyGen Arabic voice says (founder 2026-12-06: the ElevenLabs edits on the HeyGen voice);
    None for an English week or an ElevenLabs one, which keep their own handling."""
    if cfg.get("language") == "en" or (style or {}).get("provider") == "elevenlabs" \
            or not (out / "script.md").exists():
        return None
    from pipeline.script_format import latin_name_map
    return latin_name_map((out / "script.md").read_text(encoding="utf-8"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("phase", choices=["ingest", "rank", "script", "polish", "score", "direct", "video", "import", "post", "publish", "announce",
                                     "voicepack", "voicecheck", "voicelisten", "assemble", "prepare", "shorts", "translate", "all"])
    ap.add_argument("--fixture", help="Copy fixtures/<name>/items.json into the week folder instead of ingesting (offline testing)")
    ap.add_argument("--shorts", help='Comma-separated start-end seconds for vertical cuts, e.g. "12-55,180-240"')
    ap.add_argument("--week", help="Output folder name, default: current ISO week (e.g. 2026-W41)")
    ap.add_argument("--config", type=Path, help="Alternate settings.yaml")
    ap.add_argument("--dry-run", action="store_true", help="Prepare TTS text/cues but skip the paid render")
    ap.add_argument("--approve", action="store_true", help="With 'all': render without stopping for script review")
    ap.add_argument("--resume-video-id", help="Re-attach to an already-submitted render job")
    ap.add_argument("--video-url", help="import: HeyGen video ID or link, Drive/Dropbox share link, or direct MP4 URL")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    cfg = load_settings(args.config)
    out = week_dir(args.week)
    from pipeline.language import apply_language
    apply_language(cfg, out.name)                      # an <week>-en folder is the English version
    from pipeline.post.theme import apply_theme
    apply_theme(cfg, out.name)                         # an explainer render folder (2026-s2e02-…) wears «paper»
    if os.environ.get("FINAL_4K"):   # founder 2026-11-29: only the version that is published is made in 4K, natively
        cfg.setdefault("visuals", {}).update(width=3840, height=2160)
        cfg.setdefault("post", {})["upload_height"] = 0          # it is 4K already: no upscaled second master
        logging.getLogger(__name__).info("Final render: native 4K (3840x2160)")
    if os.environ.get("DRAFT"):   # founder 2026-11-29: a first listen at low cost, before the faces and the full size
        cfg.setdefault("visuals", {}).update(width=1280, height=720, require_face=False)
        cfg["video"]["heygen"]["auto_faces"] = False     # no paid presenter clips: face chunks play over visuals
        cfg.setdefault("post", {})["upload_height"] = 0
        logging.getLogger(__name__).info("Draft render: 1280x720, voice and visuals only, no presenter clips")
    if cfg["language"] == "en" and args.phase in ("ingest", "script", "polish", "all"):
        sys.exit(f"phase {args.phase} is the Arabic writer/critic; for {out.name} re-run phase translate on its Arabic week")
    _RUN["out"] = out                                 # for the top-level error handler
    _RUN["pricing"] = cfg.get("pricing")
    (out / ERROR_FILE).unlink(missing_ok=True)         # a stale error must not outlive its run
    # Founder 2026-12-09: Claude spend is capped per run by kind (pipeline/budget.py), and a job that uses Claude
    # first asks it for one token, so an empty balance fails the run here, with a plain message.
    from pipeline import budget
    budget.set_job(PHASE_JOB.get(args.phase, "render"), cfg=cfg)
    from pipeline import local
    if args.phase in CLAUDE_PHASES and not local.on():   # the founder's Mac asks no model (2026-12-11)
        budget.canary(cfg)
    if local.on():
        log.info("Local render (LOCAL_RENDER): nothing is bought or asked for; a missing piece stops the run")

    _r = _ranking(cfg, out) if cfg["language"] != "en" else None
    approved = bool(_r and _r.get("approved"))         # an approved ranking is not re-ingested or re-ranked
    if args.fixture:
        import shutil
        shutil.copy(ROOT / "fixtures" / args.fixture / "items.json", out / "items.json")
        log.info("Using fixture items from fixtures/%s", args.fixture)
    elif args.phase in ("ingest", "all", "rank") and not (args.phase == "all" and approved) \
            and not (args.phase == "rank" and (out / "items.json").exists()):
        phase_ingest(cfg, out)
    from pipeline.ranking import rank as _rank
    if args.phase == "rank" or (args.phase == "all" and _rank.opts(cfg)["enabled"] and not approved):
        phase_rank(cfg, out)
        if args.phase == "rank" or _rank.awaiting_approval(_ranking(cfg, out), cfg):
            # The founder approves the ranked list before the script is written (founder 2026-11-22).
            log.info("Ranking ready for approval: %s\nApprove with `approve` on the Ranking issue, then "
                     "run: python run_pipeline.py script --week %s", out / "ranking.md", out.name)
            usage.write(out, cfg.get("pricing"))
            return
    if args.phase in ("script", "all"):
        phase_script(cfg, out)
    if args.phase == "all" and not args.approve:
        # Human-in-the-loop gate. The video puts *your* face and voice on these
        # claims; a 5-minute read of script.md is the cheapest insurance there is.
        log.info("Script ready for review: %s\nEdit it if needed, then run: python run_pipeline.py video --week %s",
                 out / "script.md", out.name)
        usage.write(out, cfg.get("pricing"))
        return
    if args.phase in ("video", "all"):
        phase_video(cfg, out, args.dry_run, args.resume_video_id)
    if args.phase == "polish":
        phase_polish(cfg, out)
    if args.phase == "score":
        if cfg["language"] == "en":      # the English critic and source map on the script as it stands (2026-12-12)
            from pipeline.scripting import translate
            log.info("English score → %s", translate.score(out, cfg, reviewed=ROOT / "reviewed" / out.name / "script.md"))
        else:
            phase_score(cfg, out)
    if args.phase == "direct":
        phase_direct(cfg, out)
    if args.phase == "voicepack":
        phase_voicepack(cfg, out)
    if args.phase == "shorts":
        phase_shorts(cfg, out)
    if args.phase == "voicecheck":   # own-voice route: the cleaned read alone, before any video
        phase_assemble(cfg, out, check_only=True)
    if args.phase == "voicelisten":
        phase_assemble(cfg, out, listen_only=True)
    if args.phase == "prepare":
        phase_prepare(cfg, out)
    if args.phase == "assemble":
        if os.environ.get("FINAL_4K"):
            _announcement_gate(cfg, out)
        if os.environ.get("FINAL_4K") and cfg.get("post", {}).get("size_test", True):
            # Before any speech, presenter clip or long encode: a few seconds through every pass at this size.
            from pipeline.post import smoke
            from pipeline.timing import TIMER
            try:
                with TIMER.stage("size test (a few seconds through every pass)"):
                    smoke.run(cfg, out / "size_test")
            except RuntimeError as exc:
                sys.exit(f"phase assemble: {exc}. Nothing was voiced or rendered.")
        phase_assemble(cfg, out)
    if args.phase == "import":
        phase_import(cfg, out, args.video_url)
    if args.phase == "post":
        phase_post(cfg, out, args.shorts)
    if args.phase == "translate":
        phase_translate(cfg, out)
    if args.phase == "publish":
        phase_publish(cfg, out)
    if args.phase == "announce":
        left = phase_announce(cfg, out, args.video_url or "")
    usage.write(out, cfg.get("pricing"))
    if args.phase == "announce" and left:   # the episode is public either way; the run fails so it is reported
        sys.exit("The episode was not announced everywhere: " + "; ".join(left))


ERROR_FILE = "error.txt"   # read by .github/workflows/weekly.yml for the run-failed issue
_RUN: dict = {}
# Which Claude budget a phase runs under (budget.anthropic.max_usd_per_run in settings.yaml); every other phase: render
PHASE_JOB = {"ingest": "script", "rank": "script", "script": "script", "all": "script", "polish": "script",
             "score": "script", "translate": "translate"}
# Phases that call Claude for certain, so they start with the canary
CLAUDE_PHASES = {"rank", "script", "all", "polish", "score", "translate", "direct", "assemble", "post", "import",
                 "prepare"}


def write_error(out: Path | None, exc: BaseException) -> Path | None:
    """Put the failure (a sys.exit message or the traceback) in output/<week>/error.txt."""
    if out is None:
        return None
    import traceback
    if isinstance(exc, SystemExit):
        text = f"{exc.code}\n"
    else:
        text = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    try:
        path = out / ERROR_FILE
        path.write_text(text[-20000:], encoding="utf-8")
        return path
    except OSError:
        return None


def _usage_anyway() -> None:
    """A failed run's Claude calls are paid too: usage.json is written either way (2026-12-09)."""
    if _RUN.get("out") is None:
        return
    try:
        usage.write(_RUN["out"], _RUN.get("pricing"))
    except Exception as exc:  # noqa: BLE001 — a record; the failure itself is what matters
        log.warning("usage.json not written: %s", exc)


def _entry() -> None:
    try:
        main()
    except SystemExit as e:
        if e.code not in (None, 0):
            write_error(_RUN.get("out"), e)
            _usage_anyway()
        raise
    except BaseException as e:   # noqa: BLE001 — record, then fail as before
        from pipeline import budget
        if budget.is_billing_error(e):   # a plain line on top of the traceback (error.txt and the alert)
            log.error("%s", budget.billing_message(e))
        write_error(_RUN.get("out"), e)
        _usage_anyway()
        raise


if __name__ == "__main__":
    _entry()
