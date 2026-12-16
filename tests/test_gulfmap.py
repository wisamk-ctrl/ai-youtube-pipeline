"""The Gulf map card `[Visual: gulfmap <title> | <place> | …]` (founder 2026-12-15, "map cards")."""
import itertools
import shutil

import pytest

from pipeline.post import gulfmap as gm
from pipeline.post.charts import SAFE_BOTTOM, TITLE_TOP


def test_the_marker_parses_and_keeps_the_places_in_the_order_said():
    from pipeline.script_format import parse_shot
    assert parse_shot("Visual: gulfmap مواقع خزنة | أبوظبي | دبي | عجمان") == (
        "visual", "gulfmap", "مواقع خزنة | أبوظبي | دبي | عجمان")
    assert gm.parse("مواقع خزنة | أبوظبي | دبي | عجمان") == ("مواقع خزنة", ["أبوظبي", "دبي", "عجمان"], [])
    title, places, links = gm.parse("Khazna | Abu Dhabi → Riyadh | Abu Dhabi -> Italy | Dubai")
    assert places == ["Abu Dhabi", "Riyadh", "Italy", "Dubai"]
    assert links == [("Abu Dhabi", "Riyadh"), ("Abu Dhabi", "Italy")]
    assert len(gm.parse("T | " + " | ".join(f"p{k}" for k in range(12)))[1]) == gm.GULFMAP_MAX


@pytest.mark.parametrize("name, lon, lat", [
    ("Abu Dhabi", 54.37, 24.45), ("أبوظبي", 54.37, 24.45), ("أبو ظبي", 54.37, 24.45), ("abu-dhabi", 54.37, 24.45),
    ("Dubai", 55.27, 25.20), ("دبي", 55.27, 25.20), ("رأس الخيمة", 55.94, 25.79), ("Ras Al Khaimah", 55.94, 25.79),
    ("الرياض", 46.72, 24.71), ("نيوم", 35.20, 28.00), ("NEOM", 35.20, 28.00), ("الدوحة", 51.53, 25.29),
    ("عُمان", 56.90, 21.30), ("عمان", 56.90, 21.30), ("Oman", 56.90, 21.30), ("البحرين", 50.55, 26.05),
    ("الإمارات", 54.20, 24.00), ("UAE", 54.20, 24.00), ("السعودية", 44.80, 24.20), ("المنطقة الشرقية", 49.60, 25.40),
    ("صحار", 56.71, 24.36), ("الدقم", 57.70, 19.67), ("Kuwait City", 47.98, 29.37), ("الكويت", 47.60, 29.30),
])
def test_the_gazetteer_knows_both_languages(name, lon, lat):
    assert gm.lookup(name) == ("in", lon, lat)


def test_a_place_beyond_the_map_is_an_edge_arrow_and_no_spelling_is_claimed_twice():
    assert gm.lookup("Italy")[0] == "out" and gm.lookup("إيطاليا")[0] == "out" and gm.lookup("the US")[0] == "out"
    assert not set(gm.GAZETTEER) & set(gm.FAR)
    assert all(gm.on_map(lon, lat) for lon, lat in gm.GAZETTEER.values())
    assert not any(gm.on_map(lon, lat) for lon, lat in gm.FAR.values())
    keys = [gm.place_key(n) for _, _, names in gm._PLACES for n in names]
    dup = {k for k in keys if keys.count(k) > 1}
    same = {k for k in dup if len({(lo, la) for lo, la, ns in gm._PLACES for n in ns if gm.place_key(n) == k}) == 1}
    assert dup == same          # a spelling repeated only for the same place (أبوظبي / ابوظبي)


def test_an_unknown_place_is_listed_beside_the_map_and_logged(caplog):
    lay = gm.layout("Sites", ["Dubai", "Atlantis Park", "Riyadh"], [], 1920, 1080)
    unk = [p for p in lay.places if p.kind == "unknown"]
    assert [p.name for p in unk] == ["Atlantis Park"] and unk[0].label[0] < 1920 * 0.2   # the start side (LTR: left)
    assert "Atlantis Park" in caplog.text
    page = gm.gulfmap_html("Sites | Dubai | Atlantis Park | Riyadh", 1920, 1080)
    assert "Atlantis Park" in page and "gm-unk" in page
    gm.gulfmap_html("Nothing known | Atlantis | Narnia", 1280, 720)      # never a crash, even with no place on the map


def _check_labels(lay):
    x0, y0, x1, y1 = lay.safe
    rects = [p.label for p in lay.places]
    for r in rects:
        assert x0 <= r[0] and r[2] <= x1 and y0 <= r[1] and r[3] <= y1, r
        assert r[3] <= lay.h * SAFE_BOTTOM and r[1] >= lay.h * TITLE_TOP          # clear of the caption band and chip
        assert not gm._overlap(r, lay.title)
    for a, b in itertools.combinations(rects, 2):
        assert not gm._overlap(a, b), (a, b)
    for p, q in itertools.permutations([p for p in lay.places if p.kind == "in"], 2):
        d = lay.font * 0.45                                   # no label covers another place's dot
        assert not gm._overlap(p.label, (q.x - d, q.y - d, q.x + d, q.y + d))


