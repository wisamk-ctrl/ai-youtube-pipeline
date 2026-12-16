"""The x10 review, automatic at every stage (founder 2026-12-16: "I need the X10 review to be automatic at every
stage ... on the script side, and then at every stage, to be more accurate"). docs/X10_REVIEW.md is the checklist;
this runs it, for the Arabic and the English edition alike.

    python -m pipeline.review.x10 script <week>   after the script, score and polish phases (one model call)
    python -m pipeline.review.x10 draft  <week>   after a draft or preview render (code; one small model call at most)
    python -m pipeline.review.x10 final  <week>   after the 4K final, before publish (code only, plus packaging)
    python -m pipeline.review.x10 gate   <week>   exit 1 when the final stage found a clear-cut fault

Each stage writes output/<week>/x10_<stage>.md (a ranked fix list, every item **fix now** or **pipeline change**, as
X10_REVIEW.md "Output" asks) and x10_<stage>.json, and prints the Markdown for the job log; weekly.yml posts it on the
week's review issue when there is one (explainers have none: the log is enough).

Gate vs report. Only the final stage holds anything, and only for faults code can state without judgement:
loudness more than 2 LU off target, a true peak above -1 dBTP, 4 s or more of dead air, 5 s or more of black,
an unreadable file, a filler shot (shot_gate.publish_faults, the same list youtube_upload refuses) and the visual
check's code-found flags (an empty photo shot, Arabic on an English card). Everything a model judges is a report.
reviewed/<week>/x10_ok.txt with the founder's reason lets a held final pass."""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
log = logging.getLogger(__name__)
STAGES = ("script", "draft", "final")
SEV = {"major": 0, "minor": 1, "info": 2}

HUMAN = {
    "script": ["The founder's read of the view and of anything marked [DRAFT VIEW].",
               "Whether a story belongs in the episode at all (the approved ranking decides)."],
    "draft": ["The founder's listen: delivery, tone, and names said right (Whisper's transcript only points at "
              "candidates; X10_REVIEW.md: listen, do not read).",
              "Face clips: framing, lip sync, how the last second ends (a sampled frame cannot judge motion).",
              "Whether a picture is the RIGHT person (the visual check never names a face; post/photos.py checks the name).",
              "Figures on screen against the source map (scripts/number_check.py checks the cards' numbers)."],
    "final": ["The founder's last look at the 4K final before replying `publish`.",
              "Thumbnails and the Shorts' covers: whether they draw a click (packaging check covers the rules, not taste).",
              "Credits for licensed photos in the description (credits.json lists them; the description is checked "
              "by the packaging check when it is there)."],
}


