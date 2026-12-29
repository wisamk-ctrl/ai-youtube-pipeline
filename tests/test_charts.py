"""Explainer charts (founder 2026-11-30): a timeline and a relationship map from reviewed/<week>/charts.yaml."""

import re
import itertools

import pytest
import yaml

from pipeline.post import charts
from pipeline.post.charts import ChartError

SAMPLE = yaml.safe_load("""
timelines:
  uae-ai-buildout:
    title: "SAMPLE: what happened when"
    lanes: [G42, MGX]
    events:
      - {when: "2018", label: "Sample founding", lane: G42}
      - {when: "2023-10", label: "Sample unit formed from three others", lane: G42}
      - {when: "H1 2024", label: "Sample investment firm set up", lane: MGX}
      - {when: "Q3 2024", label: "Sample fund joined", lane: MGX}
maps:
  g42-family:
    title: "SAMPLE: who owns what"
    nodes:
      - {id: chair, label: "Sample Chair", role: "Chairs both", kind: person}
      - {id: g42, label: G42, role: "Sample holding company"}
      - {id: mgx, label: MGX, role: "Sample investment firm"}
      - {id: core42, label: Core42, role: "Sample cloud unit"}
      - {id: khazna, label: Khazna, role: "Sample data centres"}
      - {id: inception, label: Inception, role: "Sample products"}
      - {id: atrc, label: ATRC, role: "Advanced Technology Research Council"}
      - {id: ai71, label: AI71, role: "Sample applied AI"}
      - {id: mbzuai, label: MBZUAI, role: "Sample university"}
    edges:
      - {from: chair, to: g42, label: chairs}
      - {from: chair, to: mgx, label: chairs}
      - {from: g42, to: core42, label: owns}
      - {from: g42, to: khazna, label: owns}
      - {from: g42, to: inception, label: owns}
      - {from: mgx, to: g42, label: "invested in"}
      - {from: atrc, to: ai71, label: "set up"}
      - {from: g42, to: mbzuai, label: partner}
""")


def _valid():
    return charts.validate(SAMPLE)


# ── Schema ───────────────────────────────────────────────────────────────────
def test_sample_validates_and_dates_sort():
    c = _valid()
    assert set(c["timelines"]) == {"uae-ai-buildout"} and set(c["maps"]) == {"g42-family"}
    assert charts.parse_when("2023-10")[1] == "Oct 2023"
    assert charts.parse_when("H1 2024")[1] == "H1 2024" == charts.parse_when("2024 h1")[1]
    assert charts.parse_when("Q3 2024", "ar")[1] == "الربع الثالث 2024"
    keys = [charts.parse_when(x)[0] for x in ("2018", "2023-10", "H1 2024", "Q3 2024", "H2 2024", "2024-12-01")]
    assert keys == sorted(keys)
    with pytest.raises(ChartError, match="not understood"):
        charts.parse_when("spring 2024")


@pytest.mark.parametrize("mutate,match", [
    (lambda d: d["maps"]["g42-family"]["edges"].append({"from": "g42", "to": "nobody", "label": "owns"}), "unknown node id «nobody»"),
    (lambda d: d["maps"]["g42-family"]["nodes"].extend(
        [{"id": f"x{k}", "label": f"X{k}"} for k in range(3)]), "2 to 10 nodes"),
    (lambda d: d["timelines"]["uae-ai-buildout"]["events"].extend(
        [{"when": str(2000 + k), "label": "x", "lane": "G42"} for k in range(10)]), "2 to 12 events"),
    (lambda d: d["timelines"]["uae-ai-buildout"]["events"].append({"when": "2018", "label": "again", "lane": "G42"}),
     "two events on 2018"),
    (lambda d: d["timelines"]["uae-ai-buildout"]["events"].append({"when": "2019", "label": "x", "lane": "Other"}),
     "not in lanes"),
    (lambda d: d["timelines"]["uae-ai-buildout"]["events"][0].update(colour="red"), "unknown key"),
    (lambda d: d["timelines"]["uae-ai-buildout"]["events"][0].update(label="x" * 90), "keep it to 64"),
    (lambda d: d["maps"]["g42-family"]["edges"].append({"from": "core42", "to": "g42", "label": "x"}), "second edge"),
    (lambda d: d["maps"].update({"Bad Id": d["maps"]["g42-family"]}), "lower-case"),
])
def test_schema_errors_are_clear(mutate, match):
    import copy
    data = copy.deepcopy(SAMPLE)
    mutate(data)
    with pytest.raises(ChartError, match=match):
        charts.validate(data)


