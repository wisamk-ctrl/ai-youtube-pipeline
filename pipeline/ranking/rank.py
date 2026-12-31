"""Story ranking for the weekly episode and the Shorts (docs/plans/2026-11-22-news-ranking.md, founder 2026-11-22).

    cluster (cluster.py) → judge 0-3 per criterion (judge.py) → HERE: weights, gates, slots, Shorts, decisions

Everything in this file is arithmetic and rules, with no model call, so the same judgement always gives the
same list and a founder decision re-slots the week without a new model run.

The week's ranking lives in data/ranking/<week>.json (committed, so the approval workflow can read and change
it). Each story is one addressable unit: its id, its articles, its scores and reasons, its gates, its slot.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pipeline.config import ROOT
from pipeline.models import NewsItem
from pipeline.ranking.judge import FALLBACK, KILL_TEXT, judge, story_text
from pipeline.ranking.judge import _REGION as REGION_NAME

DIR = ROOT / "data" / "ranking"
CRITERIA = ("decision_impact", "regional_consequence", "evidence", "tension")
SLOTS = ("deep", "quick", "radar")
ACTIONS = (*SLOTS, "short", "drop", "auto")
DEFAULTS: dict[str, Any] = {
    "enabled": True, "require_approval": True, "model": "claude-haiku-5-5",
    "max_stories": 20, "wide_seats": 16, "items_per_story": 5,
    "weights": {"decision_impact": 3, "regional_consequence": 2, "evidence": 1, "tension": 1},
    "deep": {"default": 3, "min": 2, "max": 4, "min_total": 11, "flex_total": 18, "seconds": [60, 180]},
    "quick": 3, "quick_seconds": [30, 45], "radar": 3,
    "shorts": {"max": 3, "breaking_hours": 48},
}


def opts(cfg: dict[str, Any]) -> dict[str, Any]:
    o = {**DEFAULTS, **(cfg.get("ranking") or {})}
    for k in ("weights", "deep", "shorts"):
        o[k] = {**DEFAULTS[k], **(o.get(k) or {})}
    return o


# ── Scores and gates ─────────────────────────────────────────────────────────
def _numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,.]*", text or "")}


def _invented_numbers(text: str, source: str) -> set[str]:
    return _numbers(text) - _numbers(source)


def score(stories: list[dict[str, Any]], judgements: dict[str, dict], cfg: dict[str, Any]) -> None:
    """Write scores, the weighted total and the four gates onto each story. The only place a total is computed."""
    o = opts(cfg)
    w = o["weights"]
    for s in stories:
        j = judgements[s["id"]]
        text = story_text(s).lower()
        scores = {c: {"score": max(0, min(3, int(j[c]["score"]))), "reason": str(j[c]["reason"]).strip()} for c in CRITERIA}
        actor = str(j.get("regional_actor") or "").strip()
        # The named-actor test: a regional consequence of 2 or 3 needs a name the sources actually carry.
        if scores["regional_consequence"]["score"] >= 2 and not (actor and actor.lower() in text):
            scores["regional_consequence"] = {"score": 1, "reason": scores["regional_consequence"]["reason"]
                                              + " (capped at 1: no named regional actor found in the sources)"}
        kind = j.get("kind") if j.get("kind") in ("global", "regional", "explainer") else "global"
        kill = j.get("kill") if j.get("kill") in KILL_TEXT else "none"
        # A global headline with no regional consequence is on the kill list. Only a model judgement can say
        # so: the keyword fallback finding no regional word is not evidence that there is no consequence.
        if kind == "global" and scores["regional_consequence"]["score"] == 0 and j.get("judged_by") != FALLBACK:
            kill = "global_no_regional"
        # ...and it has to hold together: not when the same judgement found some regional consequence, and not
        # when the headline itself names a regional actor or place (live 2026-11-23: the Anthropic IPO story, led
        # by "Abu Dhabi's MGX emerges as major winner", was killed this way).
        if kill == "global_no_regional" and (scores["regional_consequence"]["score"] >= 1 or REGION_NAME.search(s["title"])):
            kill = "none"
        if s.get("advice_bait"):
            kill = "investment_call"
        depth = bool(j.get("depth")) and not s.get("routine_release")
        new = not s.get("repeat") or bool(j.get("new_development"))
        s.update({
            "kind": kind, "scores": scores, "regional_actor": actor if actor.lower() in text else "",
            "decision_frame": j.get("decision_frame") or "none", "short": j.get("short") or None,
            # The judge's one sentence for the report. Dropped if it carries a figure the sources do not.
            "summary": "" if _invented_numbers(str(j.get("summary") or ""), story_text(s)) else str(j.get("summary") or "").strip(),
            "judged_by": j.get("judged_by") or s.get("judged_by") or "model",
            "total": sum(w[c] * scores[c]["score"] for c in CRITERIA),
            "max_total": 3 * sum(w[c] for c in CRITERIA),
            "gates": {
                "new": {"pass": new, "reason": "new this week" if not s.get("repeat") else
                        ("new development on a story we covered: " if new else "no new development since we covered: ")
                        + "; ".join(s["repeat"])},
                "verified": {"pass": bool(s.get("verified")), "reason":
                             f"tier {'/'.join(s.get('tiers', [])) or '?'} ({', '.join(s.get('outlets', [])[:4])})"
                             if s.get("verified") else "no tier A or B outlet carries it"},
                "depth": {"pass": depth, "reason": "enough for 60-180 s" if depth
                          else "a routine version release" if s.get("routine_release")
                          else "only an announcement: not enough for 60-180 s"},
                "kill": {"pass": kill == "none", "reason": "not on the kill list" if kill == "none"
                         else f"kill list: {KILL_TEXT[kill]}"},
            },
        })


def _passes(s: dict[str, Any]) -> bool:
    return all(g["pass"] for g in s["gates"].values())


def _episode_ok(s: dict[str, Any]) -> bool:
    return _passes(s) and s["kind"] != "explainer"


def _failed(s: dict[str, Any]) -> str:
    return "; ".join(g["reason"] for g in s["gates"].values() if not g["pass"])


def _order(stories: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rank order. A story that fails a gate never outranks one that passes; novelty only breaks ties."""
    newest_first = sorted(sorted(stories, key=lambda s: s["id"]), key=lambda s: s["published"], reverse=True)
    return sorted(newest_first, key=lambda s: (not _episode_ok(s), -s["total"]))