# ── ranking and the report ───────────────────────────────────────────────────
def rank(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Gate faults first, then major before minor, fix now before pipeline change, then in time order."""
    return sorted(findings, key=lambda f: (not f.get("gate"), SEV.get(f.get("severity", "minor"), 1),
                                           f.get("kind") != "fix now", f.get("at") if f.get("at") is not None else -1))


def overruled(root: Path, week: str) -> str:
    f = root / "reviewed" / week / "x10_ok.txt"
    return f.read_text(encoding="utf-8").strip() if f.exists() else ""


def verdict(res: dict[str, Any], root: Path = ROOT) -> tuple[bool, str]:
    """(may it publish, what to say) for a stage result."""
    fails = [f for f in res.get("findings", []) if f.get("gate")]
    if not fails:
        return True, "x10 gate: no clear-cut fault"
    why = overruled(root, res.get("week", ""))
    what = "; ".join(f["problem"].rstrip(".") for f in fails[:6])
    if why:
        return True, f"x10 gate: {len(fails)} fault(s) overruled in reviewed/{res.get('week')}/x10_ok.txt ({why[:120]}): {what}"
    return False, (f"x10 gate: {len(fails)} clear-cut fault(s): {what}. Fix them and render again, or write the reason "
                   f"they stay in reviewed/{res.get('week')}/x10_ok.txt")


def markdown(res: dict[str, Any]) -> str:
    stage, week = res["stage"], res["week"]
    fs = rank(res.get("findings", []))
    now = [f for f in fs if f["kind"] == "fix now"]
    later = [f for f in fs if f["kind"] != "fix now"]
    head = f"## x10 review · {stage} · `{week}`"
    if not res.get("ran", True):
        lines = [head, "", "⚠️ **Did not run**: " + "; ".join(res.get("notes") or ["no reason recorded"])]
        return "\n".join(lines) + "\n"
    if not fs:
        summary = "✅ **Nothing to fix** in what the code and the reviewer could check."
    else:
        summary = f"**{len(now)} to fix now**, {len(later)} pipeline change{'s' if len(later) != 1 else ''}."
    lines = [head, "", summary]
    gate = res.get("gate")
    if gate:
        lines += ["", ("✅ " if gate["ok"] else "⛔ ") + gate["message"]]
    elif any(f.get("gate") for f in fs):
        lines += ["", "⛔ Items marked **gate** would hold the publish: fix them before the 4K final."]
    if fs:
        lines += ["", "### Fix list (ranked)"]
        for i, f in enumerate(fs, 1):
            at = f" · {int(f['at'] // 60)}:{int(f['at'] % 60):02d}" if f.get("at") is not None else ""
            where = f" · {f['where']}" if f.get("where") else ""
            tag = " · **gate**" if f.get("gate") else ""
            lines.append(f"{i}. **{f['kind']}** · {f['area']} · {f['severity']}{tag}{at}{where}: {f['problem']} "
                         f"→ {f['fix']}".rstrip(" →"))
    meas = res.get("measures") or {}
    if meas:
        lines += ["", "<details><summary>Measurements</summary>", ""]
        lines += [f"- {k}: `{json.dumps(v, ensure_ascii=False)[:1500]}`" for k, v in meas.items() if k != "sections_table"]
        if meas.get("sections_table"):
            lines += ["", "| # | Section | Kind | ~s | Words |", "|---:|---|---|---:|---:|"]
            lines += [f"| {i} | {r['title']} | {r['kind']} | {r['seconds']} | {r['words']} |"
                      for i, r in enumerate(meas["sections_table"], 1)]
        lines += ["", "</details>"]
    if res.get("notes"):
        lines += ["", "**Notes:** " + " ".join(res["notes"])]
    lines += ["", "**Still for a human:** " + " ".join(f"({i}) {x}" for i, x in enumerate(HUMAN[stage], 1))]
    if res.get("cost_usd"):
        lines += ["", f"Model cost of this stage: about ${res['cost_usd']:.3f}."]
    return "\n".join(lines) + "\n"


def write(out: Path, res: dict[str, Any]) -> Path:
    md = markdown(res)
    (out / f"x10_{res['stage']}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    dest = out / f"x10_{res['stage']}.md"
    dest.write_text(md, encoding="utf-8")
    return dest


# ── the stages ───────────────────────────────────────────────────────────────
def _client():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return None
    from pipeline import budget
    return budget.anthropic_client(max_retries=3)


def final_video(out: Path) -> Path | None:
    """The file that would be published: the biggest final_<n>p.mp4, else final_subtitled.mp4 (youtube_upload's order)."""
    masters = sorted(out.glob("final_*p.mp4"), key=lambda p: int(re.sub(r"\D", "", p.stem) or 0), reverse=True)
    return next((p for p in (*masters, out / "final_subtitled.mp4") if p.exists()), None)


def _timeline(out: Path) -> dict[str, Any]:
    f = out / "timeline.json"
    try:
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    except ValueError:
        return {}


def _json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default
    except ValueError:
        return default


def visual_findings(out: Path, root: Path) -> tuple[list[dict], list[str]]:
    """The visual check's verdicts (a frame of every shot beside its line, post/visual_check.py), folded in, not run
    again. Its code-found flags (an empty photo shot, Arabic on an English card) are clear-cut: they gate."""
    from pipeline.post import visual_check
    from pipeline.post.packaging import to_final
    from pipeline.review.media import F
    res = _json(out / "visual_check.json", None)
    if res is None:
        return [], ["The visual check did not run for this render (no visual_check.json): the picture was not "
                    "looked at beside its lines."]
    if not res.get("ran") and not res.get("flags"):
        return [], [f"The visual check did not run ({res.get('why') or 'no reason'}): look at the picture beside the lines."]
    sting = (_timeline(out).get("sting") or None)
    st = (float(sting["at"]), float(sting["seconds"])) if sting else None
    shots = {r["n"]: r for r in _json(out / "shots.json", [])}
    done = visual_check.answered(root, out.name)
    found = []
    for f in res.get("flags", []):
        if f["n"] in done:
            continue
        r = shots.get(f["n"], {})
        clear = bool(f.get("checked_twice")) and f.get("problem") in ("blank", "wrong_language")
        found.append(F("picture", f.get("severity", "minor"),
                       f"Shot {f['n']}: {visual_check.NAMES.get(f['problem'], f['problem'])}. {f.get('why', '')}",
                       "New search, a library clip or a card; or answer it in reviewed/<week>/visual_ok.txt.",
                       at=to_final(float(r["start"]), st) if r else None, gate=clear))
    notes = [f"Visual check: {len(res.get('unchecked') or [])} shot(s) not checked."] if res.get("unchecked") else []
    return found, notes


def filler_findings(out: Path, root: Path) -> list[dict]:
    from pipeline.post.shot_gate import publish_faults
    from pipeline.review.media import F
    return [F("picture", "major", f"Filler shot: {x}.", "Give it a new search, a library clip or a card; or say why "
              "it stays in reviewed/<week>/visuals_ok.txt.", gate=True) for x in publish_faults(out, root)]


def words_findings(out: Path, cfg: dict[str, Any], st: tuple[float, float] | None, end: float) -> tuple[list[dict], dict, list[str], list[str]]:
    """Captions against the approved script, what Whisper heard against it (names included), and the pace per
    section. Returns (findings, measures, notes, name candidates for the model)."""
    from pipeline.post.packaging import to_final
    from pipeline.post.visuals import read_srt
    from pipeline.review import media
    from pipeline.review.media import F
    from pipeline.script_format import caption_text, spoken_text
    found, m, notes, cands = [], {}, [], []
    script_f = out / "script.md"
    if not script_f.exists():
        return found, m, ["No script.md: the words were not checked."], cands
    spoken = spoken_text(script_f.read_text(encoding="utf-8"))
    caps = read_srt(out / "subtitles.srt")
    if caps:
        ratio, diffs = media.caption_diff(caption_text(spoken).split(), " ".join(t for _, _, t in caps).split())
        m["captions_match"] = round(ratio, 3)
        if ratio < 0.97:
            found.append(F("words", "major" if ratio < 0.9 else "minor",
                           f"The captions match the approved script at {ratio:.0%}: " + "; ".join(diffs[:6]) + ".",
                           "Re-run post so the captions are rebuilt from the approved script."))
    else:
        notes.append("No subtitles.srt: the captions were not checked.")
    if (out / "transcript.srt").exists():
        try:
            from scripts.transcript_report import compare
            c = compare(out)
        except Exception as exc:  # noqa: BLE001 — a report; never sinks the stage
            c = None
            notes.append(f"Transcript comparison failed: {str(exc)[:120]}")
        if c:
            m["heard_match"] = round(c["ratio"], 3)
            for t, p in c["repeats"][:8]:
                found.append(F("words", "major", f"Said twice in a row: «{p}».",
                               "Repair the phrase (reviewed/<week>/repairs.yaml) or voice the line again; hear it first "
                               "(phase voicelisten).", at=to_final(t, st)))
            for t, w in c["missing"]:
                if len(w.split()) >= 4:
                    found.append(F("words", "major", f"Script words not heard: «{w}».",
                                   "Listen there: a chunk may have been cut; voice it again if so.", at=to_final(t, st)))
            names = _names(cfg)
            for t, s, h in c["replaced"]:
                if any(_is_name(w, names) for w in s.split()):
                    cands.append(f"{to_final(t, st):.1f}s | script «{s}» | heard «{h}»")
    else:
        notes.append("No transcript.srt: what the voice said was not compared with the script.")
    tl = _timeline(out)
    final_caps = read_srt(out / "subtitles.final.srt") or [(to_final(a, st), to_final(b, st), x) for a, b, x in caps]
    if tl.get("sections") and final_caps:
        rows = media.pace(tl["sections"], final_caps, float(tl.get("end_card", {}) and tl["end_card"]["start"] or end))
        m["pace"] = rows
        found += media.pace_findings(rows)
    return found, m, notes, cands


def _names(cfg: dict[str, Any]) -> set[str]:
    import yaml
    got: set[str] = set()
    for f in ("pronunciation.yaml", "pronunciations_en.yaml"):
        try:
            got |= {str(k) for k in (yaml.safe_load((ROOT / "config" / f).read_text(encoding="utf-8")) or {})}
        except (OSError, ValueError, yaml.YAMLError):
            continue
    return {w for k in got for w in k.split()}


def _is_name(word: str, names: set[str]) -> bool:
    bare = word.strip("«».,!?؟،:;\"'()")
    return "{" in word or bare in names or bool(re.match(r"^[A-Z][a-zA-Z0-9]+", bare))


NAMES_SYSTEM = """You compare what a speech recogniser heard with the approved script of a news video, for the names
only. For each line say whether the voice most likely said the name wrong (a real mispronunciation a viewer would
hear) or the recogniser merely spelled it differently (same sounds, other letters, or a transliteration). Be
conservative: only `wrong` when the heard words sound clearly different from the name."""


def name_check(cands: list[str], client: Any, model: str) -> list[dict]:
    """One small call: which of Whisper's name differences are likely real mispronunciations."""
    from pydantic import BaseModel

    from pipeline import usage
    from pipeline.review.media import F

    class Verdict(BaseModel):
        line: int
        wrong: bool
        why: str = ""

    class Verdicts(BaseModel):
        names: list[Verdict]
    listing = "\n".join(f"{i + 1}. {c}" for i, c in enumerate(cands[:40]))
    resp = client.messages.parse(model=model, max_tokens=3000, system=NAMES_SYSTEM, output_config={"effort": "low"},
                                 output_format=Verdicts, messages=[{"role": "user", "content": listing}])
    usage.record("x10_names", model, getattr(resp, "usage", None))
    if resp.parsed_output is None:
        return []
    out = []
    for v in resp.parsed_output.names:
        if v.wrong and 1 <= v.line <= len(cands[:40]):
            t, s, h = (x.strip() for x in cands[v.line - 1].split("|"))
            out.append(F("words", "major", f"A name may be said wrong: {s}, heard as {h}. {v.why}".strip(),
                         "Listen there; if it is wrong, add it to config/pronunciation.yaml (or pronunciations_en.yaml) "
                         "and voice the line again (phase voicelisten first).", at=float(t.rstrip("s"))))
    return out


def media_stage(out: Path, cfg: dict[str, Any], stage: str, client: Any = None, root: Path = ROOT,
                picture: bool = True) -> dict[str, Any]:
    """The draft and final stages: picture, sound and words on the rendered file (and packaging for final)."""
    from pipeline.review import media
    from pipeline.review.media import F
    res: dict[str, Any] = {"stage": stage, "week": out.name, "findings": [], "measures": {}, "notes": [], "ran": True}
    video = final_video(out)
    if video is None:
        res.update(ran=False, notes=[f"No rendered video in {out} (final_subtitled.mp4 or final_<n>p.mp4)."])
        return res
    info = media.probe(video)
    res["measures"]["file"] = {"name": video.name, **info}
    if not info["video"] or not info["audio"] or info["duration"] <= 0:
        res["findings"].append(F("picture" if not info["video"] else "sound", "major",
                                 f"{video.name} has no {'picture' if not info['video'] else 'sound'} or cannot be read.",
                                 "Render it again.", gate=True))
        return res
    if stage == "final" and info["height"] and info["height"] < 2160:
        res["findings"].append(F("picture", "minor", f"{video.name} is {info['width']}x{info['height']}, not 4K.",
                                 "The version that goes out renders natively in 4K (weekly.yml final4k)."))
    tl = _timeline(out)
    sting = tl.get("sting")
    st = (float(sting["at"]), float(sting["seconds"])) if sting else None
    skip = [(0.0, 1.0)]
    if st:
        skip.append((st[0], st[0] + st[1]))
    if tl.get("end_card"):
        skip.append((float(tl["end_card"]["start"]), info["duration"]))
    # sound
    voice_src = next((p for p in (out / "narration.wav", out / "talking_head.mp4") if p.exists()), None)
    voice = media.mono(voice_src) if voice_src else None
    found, m = media.sound(media.loudness(video), media.mono(video), voice, _json(out / "voice_joins.json", []),
                           cfg, skip, st)
    res["findings"] += found
    res["measures"]["sound"] = m
    # picture
    recs = _json(out / "shots.json", [])
    if picture:
        fr = media.frames(video)
        found, m = media.picture(fr, recs, skip, st)
        res["findings"] += found
        res["measures"]["picture"] = m
    res["findings"] += media.card_time(recs, st)
    vf, notes = visual_findings(out, root)
    res["findings"] += vf
    res["notes"] += notes
    res["findings"] += filler_findings(out, root)
    # words
    wf, wm, notes, cands = words_findings(out, cfg, st, info["duration"])
    res["findings"] += wf
    res["measures"]["words"] = wm
    res["notes"] += notes
    if cands and stage == "draft":
        if client is None:
            res["notes"].append(f"{len(cands)} name(s) heard differently from the script; the model did not triage "
                                "them (no key): listen at " + ", ".join(media.ts(float(c.split("|")[0].strip().rstrip("s")))
                                                              for c in cands[:8]) + ".")
        else:
            s = cfg.get("scripting") or {}
            try:
                res["findings"] += name_check(cands, client, (cfg.get("x10") or {}).get("names_model")
                                              or s.get("aux_model") or s["model"])
            except Exception as exc:  # noqa: BLE001 — a report; never sinks the stage, except no credit
                from pipeline.budget import reraise_billing
                reraise_billing(exc)
                res["notes"].append(f"Name triage did not run ({str(exc)[:100]}).")
    if stage == "final":
        res["findings"] += shorts_findings(out)
        pf, pn = packaging(out, root)
        res["findings"] += pf
        res["notes"] += pn
    return res


def shorts_findings(out: Path) -> list[dict]:
    """scripts/short_check.py on each Short of the week (length, loudness, dead air, frozen picture, captions)."""
    from pipeline.review.media import F
    found = []
    for v in sorted((out / "shorts").glob("short_*.mp4")):
        try:
            from scripts.short_check import check
            faults, _ = check(v, v.with_suffix(".srt"))
        except Exception as exc:  # noqa: BLE001
            faults = [f"not checked ({str(exc)[:80]})"]
        found += [F("packaging", "minor", f"{v.name}: {x}.", "Fix the Short before it is posted.") for x in faults]
    return found


def packaging(out: Path, root: Path) -> tuple[list[dict], list[str]]:
    """The packaging check (title, thumbnails, chapters, description, hashtags) when its module is in this checkout
    (pipeline/publish/packaging_check.py, built on its own branch); skipped with a note otherwise."""
    import importlib.util
    import subprocess
    from pipeline.review.media import F
    try:
        found = importlib.util.find_spec("pipeline.publish.packaging_check") is not None
    except (ImportError, ValueError):
        found = False
    if not found:
        return [], ["Packaging (title, thumbnails, chapters, description, hashtags) not checked: "
                    "pipeline.publish.packaging_check is not in this checkout yet."]
    r = subprocess.run([sys.executable, "-m", "pipeline.publish.packaging_check", str(root / "reviewed" / out.name)],
                       capture_output=True, text=True, cwd=str(root), timeout=600)
    text = (r.stdout or "").strip()
    if r.returncode != 0:
        return [F("packaging", "major", "The packaging check flagged the package: " + (text or r.stderr.strip())[:1500],
                  "Fix the title, thumbnails, chapters or description it names.")], []
    return [], [("Packaging check: " + text[:600]) if text else "Packaging check passed."]


def run(stage: str, week: str, cfg: dict[str, Any] | None = None, client: Any = "auto", root: Path = ROOT) -> dict:
    from pipeline import usage
    if cfg is None:
        from pipeline.config import load_settings
        cfg = load_settings()
    from pipeline.language import apply_language
    apply_language(cfg, week)
    out = root / "output" / week
    if client == "auto":
        client = _client() if stage in ("script", "draft") else None
    if stage == "script":
        from pipeline.review import script_stage
        res = {"stage": stage, "week": week, **script_stage.run(out, cfg, client)}
    else:
        res = media_stage(out, cfg, stage, client, root)
    if stage == "final":
        ok, msg = verdict(res, root)
        res["gate"] = {"ok": ok, "message": msg}
    steps = usage.summary(cfg.get("pricing")).get("steps") or {}
    cost = sum(v.get("cost_usd") or 0.0 for k, v in steps.items() if k.startswith("x10"))
    if cost:
        res["cost_usd"] = round(cost, 4)
    out.mkdir(parents=True, exist_ok=True)
    write(out, res)
    return res


def publish_gate(out: Path, cfg: dict[str, Any], root: Path = ROOT) -> tuple[bool, str]:
    """For phase publish: the final stage's verdict. A final rendered elsewhere (the founder's Mac) has no
    x10_final.json: its sound and file are checked here, in code, without the picture pass (a full 4K decode)."""
    f = out / "x10_final.json"
    res = _json(f, None)
    if res is None:
        if final_video(out) is None:
            return True, "x10 gate: no final video in the folder to check"
        res = media_stage(out, cfg, "final", None, root, picture=False)
        res["notes"].append("Checked at publish (sound, file, filler, visual-check flags; no picture pass).")
        ok, msg = verdict(res, root)
        res["gate"] = {"ok": ok, "message": msg}
        write(out, res)
    return verdict(res, root)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=[*STAGES, "gate"])
    ap.add_argument("week")
    ap.add_argument("--no-model", action="store_true", help="code checks only, no model call")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)-7s %(name)s: %(message)s")
    if args.stage == "gate":
        res = _json(ROOT / "output" / args.week / "x10_final.json", None)
        if res is None:
            print(f"x10 gate: no x10_final.json for {args.week}; run the final stage first")
            return 1
        ok, msg = verdict(res)
        print(msg)
        return 0 if ok else 1
    from pipeline import budget
    budget.set_job("x10")
    try:
        res = run(args.stage, args.week, client=None if args.no_model else "auto")
    except Exception as exc:  # noqa: BLE001 — a review that crashed never holds an episode, and says it did not run
        budget.reraise_billing(exc)          # an empty balance or a budget stop fails the step, loudly (2026-12-09)
        log.exception("x10 %s crashed", args.stage)
        res = {"stage": args.stage, "week": args.week, "ran": False, "findings": [], "measures": {},
               "notes": [f"the review crashed: {str(exc)[:200]}"]}
        out = ROOT / "output" / args.week
        if out.is_dir():
            write(out, res)
    print(markdown(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