def test_a_map_too_wide_or_too_deep_is_refused():
    hub = {"title": "t", "nodes": [{"id": "h", "label": "Hub"}] + [{"id": f"c{k}", "label": f"C{k}"} for k in range(7)],
           "edges": [{"from": "h", "to": f"c{k}", "label": "owns"} for k in range(7)]}
    with pytest.raises(ChartError, match="7 nodes on one level"):
        charts.validate({"maps": {"hub": hub}})
    chain = {"title": "t", "nodes": [{"id": f"n{k}", "label": f"N{k}"} for k in range(5)],
             "edges": [{"from": f"n{k}", "to": f"n{k + 1}", "label": "owns"} for k in range(4)]}
    with pytest.raises(ChartError, match="5 levels deep"):
        charts.validate({"maps": {"chain": chain}})


def test_load_charts_reads_the_render_folder(tmp_path):
    from pathlib import Path
    assert charts.charts_path(Path("output/2026-W49"), root=tmp_path) == tmp_path / "reviewed" / "2026-W49" / "charts.yaml"
    assert charts.load_charts(tmp_path / "missing.yaml") == {"timelines": {}, "maps": {}}
    f = tmp_path / "charts.yaml"
    f.write_text(yaml.safe_dump(SAMPLE, allow_unicode=True), encoding="utf-8")
    assert charts.load_charts(f)["maps"]["g42-family"]["title"] == "SAMPLE: who owns what"
    f.write_text("maps: {m: {title: t, nodes: [], edges: []}}", encoding="utf-8")
    with pytest.raises(ChartError, match="charts.yaml: map «m»"):
        charts.load_charts(f)


# ── Markers ──────────────────────────────────────────────────────────────────
def test_chart_markers_parse_and_unknown_ids_are_flagged():
    from pipeline.script_format import extract_shots, parse_shot
    assert parse_shot("Visual: timeline uae-ai-buildout") == ("visual", "timeline", "uae-ai-buildout")
    assert parse_shot("Visual: map g42-family") == ("visual", "map", "g42-family")
    script = "[Visual: map g42-family]\nG42 sits at the centre.\n[Visual: timeline nope]\nIt began in 2018.\n"
    marks = extract_shots(script)
    assert [(m.kind, m.payload) for m in marks] == [("map", "g42-family"), ("timeline", "nope")]
    probs = charts.marker_problems(marks, _valid())
    assert len(probs) == 1 and "nope" in probs[0]
    assert "fall back" in charts.marker_problems(marks, {}, "charts.yaml: broken")[0]


def test_director_lists_charts_and_refuses_unknown_ids():
    from pipeline.scripting import director
    block = charts.prompt_block(_valid())
    assert 'id="g42-family"' in block and "Sample Chair chairs G42" in block and 'id="uae-ai-buildout"' in block
    script = "G42 sits at the centre.\n"
    good = "[Visual: map g42-family]\nG42 sits at the centre.\n"
    assert director.check(script, good, [], _valid()) == []
    assert any("unknown chart ids" in p for p in director.check(script, good, [], {}))
    assert "<charts>" in director.SYSTEM


def test_translation_keeps_chart_ids():
    from pipeline.scripting.translate import marker_signature
    assert marker_signature("Visual: map g42-family") == "visual: map g42-family"


# ── Duration ─────────────────────────────────────────────────────────────────
def test_a_chart_is_held_long_enough_and_never_split():
    from pipeline.post.visuals import lint, plan
    words = " ".join(["word"] * 40)
    script = f"[Visual: stock server room]\n{words}.\n[Visual: map g42-family]\nshort line.\n[Visual: stock code]\n{words}.\n"
    shots = plan(script, 60.0, None, 130, min_shot=1.5, max_visual=9, chart_min=6, chart_max=10)
    chart = [s for s in shots if s.kind == "map"]
    assert len(chart) == 1 and chart[0].seconds >= 6 - 1e-6
    long = f"[Visual: map g42-family]\n{words} {words}.\n[Visual: stock code]\n{words}.\n"
    shots = plan(long, 90.0, None, 130, min_shot=1.5, max_visual=9, chart_min=6, chart_max=10)
    chart = [s for s in shots if s.kind == "map"]
    assert len(chart) == 1 and chart[0].seconds == pytest.approx(10)
    assert lint(shots, {})["kinds"]["map"] == 1


# ── Drawing ──────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("w,h", [(1280, 720), (1920, 1080), (3840, 2160)])
def test_map_boxes_and_labels_never_overlap(w, h):
    spec = _valid()["maps"]["g42-family"]
    lay = charts.map_layout(spec, w, h)
    boxes = list(lay.boxes.values())
    assert len(boxes) == 9
    for a, b in itertools.combinations(boxes, 2):
        assert not a.overlaps(b), (a, b)
    for b in boxes:
        assert 0 <= b.x and b.x + b.w <= w and h * 0.2 <= b.y and b.y + b.h <= h
    labels = [e["label_box"] for e in lay.edges]
    for a, b in itertools.combinations(labels, 2):
        assert not a.overlaps(b), (a, b)
    for lab in labels:
        assert not any(lab.overlaps(b) for b in boxes)
    # every edge points down: the chair sits above what it chairs, G42 above what it owns
    row = {i: r for r, ids in enumerate(lay.rows) for i in ids}
    assert row["chair"] < row["mgx"] < row["g42"] < row["core42"]


