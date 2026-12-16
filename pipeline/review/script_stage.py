"""The x10 review's script stage: structure and retention (docs/X10_REVIEW.md "Structure and retention",
config/monetisation_playbook.md), after the script, score and polish phases.

Code measures first: each section's length from its spoken words, the first 30 seconds, the shape the playbook asks
for (the view, «What it means», the bottom line, the sign-off's ask). Then ONE model call reads the script with those
measurements and with what the critic, the council and the rules check already said, and returns only what they did
not: does the hook land, is the order right, does each story carry its three beats, where does a segment drag.
The model is the aux model (scripting.aux_model) unless `x10.script_model` names another."""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from pipeline import usage
from pipeline.review.media import F

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
PLAYBOOK = ROOT / "config" / "monetisation_playbook.md"
EXPLAINER = re.compile(r"^\d{4}-s\d+e\d+")

VIEW = re.compile(r"رأي وسام|Wissam'?s view", re.I)
MEANS = re.compile(r"\[Visual:\s*title\s+(?:شو يعني|What it means)", re.I)
BOTTOM = re.compile(r"خلاصة|bottom line", re.I)
RADAR = re.compile(r"رادار|radar", re.I)
ASK = {"ar": re.compile(r"لايك|اشتر[كا]|علّق|تعليق"), "en": re.compile(r"\blike\b|subscribe|comment", re.I)}


class Item(BaseModel):
    where: str = Field(description="the section title, or 'cold open' / 'whole episode'")
    area: Literal["hook", "order", "length", "beats", "view", "cta", "pacing", "other"]
    problem: str = Field(description="one sentence: what a viewer would feel, and where")
    fix: str = Field(description="one sentence: the change, in the script's own terms")
    kind: Literal["fix now", "pipeline change"] = Field(
        description="fix now: this episode's script; pipeline change: a rule for every week")
    severity: Literal["major", "minor"]


class SectionPace(BaseModel):
    section: str
    verdict: Literal["holds", "drags", "rushed"]
    why: str = ""


class Review(BaseModel):
    hook_lands: bool
    hook_note: str = Field(description="one sentence on the first 30 seconds")
    pacing: list[SectionPace]
    items: list[Item] = Field(description="ranked, most important first; at most 10")


SYSTEM = """You are the x10 reviewer of a YouTube episode script, before it is voiced. The {language} edition of
«AI This Week», a {kind} for decision-makers in the Gulf and the wider region, presented by the host's AI digital twin.

Your lens is structure and retention ONLY: would a viewer stay?
- The first 30 seconds: does the hook land (one story, why it matters inside 15 seconds, no warm-up)?
- Story order and length: the strongest first, deep stories 60 to 180 seconds, quick ones 30 to 45.
- Each news story's three beats in order: what happened (attributed), why it matters, the regional lens.
- The presenter's view (labelled, kept apart from the facts) and the call to action at the sign-off.
- Pacing per section: where does it drag (says a thing twice, a run of figures, a long list), where is it rushed?

Rules for your answer:
- The measurements given are code, and right: do not contradict them, build on them.
- Other reviewers already ran. Do not repeat a point they made; add what they missed. If you agree a point of theirs
  is the most important for retention, say so in one item and name them.
- Never ask for a new fact, figure or source: structure, order, cuts and wording of transitions only.
- Never advise buying, selling or investing; never suggest third-party clips.
- `fix now` for this episode; `pipeline change` only for a fault the writer would make every week.
- Quote the script's own words in `where` or `problem` so the fix can be found. Be brief."""


def _sections(script: str):
    from pipeline.script_format import _sections_of
    return _sections_of(script)


