"""Explainer charts: a timeline of dated events and a relationship map (founder 2026-11-30: make complex topics such
as the UAE AI ecosystem easy to grasp).

The episode's render folder may hold `reviewed/<week>/charts.yaml`:

    timelines:
      uae-ai-buildout:
        title: "UAE AI: what happened when"
        lanes: [G42, MGX]                       # optional: lane order (else order of first appearance), max 4
        events:
          - {when: "2023-10", label: "Core42 formed from three G42 units", lane: G42}
          - {when: "H1 2024", label: "...", lane: MGX, display: "early 2024"}   # display: optional date text
    maps:
      g42-family:
        title: "G42 and its companies"
        nodes:
          - {id: g42, label: G42, role: "Abu Dhabi AI holding company"}
          - {id: chair, label: "A. Person", role: "Chairman", kind: person}    # kind: org (default) | person
        edges:
          - {from: chair, to: g42, label: chairs}

A script shows one with `[Visual: timeline <id>]` or `[Visual: map <id>]`. `when` is `2024`, `2024-03`,
`2024-03-15`, `H1 2024` / `2024 H1`, or `Q3 2024` / `2024 Q3`.

Both cards are laid out here, in Python, with fixed boxes (so a test can prove that nothing overlaps), and drawn as
HTML + SVG in the theme's colours (pipeline/post/theme.py). They build in: the timeline's axis draws and its events
appear in order; the map's nodes appear, then its edges draw. Renderer.animate seeks the build-in frame by frame.
"""

from __future__ import annotations

import hashlib
import html
import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pipeline.post.theme import HOUSE, Theme

ROOT = Path(__file__).resolve().parents[2]
CHART_KINDS = ("timeline", "map")
ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")

# Limits: what still reads on a phone in the time a chart is held (visuals.chart_min_seconds).
MAX_EVENTS, MAX_LANES = 12, 4
MAX_NODES, MAX_EDGES, MAX_LEVELS, MAX_PER_LEVEL = 10, 15, 4, 6
LEN = {"title": 70, "event": 64, "lane": 24, "display": 24, "node": 30, "role": 48, "edge": 22}
# The episode's topic chip sits in the top-left corner and the burned-in captions along the bottom (UAE draft
# 2026-11-30: the chip covered the chart title and the captions the bottom row), so a chart keeps clear of both.
TITLE_TOP = 0.13
SAFE_BOTTOM = 0.82
HORIZONTAL_MAX_COLUMNS = 7         # more dates than this, and the timeline runs top to bottom


class ChartError(ValueError):
    """charts.yaml is wrong; the message says where and what to fix."""


# ── Dates ────────────────────────────────────────────────────────────────────
MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
# Jordan uses the Levantine month names (config/style_guide.md: urban Ammani).
MONTHS_AR = ["كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران", "تموز", "آب", "أيلول", "تشرين الأول",
             "تشرين الثاني", "كانون الأول"]
HALF_AR = {1: "النصف الأول", 2: "النصف الثاني"}
QUARTER_AR = {1: "الربع الأول", 2: "الربع الثاني", 3: "الربع الثالث", 4: "الربع الرابع"}


def parse_when(when: Any, lang: str = "en") -> tuple[tuple[int, int, int], str]:
    """`2024-03` → ((2024, 3, 0), "Mar 2024"). The key sorts events; the text is what the card shows."""
    s = " ".join(str(when).strip().upper().split())
    m = re.fullmatch(r"(\d{4})", s)
    if m:
        return (int(m[1]), 0, 0), m[1]
    m = re.fullmatch(r"(\d{4})-(\d{1,2})(?:-(\d{1,2}))?", s)
    if m:
        y, mo, d = int(m[1]), int(m[2]), int(m[3] or 0)
        if not 1 <= mo <= 12 or not 0 <= d <= 31:
            raise ChartError(f"date «{when}»: month or day out of range")
        name = MONTHS_AR[mo - 1] if lang == "ar" else MONTHS_EN[mo - 1]
        return (y, mo, d), " ".join(x for x in (str(d) if d else "", name, str(y)) if x)
    m = re.fullmatch(r"H([12]) (\d{4})", s) or re.fullmatch(r"(\d{4}) H([12])", s)
    if m:
        a, b = m.groups()
        half, y = (int(a), int(b)) if len(a) == 1 else (int(b), int(a))
        return (y, 1 if half == 1 else 7, 0), (f"{HALF_AR[half]} {y}" if lang == "ar" else f"H{half} {y}")
    m = re.fullmatch(r"Q([1-4]) (\d{4})", s) or re.fullmatch(r"(\d{4}) Q([1-4])", s)
    if m:
        a, b = m.groups()
        q, y = (int(a), int(b)) if len(a) == 1 else (int(b), int(a))
        return (y, 3 * q - 2, 0), (f"{QUARTER_AR[q]} {y}" if lang == "ar" else f"Q{q} {y}")
    raise ChartError(f"date «{when}» not understood: use 2024, 2024-03, 2024-03-15, H1 2024 or Q3 2024")


# ── Schema ───────────────────────────────────────────────────────────────────
def _keys(where: str, d: Any, required: set[str], optional: set[str]) -> dict:
    if not isinstance(d, dict):
        raise ChartError(f"{where}: expected a mapping, got {type(d).__name__}")
    unknown = sorted(set(d) - required - optional)
    if unknown:
        raise ChartError(f"{where}: unknown key(s) {', '.join(unknown)} (allowed: {', '.join(sorted(required | optional))})")
    missing = sorted(k for k in required if d.get(k) in (None, ""))
    if missing:
        raise ChartError(f"{where}: missing {', '.join(missing)}")
    return d


def _text(where: str, value: Any, limit: int) -> str:
    text = " ".join(str(value).split())
    if len(text) > limit:
        raise ChartError(f"{where}: «{text[:40]}…» is {len(text)} characters; keep it to {limit} so it reads in time")
    return text


def validate(data: Any) -> dict[str, dict[str, dict]]:
    """charts.yaml as loaded → {"timelines": {id: spec}, "maps": {id: spec}}, normalised; ChartError when wrong."""
    data = data or {}
    _keys("charts.yaml", data, set(), {"timelines", "maps"})
    out: dict[str, dict[str, dict]] = {"timelines": {}, "maps": {}}
    for cid, spec in (data.get("timelines") or {}).items():
        out["timelines"][_id("timeline", cid)] = _timeline(f"timeline «{cid}»", spec)
    for cid, spec in (data.get("maps") or {}).items():
        out["maps"][_id("map", cid)] = _map(f"map «{cid}»", spec)
    return out