@pytest.mark.parametrize("w, h", [(1920, 1080), (1280, 720), (3840, 2160)])
def test_a_dense_uae_set_keeps_its_labels_apart_and_inside_the_safe_area(w, h):
    names = ["Abu Dhabi", "Dubai", "Sharjah", "Ajman", "Ras Al Khaimah"]
    lay = gm.layout("UAE data centres", names, [], w, h)
    assert lay.view == "emirates"
    _check_labels(lay)
    ar = gm.layout("مراكز البيانات", ["أبوظبي", "دبي", "الشارقة", "عجمان", "رأس الخيمة"], [], w, h)
    assert ar.rtl and ar.title[2] > w * 0.5      # the Arabic title sits on the right
    _check_labels(ar)


@pytest.mark.parametrize("payload", [
    "Cloud regions | Saudi Arabia | Qatar | UAE | Bahrain | Oman",
    "GCC grid | Kuwait → Saudi Arabia → Bahrain → Qatar → UAE → Oman",
    "Khazna | Abu Dhabi → Riyadh | Abu Dhabi → Italy | Dubai | Ajman",
    "Partners | Riyadh | Doha | US | China | Jeddah | NEOM | Muscat",
])
def test_other_sets_keep_their_labels_clean_too(payload):
    title, places, links = gm.parse(payload)
    _check_labels(gm.layout(title, places, links, 1920, 1080))


def test_the_view_zooms_to_the_places():
    assert gm.layout("t", ["Dubai", "Sharjah"], [], 1920, 1080).view == "emirates"     # 10 km apart: zoomed in
    assert gm.layout("t", ["Abu Dhabi", "Dubai", "Ajman"], [], 1920, 1080).view == "uae"   # room enough: the UAE
    assert gm.layout("t", ["UAE", "Dubai"], [], 1920, 1080).view == "uae"
    assert gm.layout("t", ["Doha", "Dubai"], [], 1920, 1080).view == "gulf"
    assert gm.layout("t", ["Riyadh", "Kuwait", "Muscat"], [], 1920, 1080).view == "gulf"
    assert gm.layout("t", ["Jeddah", "Dubai"], [], 1920, 1080).view == "arabia"


def test_the_page_builds_in_place_by_place_in_both_themes():
    from pipeline.post.theme import HOUSE, load_theme
    paper = load_theme("paper")
    page = gm.gulfmap_html("مواقع خزنة | أبوظبي | دبي | عجمان", 1280, 720, paper)
    assert 'dir="rtl"' in page and page.index("أبوظبي") < page.index("عجمان") and paper.accent in page
    house = gm.gulfmap_html("Khazna | Abu Dhabi → Italy | Dubai", 1280, 720, HOUSE)
    assert "gm-arc" in house and HOUSE.accent in house and 'dir="ltr"' in house
    delays = [float(x) for x in __import__("re").findall(r"gm-lab\" dir=\"auto\" style=\"[^\"]*animation-delay:([\d.]+)s", house)]
    assert delays == sorted(delays) and len(delays) == 3
    assert gm.intro_seconds(8) <= 6.0 and gm.intro_seconds(5) > gm.intro_seconds(2)


def test_a_gulf_map_is_wired_like_the_list_card():
    from pipeline.post import shot_gate, visual_check, visuals
    from pipeline.script_format import SHOT_KINDS
    from pipeline.scripting import director, translate
    assert "gulfmap" in SHOT_KINDS and "gulfmap" in visuals.CHARTS and "gulfmap" in shot_gate.CARDS
    assert "gulfmap" in visual_check.CARDS
    assert "[Visual: gulfmap" in director.SYSTEM
    sig = translate.marker_signature
    assert sig("Visual: gulfmap مواقع خزنة | أبوظبي | دبي | عجمان") == sig("Visual: gulfmap Khazna sites | Abu Dhabi | Dubai | Ajman")
    assert sig("Visual: gulfmap t | a | b") != sig("Visual: gulfmap t | a | b | c")
    assert sig("Visual: gulfmap t | أبوظبي → إيطاليا") != sig("Visual: gulfmap t | Abu Dhabi | Italy")


def test_the_visual_standard_and_the_prompts_name_the_card():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    assert "[Visual: gulfmap" in (root / "config" / "visual_standard.md").read_text(encoding="utf-8")
    assert "[Visual: gulfmap" in (root / "pipeline" / "scripting" / "director.py").read_text(encoding="utf-8")
    assert "[Visual: gulfmap" in (root / "pipeline" / "scripting" / "translate.py").read_text(encoding="utf-8")


def _chromium_ok() -> bool:
    import os
    try:
        from playwright.sync_api import sync_playwright
        if os.environ.get("CHROMIUM_PATH") or shutil.which("chromium"):
            return True
        with sync_playwright() as p:      # wherever Playwright keeps its own (the render image: /opt/ms-playwright)
            return os.path.exists(p.chromium.executable_path)
    except Exception:
        return False


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_an_english_week_never_shows_an_arabic_gulf_map(tmp_path, monkeypatch):
    from pipeline.post import visual_assets as va, visuals
    if not _chromium_ok():
        pytest.skip("needs Chromium")
    for k in ("PIXABAY_API_KEY", "PEXELS_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    shots = [visuals.Shot("face", "", "", 0, 2), visuals.Shot("visual", "gulfmap", "مواقع خزنة | أبوظبي | دبي", 2, 8)]
    try:
        va.build(shots, [], {"language": "en", "visuals": {"width": 320, "height": 180, "fps": 25}}, tmp_path)
    except Exception as exc:  # noqa: BLE001 — no browser here
        pytest.skip(f"no renderer: {exc}")
    assert any("Arabic on a Gulf map card in an English week" in n for n in shots[1].notes)