def measure(script: str, wpm: float, lang: str, explainer: bool) -> tuple[list[dict[str, Any]], list[dict], dict]:
    """(rows per section, findings, measurements) from code alone."""
    from pipeline.script_format import OPENING_RULES, lint_opening, spoken_text, spoken_words
    secs = _sections(script)
    rows, out = [], []
    t = 0.0
    for i, (title, body) in enumerate(secs):
        words = len(spoken_words(spoken_text(body)))
        seconds = words / wpm * 60
        kind = ("cold open" if i == 0 else "sign-off" if i == len(secs) - 1 and len(secs) > 2
                else "radar" if RADAR.search(title) else "bottom line" if BOTTOM.search(title)
                else "view" if VIEW.search(title) or VIEW.search(body[:200]) else "story")
        rows.append({"title": title or "(opening)", "kind": kind, "words": words, "seconds": round(seconds),
                     "start": round(t), "view": bool(VIEW.search(body)), "means": bool(MEANS.search(body))})
        t += seconds
    total_min = t / 60
    m: dict[str, Any] = {"minutes": round(total_min, 1), "sections": len(rows), "wpm": wpm}
    # The first 30 seconds, as the viewer hears them
    first = spoken_words(spoken_text(script))[: int(wpm / 2)]
    m["first_30s"] = " ".join(first)
    for f in lint_opening(script):
        out.append(F("structure", "major" if f.rule in ("hook-words", "intro-missing") else "minor",
                     f"Opening: [{f.rule}] «{f.quote}» ({f.detail}).", OPENING_RULES.get(f.rule, ""), where="cold open"))
    if not explainer:
        lo, hi = (11, 12) if lang == "en" else (10, 12)
        if total_min < lo - 0.5 or total_min > hi + 1:
            out.append(F("structure", "major" if total_min < lo - 2 or total_min > hi + 3 else "minor",
                         f"About {total_min:.1f} minutes at {wpm:g} words a minute; the playbook asks {lo} to {hi}.",
                         "Cut or deepen the analysis, never pad with stories.", where="whole episode"))
        for r in rows:
            if r["kind"] == "story" and r["seconds"] > 180:
                out.append(F("structure", "minor", f"«{r['title']}» runs about {r['seconds']} s; a deep story is 60 to 180.",
                             "Cut the second example or the repeated figure.", where=r["title"]))
            if r["kind"] == "bottom line" and not 35 <= r["seconds"] <= 75:
                out.append(F("structure", "minor", f"The bottom line runs about {r['seconds']} s; the playbook asks 45 to 60.",
                             "Three conclusions and the questions to watch, nothing more.", where=r["title"]))
        if not any(r["view"] or r["kind"] == "view" for r in rows):
            out.append(F("structure", "major", "No «Wissam's view» segment: every episode carries one.",
                         "Add a 45 to 90 s view after the facts of the week's biggest story, opened by its title card.",
                         where="whole episode"))
        elif "[DRAFT VIEW" in script:
            out.append(F("structure", "major", "The view is still marked [DRAFT VIEW: founder to confirm].",
                         "The founder confirms or rewrites it before voicing.", where="view"))
        deep = [r for r in rows if r["kind"] == "story" and r["seconds"] >= 60]
        missing = [r["title"] for r in deep if not r["means"]]
        if deep and missing:
            out.append(F("structure", "minor", f"{len(missing)} deep stor{'y' if len(missing) == 1 else 'ies'} without the "
                         f"«What it means» switch: {', '.join('«' + x + '»' for x in missing[:4])}.",
                         "One spoken line and a [Visual: title What it means] card where the news ends.",
                         where=missing[0]))
        if not any(r["kind"] == "bottom line" for r in rows):
            out.append(F("structure", "minor", "No bottom-line segment before the sign-off.",
                         "45 to 60 s: the week's three conclusions and the questions to watch.", where="whole episode"))
    tail = secs[-1][1] if secs else ""
    if not ASK.get(lang, ASK["en"]).search(tail):
        out.append(F("structure", "minor", "The sign-off does not ask viewers to like, subscribe or comment.",
                     "One short line: like the video if it helped, subscribe, and answer a question in the comments.",
                     where=secs[-1][0] if secs else "sign-off"))
    return rows, out, m


def already_said(out: Path) -> str:
    """What the critic, the council and the rules check said, so the model does not say it again."""
    parts = []
    crit = out / "critique.json"
    if crit.exists():
        try:
            last = json.loads(crit.read_text(encoding="utf-8"))[-1]
            parts.append("The critic's last round: " + "; ".join(
                f"{f.get('where')}: {f.get('problem')}" for f in last.get("worst_three", [])))
            parts += [f"- critic {d.get('axis')}/{d.get('severity')}: «{d.get('quote', '')[:80]}» {d.get('rule', '')}"
                      for d in last.get("defects", [])[:15]]
        except (ValueError, IndexError, AttributeError):
            pass
    council = out / "council.md"
    if council.exists():
        from pipeline.scripting.council import verdict_block
        v = verdict_block(council.read_text(encoding="utf-8"))
        if v:
            parts.append("The council's verdict:\n" + v[:5000])
    rules = out / "rules.md"
    if rules.exists():
        parts.append("The rules check:\n" + rules.read_text(encoding="utf-8")[:2500])
    return "\n\n".join(parts) or "(no other review ran on this script)"