def _id(kind: str, cid: Any) -> str:
    if not ID_RE.match(str(cid)):
        raise ChartError(f"{kind} id «{cid}»: use lower-case letters, digits, - and _ (it goes in the marker)")
    return str(cid)


def _timeline(where: str, spec: Any) -> dict:
    _keys(where, spec, {"title", "events"}, {"lanes"})
    events = spec["events"]
    if not isinstance(events, list) or not 2 <= len(events) <= MAX_EVENTS:
        raise ChartError(f"{where}: give 2 to {MAX_EVENTS} events (has {len(events) if isinstance(events, list) else 0})")
    evs = []
    for k, e in enumerate(events, 1):
        ew = f"{where} event {k}"
        _keys(ew, e, {"when", "label"}, {"lane", "display"})
        parse_when(e["when"])
        ev = {"when": str(e["when"]).strip(), "label": _text(ew, e["label"], LEN["event"])}
        if e.get("lane") not in (None, ""):
            ev["lane"] = _text(ew + " lane", e["lane"], LEN["lane"])
        if e.get("display") not in (None, ""):
            ev["display"] = _text(ew + " display", e["display"], LEN["display"])
        evs.append(ev)
    lanes = [_text(f"{where} lanes", x, LEN["lane"]) for x in (spec.get("lanes") or [])]
    used = list(dict.fromkeys(e["lane"] for e in evs if "lane" in e))
    if lanes:
        stray = [x for x in used if x not in lanes]
        if stray:
            raise ChartError(f"{where}: event lane(s) {', '.join(stray)} not in lanes: {', '.join(lanes)}")
    else:
        lanes = used
    if used and any("lane" not in e for e in evs):
        raise ChartError(f"{where}: some events have a lane and some do not; give every event a lane, or none")
    if len(lanes) > MAX_LANES:
        raise ChartError(f"{where}: {len(lanes)} lanes; at most {MAX_LANES}")
    seen = set()
    for e in evs:
        key = (e.get("lane"), parse_when(e["when"])[0])
        if lanes and key in seen:
            raise ChartError(f"{where}: two events on {e['when']} in lane {e.get('lane')}; combine them into one")
        seen.add(key)
    return {"title": _text(where + " title", spec["title"], LEN["title"]), "lanes": lanes, "events": evs}


def _map(where: str, spec: Any) -> dict:
    _keys(where, spec, {"title", "nodes", "edges"}, set())
    nodes, edges = spec["nodes"], spec["edges"]
    if not isinstance(nodes, list) or not 2 <= len(nodes) <= MAX_NODES:
        raise ChartError(f"{where}: give 2 to {MAX_NODES} nodes (has {len(nodes) if isinstance(nodes, list) else 0})")
    if not isinstance(edges, list) or not 1 <= len(edges) <= MAX_EDGES:
        raise ChartError(f"{where}: give 1 to {MAX_EDGES} edges (has {len(edges) if isinstance(edges, list) else 0})")
    ns, ids = [], set()
    for k, n in enumerate(nodes, 1):
        nw = f"{where} node {k}"
        _keys(nw, n, {"id", "label"}, {"role", "kind"})
        nid = str(n["id"])
        if nid in ids:
            raise ChartError(f"{nw}: duplicate node id «{nid}»")
        kind = str(n.get("kind") or "org").lower()
        if kind not in ("org", "person"):
            raise ChartError(f"{nw}: kind must be org or person, not «{kind}»")
        ids.add(nid)
        ns.append({"id": nid, "label": _text(nw, n["label"], LEN["node"]),
                   "role": _text(nw + " role", n.get("role") or "", LEN["role"]), "kind": kind})
    es, pairs = [], set()
    for k, e in enumerate(edges, 1):
        ew = f"{where} edge {k}"
        _keys(ew, e, {"from", "to", "label"}, set())
        a, b = str(e["from"]), str(e["to"])
        for end in (a, b):
            if end not in ids:
                raise ChartError(f"{ew}: unknown node id «{end}» (nodes: {', '.join(sorted(ids))})")
        if a == b:
            raise ChartError(f"{ew}: an edge from «{a}» to itself")
        if (a, b) in pairs or (b, a) in pairs:
            raise ChartError(f"{ew}: a second edge between «{a}» and «{b}»; one label per pair")
        pairs.add((a, b))
        es.append({"from": a, "to": b, "label": _text(ew, e["label"], LEN["edge"])})
    linked = {x for p in pairs for x in p}
    alone = [n["id"] for n in ns if n["id"] not in linked]
    if alone:
        raise ChartError(f"{where}: node(s) {', '.join(alone)} have no edge; link them or leave them out")
    out = {"title": _text(where + " title", spec["title"], LEN["title"]), "nodes": ns, "edges": es}
    levels(out, where)          # a map that cannot be laid out legibly is refused here, not at render time
    return out


def charts_path(out_dir: Path, root: Path | None = None) -> Path:
    """reviewed/<week>/charts.yaml, beside the week's other reviewed files (visuals.yaml, voice.yaml)."""
    return (root or ROOT) / "reviewed" / Path(out_dir).name / "charts.yaml"


def load_charts(path: Path) -> dict[str, dict[str, dict]]:
    """The validated charts, or empty ones when the file does not exist. A wrong file raises ChartError."""
    import yaml
    path = Path(path)
    if not path.exists():
        return {"timelines": {}, "maps": {}}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ChartError(f"{path.name}: not valid YAML ({exc})") from exc
    try:
        return validate(data)
    except ChartError as exc:
        raise ChartError(f"{path.name}: {exc}") from exc


def lookup(charts: dict[str, dict[str, dict]], kind: str, cid: str) -> dict | None:
    return (charts.get("timelines" if kind == "timeline" else "maps") or {}).get(cid.strip())