@pytest.mark.parametrize("lang", ["en", "ar"])
@pytest.mark.parametrize("w,h", [(1280, 720), (3840, 2160)])
def test_timeline_layout_has_no_overlaps_and_reads_in_the_right_direction(lang, w, h):
    spec = _valid()["timelines"]["uae-ai-buildout"]
    lay = charts.timeline_layout(spec, w, h, lang)
    assert lay.mode == "horizontal"
    for a, b in itertools.combinations(lay.boxes(), 2):
        assert not a.overlaps(b), (a, b)
    xs = [e["dot"][0] for e in sorted(lay.events, key=lambda e: e["column"])]
    assert xs == (sorted(xs) if lang == "en" else sorted(xs, reverse=True))


def test_many_events_run_top_to_bottom():
    spec = {"title": "t", "lanes": [], "events": [{"when": str(2010 + k), "label": f"Event {k}"} for k in range(11)]}
    lay = charts.timeline_layout(spec, 1280, 720)
    assert lay.mode == "vertical"
    ys = [e["box"].y for e in lay.events]
    assert ys == sorted(ys)
    for a, b in itertools.combinations([e["box"] for e in lay.events], 2):
        assert not a.overlaps(b)


def test_html_carries_every_label_and_the_theme():
    from dataclasses import replace
    from pipeline.post.theme import HOUSE
    c = _valid()
    t = c["timelines"]["uae-ai-buildout"]
    page = charts.chart_html("timeline", t, 1280, 720)
    for e in t["events"]:
        assert e["label"] in page
    assert "Oct 2023" in page and 'dir="auto"' in page and HOUSE.accent in page
    m = c["maps"]["g42-family"]
    page = charts.chart_html("map", m, 1920, 1080)
    for n in m["nodes"]:
        assert n["label"] in page and n["role"] in page
    assert "invested in" in page and "a-draw" in page
    alt = replace(HOUSE, name="alt", ground="#101820", accent="#E0E0E0")
    assert "#101820" in charts.chart_html("map", m, 1280, 720, theme=alt)


def test_cache_key_changes_when_the_content_changes():
    import copy
    m = _valid()["maps"]["g42-family"]
    same = copy.deepcopy(m)
    assert charts.content_hash(m) == charts.content_hash(same)
    same["nodes"][1]["role"] = "Another role"
    assert charts.content_hash(m) != charts.content_hash(same)
    assert charts.intro_seconds("map", m) < 5 and charts.intro_seconds("timeline", _valid()["timelines"]["uae-ai-buildout"]) < 5


def test_theme_files_override_the_house_and_refuse_typos(tmp_path):
    from pipeline.post.theme import HOUSE, load_theme
    assert load_theme(None) is HOUSE
    (tmp_path / "explainer.yaml").write_text("ground: '#0B1E3A'\nlanes: ['#FFFFFF', '#88AACC']\n", encoding="utf-8")
    t = load_theme("explainer", tmp_path)
    assert t.ground == "#0B1E3A" and t.lanes == ("#FFFFFF", "#88AACC") and t.text == HOUSE.text
    (tmp_path / "bad.yaml").write_text("grond: '#000000'\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unknown keys grond"):
        load_theme("bad", tmp_path)


def test_an_arabic_row_that_starts_with_an_english_name_reads_right_to_left():
    """S2E2 Arabic: "Microsoft invests in G42" was laid out left to right, so it read "G42 invests in Microsoft"."""
    label = "Microsoft تستثمر 1.5 مليار دولار في G42"
    tl = {"title": "ماذا بعد", "lanes": ["المال", "G42 والأبحاث"], "events": [{"when": "2024-04", "label": label, "lane": "المال"},
                                         {"when": "2024-09", "label": "OpenAI", "lane": "المال"},
                                         {"when": "2025-02", "label": "توسيع المجلس", "lane": "G42 والأبحاث"}]}
    page = charts.timeline_html(tl, 1920, 1080, "ar")
    assert re.search(r'<div class="ev [hv] a-rise" dir="rtl"[^>]*>' + re.escape(label), page)
    assert re.search(r'dir="rtl"[^>]*><span[^>]*></span>G42 والأبحاث', page)
    assert re.search(r'dir="auto"[^>]*>OpenAI<', page)         # a name alone stays as it is
    node = {"title": "من", "nodes": [{"id": "a", "label": "G42 القابضة", "role": "AI من أبوظبي", "kind": "org"},
                                     {"id": "b", "label": "خزنة", "role": "", "kind": "org"}],
            "edges": [{"from": "a", "to": "b", "label": "تملكها"}]}
    page = charts.map_html(node, 1920, 1080, "ar")
    assert 'class="nm" dir="rtl">G42 القابضة' in page and 'class="rl" dir="rtl">AI من أبوظبي' in page