def ask(script: str, rows: list[dict], measures: dict, said: str, client: Any, model: str, lang: str,
        explainer: bool, effort: str = "medium") -> Review | None:
    table = "\n".join(f"{i + 1}. [{r['kind']}] «{r['title']}» starts ~{r['start']} s, ~{r['seconds']} s, {r['words']} words"
                      + (" · has the view" if r["view"] else "") + (" · has «What it means»" if r["means"] else "")
                      for i, r in enumerate(rows))
    playbook = PLAYBOOK.read_text(encoding="utf-8")[:9000] if PLAYBOOK.exists() else ""
    user = (f"<playbook>\n{playbook}\n</playbook>\n\n<measurements>\nAbout {measures['minutes']} minutes at "
            f"{measures['wpm']:g} words a minute.\nSections:\n{table}\nThe first 30 seconds: «{measures['first_30s']}»\n"
            f"</measurements>\n\n<already_said>\n{said}\n</already_said>\n\n<script>\n{script}\n</script>")
    system = SYSTEM.format(language={"en": "English", "ar": "Arabic"}.get(lang, lang),
                           kind="evergreen explainer episode (not news: no view, radar or regional-lens beats required)"
                           if explainer else "weekly AI-news episode")
    resp = client.messages.parse(model=model, max_tokens=12000, system=system, output_config={"effort": effort},
                                 output_format=Review, messages=[{"role": "user", "content": user}])
    usage.record("x10_script", model, getattr(resp, "usage", None))
    if getattr(resp, "stop_reason", "end_turn") != "end_turn" or resp.parsed_output is None:
        log.warning("x10 script: the model stopped (%s)", getattr(resp, "stop_reason", "?"))
        return None
    return resp.parsed_output


def run(out: Path, cfg: dict[str, Any], client: Any) -> dict[str, Any]:
    """The script stage on out/script.md: findings, measurements and notes for x10.write()."""
    script_path = out / "script.md"
    if not script_path.exists():
        return {"findings": [], "measures": {}, "notes": [f"No script.md in {out}: nothing to review."], "ran": False}
    script = script_path.read_text(encoding="utf-8")
    lang = str(cfg.get("language") or ("ar" if re.search(r"[؀-ۿ]", script) else "en"))
    s = cfg.get("scripting") or {}
    wpm = float((s.get("words_per_minute_en") if lang == "en" else None) or s.get("words_per_minute") or 130)
    explainer = bool(EXPLAINER.match(out.name))
    rows, found, m = measure(script, wpm, lang, explainer)
    m["sections_table"] = rows
    notes = []
    o = cfg.get("x10") or {}
    model = o.get("script_model") or s.get("aux_model") or s.get("model")
    if client is None:
        notes.append("The structure read (one model call) did not run: no ANTHROPIC_API_KEY. Only the code checks are here.")
        return {"findings": found, "measures": m, "notes": notes, "ran": True}
    try:
        rev = ask(script, rows, m, already_said(out), client, model, lang, explainer,
                  effort=str(o.get("script_effort", "medium")))
    except Exception as exc:  # noqa: BLE001 — a report, never a stop; except an empty balance
        from pipeline.budget import reraise_billing
        reraise_billing(exc)
        log.warning("x10 script: the model call failed: %s", str(exc)[:200])
        rev = None
        notes.append(f"The structure read did not run ({str(exc)[:120]}): only the code checks are here.")
    if rev is not None:
        m["hook"] = {"lands": rev.hook_lands, "note": rev.hook_note}
        m["pacing"] = [p.model_dump() for p in rev.pacing]
        if not rev.hook_lands:
            found.append(F("structure", "major", f"The hook does not land: {rev.hook_note}",
                           "Rewrite the first 30 seconds around one story and why it matters.", where="cold open"))
        for p in rev.pacing:
            if p.verdict != "holds":
                found.append(F("pacing", "minor", f"«{p.section}» {p.verdict}: {p.why}",
                               "Cut the repeat or the run of figures there." if p.verdict == "drags"
                               else "Give it room: a [Pause] or one more sentence of why it matters.", where=p.section))
        for it in rev.items[:10]:
            found.append(F("structure" if it.area != "pacing" else "pacing", it.severity, it.problem, it.fix,
                           kind=it.kind, where=it.where))
    return {"findings": found, "measures": m, "notes": notes, "ran": True}