def content_hash(spec: dict) -> str:
    """Changes whenever anything the viewer sees changes: the card cache is keyed on it, so an edit re-renders."""
    return hashlib.sha256(json.dumps(spec, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def chart_text(spec: dict) -> str:
    """Every word a chart puts on screen (for the language guard)."""
    parts = [spec.get("title", "")] + list(spec.get("lanes") or [])
    for e in spec.get("events") or []:
        parts += [e["label"], e.get("lane", ""), e.get("display", "")]
    for n in spec.get("nodes") or []:
        parts += [n["label"], n["role"]]
    parts += [e["label"] for e in spec.get("edges") or []]
    return " ".join(p for p in parts if p)


def marker_problems(marks: list, charts: dict[str, dict[str, dict]] | None, error: str = "") -> list[str]:
    """Shot-list warnings for chart markers: an id charts.yaml does not have, or a charts.yaml that is wrong."""
    used = [m for m in marks if getattr(m, "kind", "") in CHART_KINDS]
    if not used:
        return []
    if error:
        return [f"charts.yaml is wrong, so {len(used)} chart shot(s) fall back to the house animation: {error}"]
    out = []
    for m in used:
        if lookup(charts or {}, m.kind, m.payload) is None:
            out.append(f"[Visual: {m.kind} {m.payload}]: no such {m.kind} in charts.yaml; house animation instead")
    return out


def prompt_block(charts: dict[str, dict[str, dict]] | None) -> str:
    """The charts the director may place, with enough of their content to match them to the narration."""
    lines = []
    for cid, t in ((charts or {}).get("timelines") or {}).items():
        ev = "; ".join(f"{e['when']}: {e['label']}" for e in t["events"])
        lines.append(f'<chart kind="timeline" id="{cid}" title="{t["title"]}">{ev}</chart>')
    for cid, m in ((charts or {}).get("maps") or {}).items():
        names = {n["id"]: n["label"] for n in m["nodes"]}
        rel = "; ".join(f"{names[e['from']]} {e['label']} {names[e['to']]}" for e in m["edges"])
        lines.append(f'<chart kind="map" id="{cid}" title="{m["title"]}">{rel}</chart>')
    return "\n".join(lines)


# ── Text measure (an estimate: the boxes are sized for it with room to spare) ─
WIDTH = {"display": 0.62, "body": 0.54, "mono": 0.68}


def wrap(text: str, width_px: float, size_px: float, face: str = "body") -> list[str]:
    """Greedy word wrap with an average glyph width per face; a word longer than the line stays whole."""
    per = max(1, int(width_px / (size_px * WIDTH[face])))
    lines: list[str] = []
    for word in text.split():
        if lines and len(lines[-1]) + 1 + len(word) <= per:
            lines[-1] += " " + word
        else:
            lines.append(word)
    return lines or [""]


def _fits(text: str, width_px: float, size_px: float, face: str, max_lines: int) -> bool:
    lines = wrap(text, width_px, size_px, face)
    return len(lines) <= max_lines and all(len(l) * size_px * WIDTH[face] <= width_px * 1.02 for l in lines)


def _fit_size(texts: list[str], width_px: float, sizes: list[float], face: str, max_lines: int) -> float | None:
    for s in sizes:
        if all(_fits(t, width_px, s, face, max_lines) for t in texts):
            return s
    return None


def _steps(hi: float, lo: float, n: int = 6) -> list[float]:
    return [hi - (hi - lo) * k / (n - 1) for k in range(n)]


# ── Shared page parts ────────────────────────────────────────────────────────
@dataclass
class Box:
    x: float
    y: float
    w: float
    h: float

    def overlaps(self, o: "Box", pad: float = 0.0) -> bool:
        return (self.x < o.x + o.w + pad and o.x < self.x + self.w + pad
                and self.y < o.y + o.h + pad and o.y < self.y + self.h + pad)

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2


def _title(text: str, w: int, h: int) -> tuple[float, int]:
    size = _fit_size([text], w * 0.66, _steps(h * 0.058, h * 0.04), "display", 2) or h * 0.04
    return size, len(wrap(text, w * 0.66, size, "display"))


CHART_CSS = """@keyframes c-rise{{from{{opacity:0;translate:0 .45em}}}}
@keyframes c-fade{{from{{opacity:0}}}}
@keyframes c-pop{{from{{opacity:0;scale:.2}}}}
@keyframes c-draw{{from{{stroke-dashoffset:1}}}}
@keyframes c-grow{{from{{scale:0 1}}}}
.ct{{position:absolute;left:{tx:.0f}px;top:{ty:.0f}px;max-width:{tw:.0f}px;font:800 {ts:.1f}px/1.12 {display};
letter-spacing:-.025em;color:{text};text-align:start;animation:c-rise .45s cubic-bezier(.2,.7,.2,1) both}}
.ctbar{{position:absolute;left:{tx:.0f}px;height:{bh:.1f}px;width:{bw:.0f}px;background:{foil};transform-origin:left;
animation:c-grow .5s cubic-bezier(.2,.7,.2,1) .25s both}}
.a-rise{{animation:c-rise .4s cubic-bezier(.2,.7,.2,1) both}}
.a-fade{{animation:c-fade .35s ease-out both}}
.a-pop{{animation:c-pop .3s cubic-bezier(.2,.9,.3,1.3) both;transform-box:fill-box;transform-origin:center}}
.a-draw{{stroke-dasharray:1 1;animation:c-draw .5s ease-in-out both}}
svg{{position:absolute;inset:0;overflow:visible}}"""


def _css(title_size: float, title_lines: int, w: int, h: int, t: Theme, bar: bool) -> tuple[str, float]:
    """The shared CSS and the y where the title block ends."""
    ty = h * TITLE_TOP
    end = ty + title_lines * title_size * 1.12
    css = CHART_CSS.format(tx=w * 0.06, ty=ty, tw=w * 0.66, ts=title_size, display=t.display, text=t.text,
                           bh=h * 0.008, bw=w * 0.07, foil=t.bar)
    if bar:
        css += f"\n.ctbar{{top:{end + h * 0.022:.0f}px}}"
        end += h * 0.03
    return css, end


def _d(s: float) -> str:
    return f"animation-delay:{s:.2f}s"


def _e(s: str) -> str:
    return html.escape(s, quote=True)


# ── Timeline ─────────────────────────────────────────────────────────────────
@dataclass
class TimelineLayout:
    mode: str                                  # horizontal | vertical
    rtl: bool
    title_size: float
    title_lines: int
    font: float                                # event label size
    date_font: float
    columns: list[str] = field(default_factory=list)       # date text per column (horizontal) or per row
    events: list[dict] = field(default_factory=list)       # {label, lane, date, box: Box, dot: (x, y), column}
    lanes: list[dict] = field(default_factory=list)        # {name, colour, box: Box (its name), y}
    axis: tuple[float, float, float, float] = (0, 0, 0, 0)  # x1, y1, x2, y2
    dates: list[dict] = field(default_factory=list)        # {text, box: Box}
    grid: list[tuple[float, float, float]] = field(default_factory=list)   # x, y1, y2

    def boxes(self) -> list[Box]:
        return [e["box"] for e in self.events] + [d["box"] for d in self.dates] + [l["box"] for l in self.lanes]


def _sorted_events(spec: dict, lang: str) -> list[dict]:
    rows = []
    for k, e in enumerate(spec["events"]):
        key, shown = parse_when(e["when"], lang)
        rows.append(dict(e, key=key, date=e.get("display") or shown, order=k))
    return sorted(rows, key=lambda r: (r["key"], r["order"]))


def timeline_layout(spec: dict, w: int, h: int, lang: str = "en", theme: Theme = HOUSE,
                    mode: str | None = None) -> TimelineLayout:
    """Horizontal when the dates fit across (up to HORIZONTAL_MAX_COLUMNS and every label fits its box);
    otherwise top to bottom. Arabic runs from the right."""
    rtl = lang == "ar"
    evs = _sorted_events(spec, lang)
    lanes = spec.get("lanes") or []
    ts, tl = _title(spec["title"], w, h)
    _, top = _css(ts, tl, w, h, theme, False)
    if mode != "vertical":
        lay = _horizontal(evs, lanes, w, h, top, theme, ts, tl)
        if lay or mode == "horizontal":
            if not lay:
                raise ChartError(f"timeline «{spec['title']}»: the labels do not fit across; shorten them")
            return _mirror(lay, w) if rtl else lay
    lay = _vertical(evs, lanes, w, h, top, theme, ts, tl)
    if not lay:
        raise ChartError(f"timeline «{spec['title']}»: {len(evs)} events do not fit; shorten the labels or split it")
    return _mirror(lay, w) if rtl else lay


def _horizontal(evs, lanes, w, h, top, t: Theme, ts, tl) -> TimelineLayout | None:
    if lanes:
        cols = sorted({e["key"] for e in evs})
        col_of = {k: n for n, k in enumerate(cols)}
        col_text = [next(e["date"] for e in evs if e["key"] == k) for k in cols]
    else:
        col_of, col_text = None, [e["date"] for e in evs]
    n = len(col_text)
    if n > HORIZONTAL_MAX_COLUMNS:
        return None
    mx = w * 0.06
    gutter = w * 0.13 if lanes else 0.0
    x0, x1 = mx + gutter, w - mx
    colw = (x1 - x0) / n
    box_w = colw * 0.88
    # dates: one line if they fit, else two (an Arabic «النصف الثاني 2024» is long)
    date_font, date_lines = None, 1
    for lines in (1, 2):
        date_font = _fit_size(col_text, box_w, _steps(h * 0.03, h * 0.02, 5), "mono", lines)
        if date_font:
            date_lines = max(len(wrap(x, box_w, date_font, "mono")) for x in col_text)
            break
    if date_font is None:
        return None
    date_y = max(top + h * 0.06, h * 0.26)
    axis_y = date_y + date_lines * date_font * 1.2 + h * 0.03
    bottom = h * SAFE_BOTTOM
    nl = max(1, len(lanes))
    lane_h = (bottom - (axis_y + h * 0.03)) / nl
    label_top = h * 0.045                                    # dot, then the label under it
    sizes = _steps(h * (0.038 if nl == 1 else 0.031 if nl <= 2 else 0.027), h * 0.021)
    font = None
    for s in sizes:
        max_lines = min(5, int((lane_h - label_top - h * 0.012) // (s * 1.25)))
        if max_lines >= 1 and all(_fits(e["label"], box_w, s, "body", max_lines) for e in evs):
            font = s
            break
    if font is None:
        return None
    if not lanes:     # one lane: the whole block sits in the middle of the space under the title
        tallest = max(len(wrap(e["label"], box_w, font, "body")) for e in evs) * font * 1.25
        block = (axis_y - date_y) + h * 0.045 + tallest
        shift = max(0.0, ((bottom + max(top + h * 0.04, h * 0.22)) / 2 - block / 2) - date_y)
        date_y, axis_y = date_y + shift, axis_y + shift
    lay = TimelineLayout("horizontal", False, ts, tl, font, date_font, columns=col_text)
    lay.axis = (x0 - colw * 0.1, axis_y, x1 + colw * 0.1, axis_y)
    for k, text in enumerate(col_text):
        cx = x0 + colw * (k + 0.5)
        lines = len(wrap(text, box_w, date_font, "mono"))
        y = axis_y - h * 0.03 - lines * date_font * 1.2
        lay.dates.append({"text": text, "box": Box(cx - box_w / 2, y, box_w, lines * date_font * 1.2), "x": cx})
    lane_font = (_fit_size(lanes, gutter * 0.9, _steps(h * 0.024, h * 0.017, 4), "mono", 2) or h * 0.017) if lanes else 0
    for i, name in enumerate(lanes):
        dot_y = axis_y + h * 0.03 + i * lane_h + h * 0.02
        lines = len(wrap(name, gutter * 0.9, lane_font, "mono"))
        lay.lanes.append({"name": name, "colour": t.lanes[i % len(t.lanes)], "font": lane_font,
                          "box": Box(mx, dot_y - lane_font * 0.62, gutter * 0.9, lines * lane_font * 1.25), "y": dot_y})
    lowest: dict[int, float] = {}
    for e in evs:
        k = col_of[e["key"]] if col_of is not None else evs.index(e)
        i = lanes.index(e["lane"]) if lanes else 0
        cx = x0 + colw * (k + 0.5)
        lane_y = axis_y + h * 0.03 + i * lane_h
        lines = len(wrap(e["label"], box_w, font, "body"))
        dot = (cx, axis_y) if not lanes else (cx, lane_y + h * 0.02)
        y = (axis_y + h * 0.045) if not lanes else lane_y + label_top
        lowest[k] = max(lowest.get(k, 0.0), dot[1])
        lay.events.append({"label": e["label"], "lane": e.get("lane"), "date": e["date"], "column": k,
                           "colour": t.lanes[i % len(t.lanes)] if lanes else t.text, "dot": dot,
                           "box": Box(cx - box_w / 2, y, box_w, lines * font * 1.25)})
    if lanes:          # a faint drop line ties each date to its lowest event
        lay.grid = [(x0 + colw * (k + 0.5), axis_y, y) for k, y in sorted(lowest.items())]
    return lay


def _vertical(evs, lanes, w, h, top, t: Theme, ts, tl) -> TimelineLayout | None:
    mx = w * 0.06
    y0 = max(top + h * (0.08 if lanes else 0.05), h * 0.25)
    y1 = h * SAFE_BOTTOM
    n = len(evs)
    rh = (y1 - y0) / n
    date_texts = [e["date"] for e in evs]
    date_w = w * 0.2
    axis_x = mx + date_w + w * 0.02
    lab_x = axis_x + w * 0.03
    lab_w = w - mx - lab_x
    date_font = _fit_size(date_texts, date_w, _steps(min(h * 0.03, rh * 0.5), h * 0.017), "mono", 1)
    font = None
    for s in _steps(min(h * 0.034, rh * 0.62), h * 0.02):
        max_lines = int((rh * 0.92) // (s * 1.22))
        if max_lines >= 1 and all(_fits(e["label"], lab_w, s, "body", max_lines) for e in evs):
            font = s
            break
    if font is None or date_font is None:
        return None
    lay = TimelineLayout("vertical", False, ts, tl, font, date_font, columns=date_texts)
    lay.axis = (axis_x, y0, axis_x, y1 - rh * 0.3)
    for k, e in enumerate(evs):
        cy = y0 + rh * (k + 0.5) - rh * 0.25
        i = lanes.index(e["lane"]) if lanes else 0
        lines = len(wrap(e["label"], lab_w, font, "body"))
        bh = lines * font * 1.22
        tw = len(e["date"]) * date_font * WIDTH["mono"]
        lay.dates.append({"text": e["date"], "box": Box(axis_x - w * 0.02 - tw, cy - date_font * 0.6, tw, date_font * 1.2)})
        lay.events.append({"label": e["label"], "lane": e.get("lane"), "date": e["date"], "column": k,
                           "colour": t.lanes[i % len(t.lanes)] if lanes else t.text, "dot": (axis_x, cy),
                           "box": Box(lab_x, cy - font * 0.61, lab_w, bh)})
    if lanes:                                     # a legend under the title: one swatch and name per lane
        lf = h * 0.022
        x = mx
        for i, name in enumerate(lanes):
            tw = len(name) * lf * WIDTH["mono"] + lf * 1.4
            lay.lanes.append({"name": name, "colour": t.lanes[i % len(t.lanes)], "font": lf,
                              "box": Box(x, y0 - h * 0.065, tw, lf * 1.25), "y": y0 - h * 0.065})
            x += tw + w * 0.025
    return lay


def _mirror(lay: TimelineLayout, w: int) -> TimelineLayout:
    """Right to left: every x reflected (the page itself stays left to right, so nothing else moves)."""
    def m(b: Box) -> Box:
        return Box(w - b.x - b.w, b.y, b.w, b.h)
    lay.rtl = True
    x1, y1, x2, y2 = lay.axis
    lay.axis = (w - x1, y1, w - x2, y2)
    for e in lay.events:
        e["box"], e["dot"] = m(e["box"]), (w - e["dot"][0], e["dot"][1])
    for d in lay.dates:
        d["box"] = m(d["box"])
    for l in lay.lanes:
        l["box"] = m(l["box"])
    lay.grid = [(w - x, a, b) for x, a, b in lay.grid]
    return lay


def timeline_html(spec: dict, w: int, h: int, lang: str = "en", theme: Theme = HOUSE) -> str:
    from pipeline.post.visual_assets import _page, text_dir
    t = theme
    lay = timeline_layout(spec, w, h, lang, t)
    css, _ = _css(lay.title_size, lay.title_lines, w, h, t, False)
    align = "right" if lay.rtl else "left"
    css += f"""
.ev{{position:absolute;font:500 {lay.font:.1f}px/1.25 {t.body};color:{t.text};hyphens:none;overflow-wrap:normal}}
.ev.h{{text-align:center;background:{t.ground}}} .ev.v{{text-align:{align};line-height:1.22}}
.dt{{position:absolute;font:600 {lay.date_font:.1f}px/1.2 {t.mono};letter-spacing:.04em;color:{t.soft}}}
.dt.h{{text-align:center;display:flex;flex-direction:column;justify-content:flex-end}} .dt.v{{white-space:nowrap}} .dt.v{{text-align:{'left' if lay.rtl else 'right'}}}
.ln{{position:absolute;font:700 VAR/1.25 {t.mono};letter-spacing:.08em;text-transform:uppercase}}"""
    x1, y1, x2, y2 = lay.axis
    n = len(lay.events)
    step = min(0.32, 2.4 / max(1, n))
    start = 0.75                                     # after the title and the axis
    svg, body = [], []
    stroke = max(1.5, h * 0.004)
    svg.append(f'<path class="a-draw" pathLength="1" d="M{x1:.1f},{y1:.1f} L{x2:.1f},{y2:.1f}" stroke="{t.rule}" '
               f'stroke-width="{stroke:.1f}" fill="none" stroke-linecap="round" style="{_d(0.25)}"/>')
    order = sorted(range(n), key=lambda k: (lay.events[k]["column"], k))
    col_delay = {}
    for rank, k in enumerate(order):
        col_delay.setdefault(lay.events[k]["column"], start + rank * step)
    for gx, ga, gb in lay.grid:
        svg.append(f'<path d="M{gx:.1f},{ga:.1f} L{gx:.1f},{gb:.1f}" stroke="{t.line}" stroke-opacity=".35" '
                   f'stroke-width="{max(1, h * 0.0015):.1f}" stroke-dasharray="{h * 0.006:.1f} {h * 0.008:.1f}" '
                   f'class="a-fade" style="{_d(start)}"/>')
    kind = "h" if lay.mode == "horizontal" else "v"
    for c, d in enumerate(lay.dates):
        b = d["box"]
        delay = col_delay.get(c, start) if lay.mode == "horizontal" else start + c * step
        body.append(f'<div class="dt {kind} a-fade" dir="{text_dir(d["text"])}" style="left:{b.x:.1f}px;top:{b.y:.1f}px;width:{b.w + 2:.1f}px;'
                    f'height:{b.h:.1f}px;{_d(delay)}">{_e(d["text"])}</div>')
    r = max(3.0, h * 0.009)
    for rank, k in enumerate(order):
        e = lay.events[k]
        delay = start + rank * step
        b = e["box"]
        dx, dy = e["dot"]
        svg.append(f'<circle class="a-pop" cx="{dx:.1f}" cy="{dy:.1f}" r="{r:.1f}" fill="{e["colour"]}" '
                   f'stroke="{t.ground}" stroke-width="{r * 0.5:.1f}" style="{_d(delay)}"/>')
        body.append(f'<div class="ev {kind} a-rise" dir="{text_dir(e["label"])}" style="left:{b.x:.1f}px;top:{b.y:.1f}px;width:{b.w:.1f}px;'
                    f'{_d(delay + 0.08)}">{_e(e["label"])}</div>')
    for i, l in enumerate(lay.lanes):
        b = l["box"]
        sw = l["font"] * 0.7
        swatch = (f'<span style="display:inline-block;width:{sw:.1f}px;height:{sw:.1f}px;border-radius:50%;'
                  f'background:{l["colour"]};margin-inline-end:{sw * 0.6:.1f}px;vertical-align:.05em"></span>')
        body.append(f'<div class="ln a-fade" dir="{text_dir(l["name"])}" style="left:{b.x:.1f}px;top:{b.y:.1f}px;width:{b.w + 4:.1f}px;'
                    f'font-size:{l["font"]:.1f}px;color:{l["colour"]};text-align:{align};{_d(start - 0.2 + i * 0.1)}">'
                    f'{swatch}{_e(l["name"])}</div>')
    css = css.replace("VAR", f"{h * 0.022:.1f}px")
    page = (f'<div class="ct" dir="{text_dir(spec["title"])}">{_e(spec["title"])}</div>'
            f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{"".join(svg)}</svg>{"".join(body)}')
    return _page(page, w, h, css, bg=t.ground, fg=t.text, accent=t.accent, theme=t)


# ── Relationship map ─────────────────────────────────────────────────────────
def levels(spec: dict, where: str = "map") -> list[list[str]]:
    """Nodes in rows, top to bottom: every edge points down where it can (longest path from the nodes nothing points
    to, with cycles broken in file order), a node that only points down sits right above what it points to, and
    the order inside a row follows the rows next to it (fewer crossings). Deterministic."""
    ids = [n["id"] for n in spec["nodes"]]
    out_e = {i: [] for i in ids}
    for e in spec["edges"]:
        out_e[e["from"]].append(e["to"])
    state, back = {}, set()

    def dfs(u):
        state[u] = 1
        for v in out_e[u]:
            if state.get(v) == 1:
                back.add((u, v))
            elif v not in state:
                dfs(v)
        state[u] = 2
    for i in ids:
        if i not in state:
            dfs(i)
    dag = [(e["from"], e["to"]) for e in spec["edges"] if (e["from"], e["to"]) not in back]
    parents = {i: [a for a, b in dag if b == i] for i in ids}
    children = {i: [b for a, b in dag if a == i] for i in ids}
    level: dict[str, int] = {}

    def lv(i, seen=()):
        if i not in level:
            level[i] = 0 if not parents[i] else 1 + max(lv(p) for p in parents[i])
        return level[i]
    for i in ids:
        lv(i)
    for i in ids:              # a source sits right above the nearest thing it points to
        if not parents[i] and children[i]:
            level[i] = max(0, min(level[c] for c in children[i]) - 1)
    depth = max(level.values()) + 1
    if depth > MAX_LEVELS:
        raise ChartError(f"{where}: {depth} levels deep; at most {MAX_LEVELS} read on screen (shorten the chain)")
    rows = [[i for i in ids if level[i] == r] for r in range(depth)]
    rows = [r for r in rows if r]
    wide = [len(r) for r in rows if len(r) > MAX_PER_LEVEL]
    if wide:
        raise ChartError(f"{where}: {max(wide)} nodes on one level; at most {MAX_PER_LEVEL} (split the map in two)")
    linked = {i: set() for i in ids}
    for e in spec["edges"]:
        linked[e["from"]].add(e["to"])
        linked[e["to"]].add(e["from"])
    pos = {i: k for r in rows for k, i in enumerate(r)}
    for _ in range(3):                          # barycentre sweeps, down then up
        for seq in (range(1, len(rows)), range(len(rows) - 2, -1, -1)):
            for r in seq:
                near = set(rows[r - 1] if r > 0 else []) | set(rows[r + 1] if r + 1 < len(rows) else [])

                def bary(i, near=near, r=r):
                    xs = [pos[j] / max(1, len(rows[[k for k, row in enumerate(rows) if j in row][0]]) - 1)
                          for j in linked[i] if j in near]
                    return sum(xs) / len(xs) if xs else pos[i] / max(1, len(rows[r]) - 1)
                rows[r] = sorted(rows[r], key=lambda i: (bary(i), pos[i]))
                pos.update({i: k for k, i in enumerate(rows[r])})
    return rows


@dataclass
class MapLayout:
    title_size: float
    title_lines: int
    name_font: float
    role_font: float
    edge_font: float
    boxes: dict[str, Box]
    rows: list[list[str]]
    edges: list[dict]          # {from, to, label, d (svg path), arrow (svg path), label_box: Box}


def _pack(targets: list[float], sep: float, lo: float, hi: float) -> list[float]:
    xs = list(targets)
    for i in range(len(xs)):
        xs[i] = max(xs[i], lo if i == 0 else xs[i - 1] + sep)
    for i in reversed(range(len(xs))):
        xs[i] = min(xs[i], hi if i == len(xs) - 1 else xs[i + 1] - sep)
    for i in range(len(xs)):
        xs[i] = max(xs[i], lo if i == 0 else xs[i - 1] + sep)
    return xs


def map_layout(spec: dict, w: int, h: int, theme: Theme = HOUSE) -> MapLayout:
    rows = levels(spec)
    nodes = {n["id"]: n for n in spec["nodes"]}
    ts, tl = _title(spec["title"], w, h)
    _, top = _css(ts, tl, w, h, theme, True)
    mx = w * 0.05
    widest = max(len(r) for r in rows)
    gap = w * 0.03
    box_w = min(w * 0.21, (w - 2 * mx - (widest - 1) * gap) / widest)
    pad = h * 0.018
    nr = len(rows)
    y0, y1 = max(top + h * 0.035, h * 0.22), h * SAFE_BOTTOM
    name_font = role_font = None
    for k in range(6):
        nf = h * (0.034 - 0.0024 * k)
        rf = h * (0.023 - 0.0014 * k)
        ok = all(_fits(n["label"], box_w - 2 * pad, nf, "display", 2) for n in nodes.values()) and \
            all(_fits(n["role"], box_w - 2 * pad, rf, "body", 2) for n in nodes.values() if n["role"])
        if not ok:
            continue
        name_l = max(len(wrap(n["label"], box_w - 2 * pad, nf, "display")) for n in nodes.values())
        role_l = max((len(wrap(n["role"], box_w - 2 * pad, rf, "body")) for n in nodes.values() if n["role"]), default=0)
        bh = 2 * pad + name_l * nf * 1.12 + (role_l * rf * 1.3 + h * 0.008 if role_l else 0)
        vgap = (y1 - y0 - nr * bh) / max(1, nr - 1) if nr > 1 else h
        if vgap >= h * 0.06:
            name_font, role_font = nf, rf
            break
    if name_font is None:
        raise ChartError(f"map «{spec['title']}»: the boxes do not fit; shorten the labels and roles or split the map")
    vgap = min(vgap, h * 0.2)
    block = nr * bh + (nr - 1) * vgap
    ys = [y0 + (y1 - y0 - block) / 2 + r * (bh + vgap) for r in range(nr)]
    # x: rows start evenly spread and centred, then each row moves toward the nodes it links to
    sep = box_w + gap
    lo, hi = mx + box_w / 2, w - mx - box_w / 2
    cx: dict[str, float] = {}
    for r in rows:
        width = (len(r) - 1) * sep
        for k, i in enumerate(r):
            cx[i] = w / 2 - width / 2 + k * sep
    links = {i: [] for i in nodes}
    for e in spec["edges"]:
        links[e["from"]].append(e["to"])
        links[e["to"]].append(e["from"])
    wide_r = max(range(nr), key=lambda r: len(rows[r]))
    for _ in range(4):
        for r in list(range(wide_r + 1, nr)) + list(range(wide_r - 1, -1, -1)):
            targets = []
            for i in rows[r]:
                xs = [cx[j] for j in links[i]]
                targets.append(sum(xs) / len(xs) if xs else cx[i])
            for i, x in zip(rows[r], _pack(targets, sep, lo, hi)):
                cx[i] = x
    boxes = {i: Box(cx[i] - box_w / 2, ys[r], box_w, bh) for r, row in enumerate(rows) for i in row}
    row_of = {i: r for r, row in enumerate(rows) for i in row}
    edge_font = h * 0.02
    edges = _route(spec["edges"], boxes, row_of, rows, ys, bh, vgap, w, h, edge_font)
    return MapLayout(ts, tl, name_font, role_font, edge_font, boxes, rows, edges)


def _route(edges, boxes, row_of, rows, ys, bh, vgap, w, h, ef) -> list[dict]:
    """Each edge as an SVG path between box edges (spread along the side when several leave one box), detouring
    through a gap when it would cross a box in a row it passes; its label on a plate in the open space."""
    out: list[dict] = []
    # where along a box's bottom/top each edge attaches: spread by the x of the other end
    ends: dict[tuple[str, str], list[tuple[float, int]]] = {}
    for k, e in enumerate(edges):
        a, b = e["from"], e["to"]
        ra, rb = row_of[a], row_of[b]
        side_a = "b" if ra <= rb else "t"
        side_b = "t" if ra < rb else "b"
        ends.setdefault((a, side_a), []).append((boxes[b].cx, k))
        ends.setdefault((b, side_b), []).append((boxes[a].cx, k))
    anchor: dict[tuple[int, str], tuple[float, float]] = {}
    for (node, side), lst in ends.items():
        bx = boxes[node]
        lst.sort()
        for j, (_, k) in enumerate(lst):
            off = (j - (len(lst) - 1) / 2) * min(bx.w * 0.22, bx.w * 0.7 / max(1, len(lst) - 1) if len(lst) > 1 else 0)
            y = bx.y + bx.h if side == "b" else bx.y
            anchor[(k, node)] = (bx.cx + off, y)
    margin = w * 0.012
    placed: list[Box] = []
    for k, e in enumerate(edges):
        a, b = e["from"], e["to"]
        (x0, y0), (x1, y1) = anchor[(k, a)], anchor[(k, b)]
        ra, rb = row_of[a], row_of[b]
        pts = [(x0, y0)]
        if ra == rb:                                 # same row: a U under the row
            dip = y0 + vgap * 0.55
            d = f"M{x0:.1f},{y0:.1f} C{x0:.1f},{dip:.1f} {x1:.1f},{dip:.1f} {x1:.1f},{y1:.1f}"
            tip = (x1, y1, -1)
            segs = [((x0 + x1) / 2, y0 + vgap * 0.41)]
        else:
            down = rb > ra
            for r in (range(ra + 1, rb) if down else range(ra - 1, rb, -1)):   # rows the edge passes
                ytop, ybot = ys[r], ys[r] + bh
                # where the straight line from here to the end would be at this row
                px, py = pts[-1]
                ym = (ytop + ybot) / 2
                xm = px + (x1 - px) * (ym - py) / (y1 - py)
                free = _free_x(xm, [boxes[i] for i in rows[r]], margin, w)
                if free is not None and abs(free - xm) > 0.5:
                    pts += [(free, ytop - h * 0.01) if down else (free, ybot + h * 0.01),
                            (free, ybot + h * 0.01) if down else (free, ytop - h * 0.01)]
            pts.append((x1, y1))
            d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
            for (px, py), (qx, qy) in zip(pts, pts[1:]):
                if abs(px - qx) < 0.5:
                    d += f" L{qx:.1f},{qy:.1f}"
                else:
                    my = (py + qy) / 2
                    d += f" C{px:.1f},{my:.1f} {qx:.1f},{my:.1f} {qx:.1f},{qy:.1f}"
            tip = (x1, y1, 1 if down else -1)
            # the label sits on the first curve, in the gap right after the start
            (px, py), (qx, qy) = pts[0], pts[1]
            segs = [(_bez(px, py, qx, qy, t)) for t in (0.5, 0.62, 0.38, 0.72, 0.28)]
        tw = len(e["label"]) * ef * WIDTH["mono"] + ef * 1.1
        th = ef * 1.6
        label_box = None
        for (lx, ly) in segs:
            cand = Box(lx - tw / 2, ly - th / 2, tw, th)
            if not any(cand.overlaps(o, ef * 0.25) for o in placed) and \
               not any(cand.overlaps(bx, ef * 0.2) for bx in boxes.values()):
                label_box = cand
                break
        if label_box is None:
            lx, ly = segs[0]
            label_box = Box(lx - tw / 2, ly - th / 2, tw, th)
        placed.append(label_box)
        ax, ay, sgn = tip
        s = h * 0.012
        arrow = f"M{ax - s * 0.75:.1f},{ay - sgn * s * 1.3:.1f} L{ax:.1f},{ay:.1f} L{ax + s * 0.75:.1f},{ay - sgn * s * 1.3:.1f}"
        out.append({"from": a, "to": b, "label": e["label"], "d": d, "arrow": arrow, "label_box": label_box,
                    "points": pts if ra != rb else [(x0, y0), (x1, y1)]})
    return out


def _bez(px, py, qx, qy, t):
    """A point on the vertical S-curve from (px, py) to (qx, qy) used for every edge."""
    my = (py + qy) / 2
    u = 1 - t
    x = u ** 3 * px + 3 * u * u * t * px + 3 * u * t * t * qx + t ** 3 * qx
    y = u ** 3 * py + 3 * u * u * t * my + 3 * u * t * t * my + t ** 3 * qy
    return x, y


def _free_x(x: float, row: list[Box], margin: float, w: int) -> float | None:
    """x itself when no box in the row is there; otherwise the middle of the nearest gap."""
    if not any(b.x - margin <= x <= b.x + b.w + margin for b in row):
        return None
    edges = sorted(row, key=lambda b: b.x)
    gaps = [(max(0, edges[0].x - 2 * margin), edges[0].x - margin)] if edges[0].x > 3 * margin else []
    gaps += [(a.x + a.w + margin, b.x - margin) for a, b in zip(edges, edges[1:]) if b.x - (a.x + a.w) > 2 * margin]
    last = edges[-1].x + edges[-1].w
    if w - last > 3 * margin:
        gaps.append((last + margin, min(w, last + 2 * margin)))
    if not gaps:
        return None
    return min(((a + b) / 2 for a, b in gaps), key=lambda g: abs(g - x))


def map_html(spec: dict, w: int, h: int, lang: str = "en", theme: Theme = HOUSE) -> str:
    from pipeline.post.visual_assets import _page, text_dir
    t = theme
    lay = map_layout(spec, w, h, t)
    css, _ = _css(lay.title_size, lay.title_lines, w, h, t, True)
    pad = h * 0.018
    css += f"""
.nd{{position:absolute;box-sizing:border-box;padding:{pad:.1f}px;display:flex;flex-direction:column;align-items:center;
justify-content:center;text-align:center;gap:{h * 0.008:.1f}px;background:{t.panel};border:{max(1, h * 0.0022):.1f}px solid {t.line};
border-radius:{h * 0.008:.1f}px}}
.nd.person{{background:{t.ground};border-color:{t.quiet};border-radius:{h * 0.06:.1f}px}}
.nm{{font:800 {lay.name_font:.1f}px/1.12 {t.display};letter-spacing:-.015em;color:{t.text};hyphens:none;overflow-wrap:normal}}
.rl{{font:500 {lay.role_font:.1f}px/1.3 {t.body};color:{t.soft}}}
.el{{position:absolute;box-sizing:border-box;display:flex;align-items:center;justify-content:center;background:{t.ground};
font:700 {lay.edge_font:.1f}px/1 {t.mono};letter-spacing:.08em;text-transform:uppercase;color:{t.quiet};white-space:nowrap}}"""
    order = [i for row in lay.rows for i in row]
    nodes = {n["id"]: n for n in spec["nodes"]}
    step_n = min(0.14, 1.4 / len(order))
    body, svg = [], []
    for k, i in enumerate(order):
        b, n = lay.boxes[i], nodes[i]
        role = f'<div class="rl" dir="{text_dir(n["role"])}">{_e(n["role"])}</div>' if n["role"] else ""
        body.append(f'<div class="nd {n["kind"]} a-rise" style="left:{b.x:.1f}px;top:{b.y:.1f}px;width:{b.w:.1f}px;'
                    f'height:{b.h:.1f}px;{_d(0.35 + k * step_n)}"><div class="nm" dir="{text_dir(n["label"])}">{_e(n["label"])}</div>{role}</div>')
    start = 0.35 + len(order) * step_n + 0.15
    step_e = min(0.14, 1.8 / max(1, len(lay.edges)))
    sw = max(1.5, h * 0.0028)
    for k, e in enumerate(lay.edges):
        delay = start + k * step_e
        svg.append(f'<path class="a-draw" pathLength="1" d="{e["d"]}" fill="none" stroke="{t.quiet}" stroke-width="{sw:.1f}" '
                   f'stroke-linecap="round" style="{_d(delay)}"/>')
        svg.append(f'<path class="a-fade" d="{e["arrow"]}" fill="none" stroke="{t.quiet}" stroke-width="{sw:.1f}" '
                   f'stroke-linecap="round" stroke-linejoin="round" style="{_d(delay + 0.4)}"/>')
        b = e["label_box"]
        body.append(f'<div class="el a-fade" dir="{text_dir(e["label"])}" style="left:{b.x:.1f}px;top:{b.y:.1f}px;width:{b.w:.1f}px;'
                    f'height:{b.h:.1f}px;{_d(delay + 0.3)}">{_e(e["label"])}</div>')
    page = (f'<div class="ct" dir="{text_dir(spec["title"])}">{_e(spec["title"])}</div><div class="ctbar"></div>'
            f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{"".join(svg)}</svg>{"".join(body)}')
    return _page(page, w, h, css, bg=t.ground, fg=t.text, accent=t.accent, theme=t)


# ── For the asset build ──────────────────────────────────────────────────────
def chart_html(kind: str, spec: dict, w: int, h: int, lang: str = "en", theme: Theme = HOUSE) -> str:
    return timeline_html(spec, w, h, lang, theme) if kind == "timeline" else map_html(spec, w, h, lang, theme)


def intro_seconds(kind: str, spec: dict) -> float:
    """How long the build-in runs (the frames Renderer.animate must seek); the card then holds still."""
    if kind == "timeline":
        n = len(spec["events"])
        return round(0.75 + n * min(0.32, 2.4 / n) + 0.5, 2)
    n, m = len(spec["nodes"]), len(spec["edges"])
    return round(0.35 + n * min(0.14, 1.4 / n) + 0.15 + (m - 1) * min(0.14, 1.8 / m) + 0.75, 2)