def _forced(r: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    for o in r.get("overrides", []):
        out[o["story_id"]] = o["action"]
    return {k: v for k, v in out.items() if v != "auto"}


# ── Slots ────────────────────────────────────────────────────────────────────
def assign_slots(r: dict[str, Any], cfg: dict[str, Any], now: datetime | None = None) -> None:
    """3 deep (flex 2-4; at least one global shift with a regional consequence and one regional-first), 3 quick,
    3 radar, the Africa and Türkiye seats, then the founder's decisions; then the Shorts and the hook."""
    o = opts(cfg)
    d = o["deep"]
    forced = _forced(r)
    for s in r["stories"]:
        s.pop("seat", None)
    order = _order(r["stories"])
    free =[s for s in order if s["id"] not in forced]
    lists: dict[str, list[dict]] = {k: [] for k in SLOTS}

    deep_pool = [s for s in free if _episode_ok(s) and s["total"] >= d["min_total"]]
    for kind in ("global", "regional"):
        pick = next((s for s in deep_pool if s["kind"] == kind), None)
        if pick:
            lists["deep"].append(pick)
    for s in deep_pool:
        if s not in lists["deep"] and (len(lists["deep"]) < d["default"]
                                       or (len(lists["deep"]) < d["max"] and s["total"] >= d["flex_total"])):
            lists["deep"].append(s)
    rest = [s for s in free if s not in lists["deep"]]
    lists["quick"] = [s for s in rest if _episode_ok(s)][:o["quick"]]
    # Gated-out stories can still be radar, except a repeat with nothing new and a generic explainer (Shorts).
    radar_ok = lambda s: (s["gates"]["new"]["pass"] and s["kind"] != "explainer"
                          and not s.get("advice_bait") and not s.get("routine_release"))
    lists["radar"] = [s for s in rest if s not in lists["quick"] and radar_ok(s)][:o["radar"]]

    for region, n in (cfg.get("scoring", {}).get("min_per_region") or {}).items():
        seated = [s for k in SLOTS for s in lists[k]]
        if sum(1 for s in seated if region in s.get("regions", [])) >= int(n):
            continue
        cand = next((s for s in free if region in s.get("regions", []) and s not in seated and radar_ok(s)), None)
        if not cand:
            continue
        cand["seat"] = region
        # Founder 2026-11-23: a seat takes a quick slot only when its story reaches the deep-slot minimum; a
        # weaker one gets a radar line (W47: a seat at 8/21 pushed two 15-point Gulf stories to the radar).
        if _episode_ok(cand) and cand["total"] >= d["min_total"]:
            lists["quick"].append(cand)
        else:
            lists["radar"].append(cand)

    by_id = {s["id"]: s for s in r["stories"]}
    for sid, action in forced.items():
        if sid in by_id and action in SLOTS:
            lists[action].append(by_id[sid])

    # Over capacity: the lowest-ranked story that nobody forced or seated moves down one slot.
    rank_of = {s["id"]: n for n, s in enumerate(order)}
    caps = {"deep": d["max"], "quick": o["quick"], "radar": o["radar"]}
    for k, nxt in (("deep", "quick"), ("quick", "radar"), ("radar", None)):
        lists[k].sort(key=lambda s: rank_of[s["id"]])
        while len(lists[k]) > caps[k]:
            movable = [s for s in lists[k] if s["id"] not in forced and not s.get("seat")] or \
                      [s for s in lists[k] if s["id"] not in forced]
            if not movable:
                break
            victim = movable[-1]
            lists[k].remove(victim)
            if nxt:         # a story that fails a gate skips the quick slot and can only be radar
                lists[nxt if nxt != "quick" or _episode_ok(victim) else "radar"].insert(0, victim)
        lists[k].sort(key=lambda s: rank_of[s["id"]])

    position = 0
    for s in r["stories"]:
        s.pop("position", None)
        s["override"] = forced.get(s["id"], "")
        s["slot"] = "out"
        s["slot_reason"] = ("dropped by the founder" if s["override"] == "drop"
                            else "generic explainer: Shorts, not the episode" if s["kind"] == "explainer"
                            else _failed(s) or "ranked below this week's slots")
    for k in SLOTS:
        for s in lists[k]:
            position += 1
            s["slot"], s["position"] = k, position
            s["slot_reason"] = ("founder decision" if s["override"] == k else
                                f"{s['seat']} seat" if s.get("seat") else
                                (_failed(s) if k == "radar" and not _passes(s) else "by rank"))
    r["hook"] = [s["id"] for s in lists["deep"] + lists["quick"]][:3]
    r["stories"] = sorted(r["stories"], key=lambda s: (s.get("position", 999), rank_of[s["id"]]))
    for n, s in enumerate(r["stories"], 1):      # the number the founder uses in `/story <number> …`
        s["ref"] = n
    pick_shorts(r, cfg, now)


def pick_shorts(r: dict[str, Any], cfg: dict[str, Any], now: datetime | None = None) -> None:
    """Shorts are chosen on their own merits: one fact + one implication + one question, each from a verified
    story, with no figure the sources do not carry. Jobs: breaking context, evergreen explainer, best moment."""
    o = opts(cfg)["shorts"]
    now = now or datetime.now(timezone.utc)
    forced = _forced(r)
    cands = []
    for s in r["stories"]:
        idea = s.get("short") or {}
        want = forced.get(s["id"]) == "short"
        if forced.get(s["id"]) == "drop" or s.get("advice_bait") or not (s.get("verified") and s["gates"]["new"]["pass"]):
            continue
        if not all(str(idea.get(k) or "").strip() for k in ("fact", "implication", "question")):
            if want:        # the founder asked for it: listed, with the lines still to write
                cands.append({"story_id": s["id"], "title": s["title"], "job": "explainer", "fact": s["title"],
                              "implication": "", "question": "", "total": s["total"], "forced": True})
            continue
        if _invented_numbers(f"{idea['fact']} {idea['implication']}", story_text(s)):
            continue
        age_h = (now - datetime.fromisoformat(s["published"])).total_seconds() / 3600
        job = idea.get("job") if idea.get("job") in ("breaking", "explainer", "moment") else "explainer"
        if job == "breaking" and age_h > o["breaking_hours"]:
            job = "moment"
        if job == "moment" and s["slot"] not in ("deep", "quick"):
            job = "explainer"
        cands.append({"story_id": s["id"], "title": s["title"], "job": job, "fact": idea["fact"].strip(),
                      "implication": idea["implication"].strip(), "question": idea["question"].strip(),
                      "total": s["total"], "forced": want})
    cands.sort(key=lambda c: (not c["forced"], -c["total"]))
    chosen = [c for c in cands if c["forced"]]
    for job in ("breaking", "explainer", "moment"):          # one of each job first, then the best of the rest
        chosen += [c for c in cands if c["job"] == job and c not in chosen][:1]
    chosen += [c for c in cands if c not in chosen]
    r["shorts"] = [{k: v for k, v in c.items() if k not in ("total", "forced")} for c in chosen[:o["max"]]]
    picked = {c["story_id"] for c in r["shorts"]}
    for s in r["stories"]:
        if s["slot"] == "out" and s["id"] in picked:
            s["slot"], s["slot_reason"] = "short", "Shorts candidate, picked on its own merits"


# ── Build, decide, approve ───────────────────────────────────────────────────
def merge_same(stories: list[dict[str, Any]], judgements: dict[str, dict], items_per_story: int) -> list[dict[str, Any]]:
    """Join the stories the judge says report one event (`same_event_as`) into the first of them. The grouping by
    headline words cannot see that "Anthropic IPO" and "Anthropic's Wall Street debut" are one event (live W48
    items: four stories for it). The model only names the pair; the joining is done here. The kept story keeps
    its own judgement; a pointer to itself, to an unknown id or round a loop is ignored."""
    by_id = {s["id"]: s for s in stories}

    def root(sid: str) -> str:
        seen = {sid}
        while True:
            nxt = str((judgements.get(sid) or {}).get("same_event_as") or "")
            if not nxt or nxt not in by_id:
                return sid
            if nxt in seen:
                return ""                      # a loop: nobody is the first
            seen.add(nxt)
            sid = nxt

    roots = {s["id"]: root(s["id"]) for s in stories}      # all worked out first: joining removes judgements
    out = []
    for s in stories:
        r = roots[s["id"]]
        if r in ("", s["id"]):
            out.append(s)
            continue
        keep = by_id[r]
        keep["outlets"] = list(dict.fromkeys(keep["outlets"] + s["outlets"]))
        keep["outlet_count"] = len(keep["outlets"])
        keep["tiers"] = sorted(set(keep["tiers"]) | set(s["tiers"]))
        keep["verified"] = bool(keep.get("verified") or s.get("verified"))
        if s.get("founder_pick"):
            keep["founder_pick"] = True
        have = {i.get("source") for i in keep["items"]}
        for i in s["items"]:
            if len(keep["items"]) < items_per_story and i.get("source") not in have:
                keep["items"].append(i)
                have.add(i.get("source"))
        keep.setdefault("merged", []).append(s["title"])
        judgements.pop(s["id"], None)
    return out


def build(stories: list[dict[str, Any]], cfg: dict[str, Any], week: str, client: Any = None,
          covered: list[str] | None = None, now: datetime | None = None,
          previous: dict[str, Any] | None = None) -> dict[str, Any]:
    """Clustered stories → the week's ranking. Decisions already taken this week (`previous`) are kept."""
    now = now or datetime.now(timezone.utc)
    o = opts(cfg)
    judgements, thesis, by = judge(stories, covered or [], o["model"], client, runs=int(o.get("judge_runs", 1)),
                                    body=int(o.get("body_chars", 2500)))
    stories = merge_same(stories, judgements, o["items_per_story"])
    r: dict[str, Any] = {"week": week, "generated": now.isoformat(), "judge": by, "weights": o["weights"],
                         "thesis": "", "thesis_by": "", "hook": [], "stories": stories, "shorts": [],
                         "overrides": [x for x in (previous or {}).get("overrides", [])
                                       if x["story_id"] in {s["id"] for s in stories}],
                         "approved": None}
    score(stories, judgements, cfg)
    assign_slots(r, cfg, now)
    episode = [s for s in r["stories"] if s["slot"] in SLOTS]
    sources = " ".join(story_text(s) for s in episode)
    if thesis and not _invented_numbers(thesis, sources):
        r["thesis"], r["thesis_by"] = thesis, by
    else:                                   # no model line, or one with a figure the sources do not carry
        top = [s["title"] for s in r["stories"] if s["id"] in r["hook"]]
        r["thesis"], r["thesis_by"] = ("This week: " + "; ".join(top) + ".") if top else "", "headline template"
    return r


def find(r: dict[str, Any], story_id: str) -> dict[str, Any]:
    sid = (story_id or "").strip().lower()
    for s in r["stories"]:
        if s["id"].lower() == sid:
            return s
    raise ValueError(f"no story `{story_id}` in {r['week']}; ids: {', '.join(s['id'] for s in r['stories'])}")


def decide(r: dict[str, Any], story_id: str, action: str, reason: str, by: str, cfg: dict[str, Any],
           now: datetime | None = None) -> dict[str, Any]:
    """The founder moves a story (deep, quick, radar, short), drops it, or hands it back to the ranking (auto).
    Every decision is logged with its reason, and the list has to be approved again."""
    if action not in ACTIONS:
        raise ValueError(f"unknown action `{action}`; use one of: {', '.join(ACTIONS)}")
    if not (reason or "").strip():
        raise ValueError("a decision needs a reason: /story <id> <action> because <reason>")
    s = find(r, story_id)
    now = now or datetime.now(timezone.utc)
    r.setdefault("overrides", []).append({"story_id": s["id"], "title": s["title"], "action": action,
                                          "reason": reason.strip(), "by": by, "at": now.isoformat()})
    r["approved"] = None
    assign_slots(r, cfg, now)
    return r


def approve(r: dict[str, Any], by: str, now: datetime | None = None) -> dict[str, Any]:
    r["approved"] = {"by": by, "at": (now or datetime.now(timezone.utc)).isoformat()}
    return r


def awaiting_approval(r: dict[str, Any] | None, cfg: dict[str, Any]) -> bool:
    return bool(r) and opts(cfg)["require_approval"] and not r.get("approved")


# ── Storage ──────────────────────────────────────────────────────────────────
def path(week: str) -> Path:
    base = re.match(r"\d{4}-W\d{2}", week)
    return DIR / f"{base.group(0) if base else week}.json"


def load(week: str) -> dict[str, Any] | None:
    p = path(week)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def save(r: dict[str, Any]) -> Path:
    p = path(r["week"])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return p


# ── The review issue ─────────────────────────────────────────────────────────
def _cell(text: str, n: int = 90) -> str:
    return re.sub(r"\s+", " ", str(text)).replace("|", "/").strip()[:n]


def _clock(seconds: int) -> str:
    return f"{seconds // 60}:{seconds % 60:02d}"


def _ref(r: dict[str, Any], s: dict[str, Any]) -> int:
    return s.get("ref") or r["stories"].index(s) + 1


def _fence(command: str) -> str:
    """A command in its own block: GitHub puts a copy button on it."""
    return f"\n  ```\n  {command}\n  ```"


def _strip(n: int) -> str:
    return "●" * n + "○" * (3 - n)


def checks(r: dict[str, Any]) -> list[str]:
    """What the founder should look at before approving. Every line is computed here from the ranking."""
    out: list[str] = []
    named: set[str] = set()
    no = lambda s: f"**{_ref(r, s)}**"
    by_id = {s["id"]: s for s in r["stories"]}
    ep = [s for s in r["stories"] if s["slot"] in ("deep", "quick")]
    if r.get("judge") == FALLBACK:
        out.append("**Scores are rough.** No model judged this list (no API key, or the call failed): the scores "
                   "come from keywords and outlet tiers, so read the order as a first sort. There are no Shorts lines "
                   "and one event told under two headlines is not joined.")
    if len(ep) < 4:
        out.append(f"**Thin week:** only {len(ep)} stor{'y' if len(ep) == 1 else 'ies'} passed the gates for the "
                   "episode. Promote stories with `/story <number> deep because …` or check the outlet tiers in "
                   "config/publishers.yaml.")
    for s in r["stories"]:                      # a story the founder asked for never sits unseen among those left out
        if s.get("founder_pick") and s["slot"] in ("out", "short") and not s.get("override"):
            out.append(f"{no(s)} {_cell(s['title'], 110)} is **your pick** and has no slot ({_cell(s['slot_reason'], 120)}). "
                       "To bring it in:" + _fence(f"/story {_ref(r, s)} quick because I asked for it"))
    # Stories left out, or only on the radar, that scored higher than one in the episode (a region seat or your
    # own decision put that one there): one line for all of them.
    if ep:
        low = min(ep, key=lambda s: s["total"])
        beaten = sorted((s for s in r["stories"] if s["slot"] in ("out", "radar") and not s.get("override")
                         and _episode_ok(s) and s["total"] > low["total"]),
                        key=lambda s: (s["slot"] != "out", -s["total"]))[:3]
        if beaten:
            named.add(low["id"])
            why = f"the {low['seat']} seat" if low.get("seat") else "your decision" if low.get("override") else "its place"
            out.append(f"{no(low)} ({low['total']}/{low['max_total']}) holds {why}, and these scored higher: "
                       + "; ".join(f"{no(s)} {_cell(s['title'], 60)} ({s['total']}, "
                                   f"{'left out' if s['slot'] == 'out' else 'radar'})" for s in beaten)
                       + ". To bring one in:" + _fence(f"/story {_ref(r, beaten[0])} quick because …"))
    # Slotted stories whose headlines mostly turn on the same word: one company twice, or one event told twice.
    slotted = [s for s in r["stories"] if s["slot"] in SLOTS]
    share: dict[str, list[str]] = {}
    for s in slotted:
        for word in s.get("common_words") or []:
            share.setdefault(word, []).append(s["id"])
    groups: dict[tuple[str, ...], list[str]] = {}
    for word, ids in sorted(share.items()):
        if len(ids) > 1:
            groups.setdefault(tuple(ids), []).append(word)
    for ids, words in groups.items():
        out.append(", ".join(no(by_id[i]) for i in ids) + f" all turn on *{', '.join(words)}*: check they are not one "
                   "event told twice. To keep one:" + _fence(f"/story {_ref(r, by_id[ids[-1]])} drop because …"))
    for s in slotted:
        if s.get("seat") and s["id"] not in named:
            out.append(f"{no(s)} holds the {s['seat']} seat with {s['total']}/{s['max_total']}.")
        if s["slot"] == "radar" and not _passes(s):
            out.append(f"{no(s)} is on the radar although it fails a gate: {_failed(s)}.")
    return out


def to_md(r: dict[str, Any], cfg: dict[str, Any] | None = None) -> str:
    """The Ranking issue: the verdict, what needs a decision, the episode in running order, then the detail."""
    cfg = cfg or {}
    o = opts(cfg)
    w = r.get("weights") or o["weights"]
    by_id = {s["id"]: s for s in r["stories"]}
    in_slot = {k: [s for s in r["stories"] if s["slot"] == k] for k in SLOTS}
    fallback = r.get("judge") == FALLBACK

    def link(s: dict[str, Any], n: int = 110) -> str:
        url = next((i.get("url") for i in s.get("items", []) if i.get("url")), "")
        title = _cell(s["title"], n).replace("[", "(").replace("]", ")")
        return f"[{title}]({url})" if url else title

    def facts(s: dict[str, Any]) -> str:
        n = s.get("outlet_count", 1)
        return f"{s['kind']} · {n} outlet{'s' if n != 1 else ''} ({'/'.join(s.get('tiers', [])) or '?'}) · `{s['id']}`" + (
            " · **your pick**" if s.get("founder_pick") else "")

    def entry(s: dict[str, Any]) -> list[str]:
        sc = s["scores"]
        # The judge's sentence leads when there is one; the headline is then the link under it.
        lines = ([f"{_ref(r, s)}. **{_cell(s['summary'], 240)}**", f"   - {link(s)} · {facts(s)}"] if s.get("summary")
                 else [f"{_ref(r, s)}. **{link(s)}** · {facts(s)}"])
        lines.append(f"   - decision {_strip(sc['decision_impact']['score'])} · region {_strip(sc['regional_consequence']['score'])}"
                     f" · evidence {_strip(sc['evidence']['score'])} · tension {_strip(sc['tension']['score'])}"
                     f" · **{s['total']}/{s['max_total']}** · here: {_cell(s['slot_reason'], 120)}")
        if s.get("judged_by") != FALLBACK:
            lines.append(f"   - why it matters: {_cell(sc['decision_impact']['reason'], 200)}")
            lines.append(f"   - in the region: {_cell(sc['regional_consequence']['reason'], 200)}"
                         + (f" (named: {s['regional_actor']})" if s.get("regional_actor") else ""))
        if s.get("merged"):
            lines.append("   - also covers: " + "; ".join(_cell(m, 80) for m in s["merged"]))
        return lines

    d, q = len(in_slot["deep"]), len(in_slot["quick"])
    low = d * o["deep"]["seconds"][0] + q * o["quick_seconds"][0]
    high = d * o["deep"]["seconds"][1] + q * o["quick_seconds"][1]
    flags = checks(r)
    target = (cfg.get("scripting") or {}).get("target_minutes")
    verdict = ("**Approved** by " + r["approved"]["by"] + "." if r.get("approved") else
               f"**{len(flags)} thing{'s' if len(flags) != 1 else ''} to look at before you approve.**" if flags else
               "**Ready to approve.** Nothing flagged.")
    out = [f"## Ranking {r['week']}",
           f"{verdict} {d} deep, {q} quick, {len(in_slot['radar'])} radar: the stories run {_clock(low)} to {_clock(high)}"
           + (f", against an episode target of {target} minutes." if target else "."),
           f"\n**The week in one line** ({r.get('thesis_by') or 'none'}): {r.get('thesis') or '—'}",
           "**Hook teases:** " + (" · ".join(_cell(by_id[i]["title"], 70) for i in r.get("hook", []) if i in by_id) or "—"),
           "\n### Before you approve"]
    out += [f"- {c}" for c in flags] or ["Nothing flagged: no story left out scored higher than one in the episode."]
    out.append("- When the list is right:" + _fence("approve"))
    out.append("\n### The episode as it stands")
    names = {"deep": f"Deep ({o['deep']['seconds'][0]}-{o['deep']['seconds'][1]} s each)",
             "quick": f"Quick ({o['quick_seconds'][0]}-{o['quick_seconds'][1]} s each)", "radar": "Radar (one line each)"}
    for k in SLOTS:
        out.append(f"\n**{names[k]}**")
        out += [line for s in in_slot[k] for line in entry(s)] or ["(none this week)"]

    out.append("\n### Shorts candidates (picked on their own merits)")
    out += [f"- **{c['job']}** · {_cell(c['title'], 80)}\n  - Fact: {c['fact']}\n  - Implication: {c['implication'] or '(to write)'}\n  - Question: {c['question'] or '(to write)'}"
            for c in r.get("shorts", [])] or [
        "(none: the keyword fallback does not write Shorts lines; they come with the model judge)" if fallback else
        "(none this week: no story gave one fact, one implication and one question)"]

    rest = [s for s in r["stories"] if s["slot"] in ("out", "short")]
    if rest:
        row = lambda s: (f"- **{_ref(r, s)}** {link(s, 90)} · {s['total']}/{s['max_total']} · {_cell(s['slot_reason'], 140)}")
        top = sorted(rest, key=lambda s: -s["total"])[:5]
        more = [s for s in rest if s not in top]
        out.append(f"\n### Left out ({len(rest)}; the five highest first)")
        out += [row(s) for s in top]
        if more:
            out += [f"\n<details><summary>{len(more)} more left out</summary>\n"] + [row(s) for s in more] + ["\n</details>"]

    if r.get("overrides"):
        out.append("\n### Your decisions")
        out += [f"- {x['at'][:16]} {_cell(x['title'], 60)} → **{x['action']}** by {x['by']}: {x['reason']}" for x in r["overrides"]]
    example = _ref(r, rest[0]) if rest else 1
    out.append("\n### Commands (repository owner only)\n"
               "Use a story's number. Several lines in one comment are fine; numbers mean this list as you see it.\n"
               f"```\n/story {example} quick because <reason>\n```\n"
               "- slots: `deep`, `quick`, `radar`, `short`; `drop` removes it; `auto` hands it back to the ranking\n"
               "- `approve` writes the script from this list")

    out.append("\n<details><summary>All scores</summary>\n")
    out.append(f"| no. | id | story | slot | total | decision ×{w['decision_impact']} | region ×{w['regional_consequence']} | "
               f"evidence ×{w['evidence']} | tension ×{w['tension']} | outlets |\n|---|---|---|---|---|---|---|---|---|---|")
    out += [f"| {_ref(r, s)} | {s['id']} | {_cell(s['title'], 70)} | {s['slot']} | **{s['total']}**/{s['max_total']} | "
            + " | ".join(str(s["scores"][c]["score"]) for c in CRITERIA)
            + f" | {s.get('outlet_count', 1)} ({'/'.join(s.get('tiers', []))}) |" for s in r["stories"]]
    out.append("\n</details>\n\n<details><summary>Reasons for every score and gate</summary>\n")
    for s in r["stories"]:
        out.append(f"**{_ref(r, s)}. {_cell(s['title'], 110)}** (`{s['id']}`, {s['kind']}, judged by {s['judged_by']}"
                   + (f", regional actor: {s['regional_actor']}" if s.get("regional_actor") else "") + ")")
        out += [f"- {c} {s['scores'][c]['score']}: {s['scores'][c]['reason']}" for c in CRITERIA]
        out += [f"- gate {g}: FAIL: {v['reason']}" for g, v in s["gates"].items() if not v["pass"]] or ["- all four gates pass"]
        out.append("")
    out.append("</details>")
    return "\n".join(out) + "\n"


# ── Hand-over to the script writer ───────────────────────────────────────────
def slotted_items(r: dict[str, Any]) -> list[NewsItem]:
    """The articles of the deep, quick and radar stories, in running order: all the writer may draw on."""
    seen, out = set(), []
    for s in r["stories"]:
        if s["slot"] in SLOTS:
            for d in s["items"]:
                item = NewsItem.from_dict(d)
                if item.id not in seen:
                    seen.add(item.id)
                    out.append(item)
    return out


def _ids(s: dict[str, Any]) -> list[str]:
    return [NewsItem.from_dict(d).id for d in s["items"]]


def brief(r: dict[str, Any], cfg: dict[str, Any]) -> str:
    """The approved running order, for the editorial-plan prompt."""
    o = opts(cfg)
    lo, hi = o["deep"]["seconds"]
    qlo, qhi = o["quick_seconds"]
    lines = ["The running order below was ranked and approved by the founder. Follow it exactly: do not add, drop or",
             "reorder stories; it replaces the story count and the ordering instruction above. Set each segment's",
             "story_id to the id given.",
             f"Weekly thesis (one sentence the episode keeps returning to; sharpen the wording, keep the point): {r.get('thesis') or '(write one)'}",
             "The cold open hooks on the first story; it may end with one sentence on what else is coming.",
             f"\nDEEP stories, one segment each, {lo}-{hi} s, in this order. Each follows the same arc: the fact (attributed)",
             "→ what it means for the region → what to ask or watch next (a question for a vendor or a team; information",
             "only, never investment advice). Put that last beat in watch_next.",
             "Mark the switch from fact to analysis in every deep story: one spoken line that the news ends here and the",
             "reading of it starts, with a title card 'What it means' (Arabic: «شو يعني؟»). Where there is an honest one,",
             "the analysis carries one line for the end user: what changes for a person using these tools at work.",
             "BOTTOM LINE: after the last story and before the sign-off, one closing segment of 45-60 s gathers the week's",
             "three conclusions for the industry and the region and the questions to watch. No new facts or figures in it,",
             "and it comes out of the analysis time, not on top of the episode length."]
    def line(s: dict[str, Any]) -> str:
        actor = f"; regional actor: {s['regional_actor']}" if s.get("regional_actor") else ""
        frame = f"; decision frame: {s['decision_frame']}" if s.get("decision_frame") not in (None, "", "none") else ""
        return f"- story_id={s['id']} «{s['title']}» item_ids={','.join(_ids(s))}{actor}{frame}"
    lines += [line(s) for s in r["stories"] if s["slot"] == "deep"] or ["(none)"]
    lines.append(f"\nQUICK stories, one short segment each, {qlo}-{qhi} s: the fact and one line on why it matters here.")
    lines += [line(s) for s in r["stories"] if s["slot"] == "quick"] or ["(none)"]
    lines.append("\nRADAR, one line each with its reason, no segment: put their item ids in quick_fire_item_ids.")
    lines += [line(s) + f" (why radar: {s['slot_reason']})" for s in r["stories"] if s["slot"] == "radar"] or ["(none)"]
    return "\n".join(lines)


def align_plan(plan: Any, r: dict[str, Any]) -> list[str]:
    """Stamp each plan segment with its story and put the segments in the approved order (in code, whatever
    order the model wrote them in). Returns the ids of deep or quick stories the plan left out."""
    running = [s for s in r["stories"] if s["slot"] in ("deep", "quick")]
    ids = {s["id"]: set(_ids(s)) for s in running}
    for seg in plan.segments:
        overlap = {sid: len(have & set(seg.item_ids)) for sid, have in ids.items()}
        best = max(overlap, key=overlap.get, default="")
        seg.story_id = best if best and overlap[best] else ""
    place = {s["id"]: n for n, s in enumerate(running)}
    plan.segments.sort(key=lambda seg: place.get(seg.story_id, len(place)))
    used = {seg.story_id for seg in plan.segments}
    return [s["id"] for s in running if s["id"] not in used]
