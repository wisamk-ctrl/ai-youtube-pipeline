"""The B-roll library (founder 2026-12-12): one catalogue (broll/catalog.yaml) for every clip we own, the key: url list
generated from it (config/clip_library.yaml), and library-first stock shots in the episode visuals."""
from pathlib import Path

import yaml

from pipeline.post import visual_assets, visuals
from scripts import broll_catalog as cat

ROOT = Path(__file__).resolve().parents[1]


def entry(slug, key, **kw):
    return {"slug": slug, "key": key, "says": "something", "origin": "code", **kw}


# --- the catalogue ------------------------------------------------------------------------------------------
def test_keys_must_be_unique_whatever_their_case_and_commas():
    bad = cat.problems([entry("a", "Data center corridor, blue light"), entry("b", "data center corridor blue light")])
    assert any("same as" in p for p in bad)


def test_a_heygen_clip_keeps_its_original_link_and_slugs_are_unique():
    bad = cat.problems([entry("a", "one", origin="heygen", url="https://github.com/x/a.mp4"), entry("a", "two"),
                        entry("c", "three", origin="stock")])
    assert any("source_url" in p for p in bad)
    assert any("slug used twice" in p for p in bad)
    assert any("origin must be" in p for p in bad)


def test_the_library_list_holds_only_clips_with_a_link_in_catalogue_order():
    entries = [entry("a", "first clip", url="https://h/a.mp4", note="Relabelled once.\nSecond line."),
               entry("b", "not uploaded yet"), entry("c", "third clip", url="https://h/c.mp4")]
    text = cat.library_text(entries)
    assert list(yaml.safe_load(text)["clips"].items()) == [("first clip", "https://h/a.mp4"), ("third clip", "https://h/c.mp4")]
    assert "  # Relabelled once.\n  # Second line.\n  first clip:" in text


def test_the_real_catalogue_is_valid_and_the_library_is_generated_from_it():
    entries = cat.load()
    assert cat.problems(entries) == []
    assert LIBRARY_TEXT() == cat.library_text(entries), "run python scripts/broll_catalog.py"
    assert {"code", "heygen"} <= {e["origin"] for e in entries} <= {"code", "heygen", "blender", "ltx"}
    for e in entries:
        if e["origin"] == "code":
            assert (ROOT / "broll" / e["slug"] / "clip.html").exists()
            assert not (ROOT / "broll" / e["slug"] / "node_modules").exists()
        if e["origin"] == "blender":
            assert (ROOT / "broll3d" / e["slug"] / "scene.py").exists()
        for week in e.get("episodes") or []:
            assert (ROOT / "reviewed" / week).is_dir(), f"{e['slug']}: no reviewed/{week}"


def LIBRARY_TEXT():
    return cat.LIBRARY.read_text(encoding="utf-8")


def test_every_clip_needing_npm_packages_lists_them():
    for page in (ROOT / "broll").glob("*/clip*.html"):
        if "node_modules/" in page.read_text(encoding="utf-8"):
            pkg = page.parent / "package.json"
            assert pkg.exists(), f"{page.parent.name}: loads node_modules but has no package.json"
            assert yaml.safe_load(pkg.read_text(encoding="utf-8")).get("dependencies")


def test_a_link_that_does_not_answer_is_reported(monkeypatch):
    monkeypatch.setattr(cat, "answers", lambda url, timeout=30: (url.endswith("ok.mp4"), "404"))
    bad = cat.check_urls([entry("a", "one", url="https://h/ok.mp4", url_1080="https://h/gone.mp4")])
    assert bad == ["a: url_1080 does not answer (404): https://h/gone.mp4"]


def test_the_breaking_shorts_still_read_key_and_url():
    from pipeline import breaking
    lib = (yaml.safe_load(breaking.LIBRARY.read_text(encoding="utf-8")) or {}).get("clips", {})
    assert lib and all(str(u).startswith("https://") for u in lib.values())


# --- which library clip a stock shot takes --------------------------------------------------------------------
LIB = [("data center corridor, blue light", "https://h/corridor.mp4"),
       ("data center server racks, blue light, animation", "https://h/racks.mp4"),
       ("data center construction blueprint, digital animation", "https://h/blueprint.mp4"),
       ("server hall with one dark row of racks", "https://h/dark-row.mp4"),
       ("courier cart circling stations around a crystal core, gold barrier and hand lever", "https://h/agent.mp4")]


def test_a_shot_that_names_a_clip_by_its_key_takes_it():
    assert visual_assets.library_pick("Courier cart circling stations around a crystal core, gold barrier and hand "
                                      "lever", LIB)[1] == "https://h/agent.mp4"


def test_the_same_subject_takes_the_clip_that_shares_most_of_it():
    assert visual_assets.library_pick("server racks in a data centre, blue light", LIB)[1] == "https://h/racks.mp4"
    assert visual_assets.library_pick("data centre construction site", LIB)[1] == "https://h/blueprint.mp4"


def test_colours_light_and_data_alone_are_not_a_shared_subject():
    assert visual_assets.library_pick("data center", LIB) is None
    assert visual_assets.library_pick("blue light animation", LIB) is None
    assert visual_assets.library_pick("data center security lock, animation", LIB) is None   # one subject word of three


def test_a_gulf_place_the_clip_does_not_show_keeps_the_stock_search():
    assert visual_assets.library_pick("Dubai data center server racks", LIB) is None


def test_a_clip_of_one_event_is_taken_only_by_its_key():
    only = {"https://h/dark-row.mp4"}
    lib = [c for c in LIB if c[1] != "https://h/racks.mp4"]
    assert visual_assets.library_pick("rows of server racks in a hall", lib, only) is None
    assert visual_assets.library_pick("server hall with one dark row of racks", lib, only)[1] == "https://h/dark-row.mp4"


def test_a_light_theme_skips_the_clips_made_on_the_house_violet():
    info = {"https://h/code.mp4": {"ground": "violet"}}
    assert visual_assets.library_violet("gold chips at a gate", "https://h/code.mp4", info)
    assert visual_assets.library_violet("GPU server racks close-up, violet and gold", "https://h/x.mp4", {})
    assert not visual_assets.library_violet("data center corridor, blue light", "https://h/y.mp4", info)


# --- library-first in the episode build -----------------------------------------------------------------------
class NoBrowser:
    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _build(tmp_path, monkeypatch, shots, lib, pins=None, theme=None):
    """build() with the library, the stock search and the encoders faked: what each shot took, and what was searched."""
    searched, fetched = [], []
    monkeypatch.setenv("PIXABAY_API_KEY", "x")
    monkeypatch.setattr(visual_assets, "Renderer", NoBrowser)
    monkeypatch.setattr(visual_assets, "library_clips", lambda path=None: list(lib))
    monkeypatch.setattr(visual_assets, "library_catalog", lambda path=None: {"https://h/agent.mp4": {"ground": "violet"}})
    monkeypatch.setattr(visual_assets, "stock_search", lambda cfg: ("Pixabay", lambda q: searched.append(q) or []))
    monkeypatch.setattr(visual_assets, "prefetch_stock", lambda shots, *a, **k: searched.extend(q for q, _ in shots))
    monkeypatch.setattr(visual_assets, "stock_pins", lambda out: {k: list(v) for k, v in (pins or {}).items()})

    def fetch_stock(q, cache, used, search, w, secs):
        fetched.append(q)
        f = tmp_path / f"stock{len(fetched)}.mp4"
        f.write_bytes(b"x")
        return f, {"id": f"pixabay_{len(fetched)}", "url": "https://pixabay/x"}
    monkeypatch.setattr(visual_assets, "fetch_stock", fetch_stock)
    monkeypatch.setattr(visual_assets, "fetch_pinned", lambda pid, q, *a: (tmp_path / "pin.mp4", {"id": pid}))

    def own_clip(payload, table, cache):
        urls = table.get(" ".join(payload.lower().split()))
        return tmp_path / Path(urls.pop(0)).name if urls else None     # takes the link off the list, as the real one
    monkeypatch.setattr(visual_assets, "own_clip", own_clip)
    monkeypatch.setattr(visual_assets, "stock_clip", lambda src, secs, dest, w, h, fps: (dest.write_bytes(src.name.encode()), dest)[1])
    cfg = {"visuals": {"width": 320, "height": 180, "fps": 25, **({"theme": theme} if theme else {})}}
    out = tmp_path / "2026-W99"
    out.mkdir(parents=True)
    clips, _ = visual_assets.build(shots, [], cfg, out)
    took = {n: Path(c).read_bytes().decode() for n, c in clips.items()}
    return took, fetched, out


def stock(payload, at):
    return visuals.Shot("visual", "stock", payload, at, at + 2)


def test_a_library_clip_comes_before_the_stock_search_and_only_once(tmp_path, monkeypatch):
    shots = [visuals.Shot("face", "", "", 0, 2), stock("server racks in a data centre", 2),
             stock("server racks in a data centre", 4), stock("office workers at laptops", 6)]
    took, fetched, out = _build(tmp_path, monkeypatch, shots, LIB[:2])
    assert took[1] == "racks.mp4"                       # the library clip, no search
    assert fetched == ["server racks in a data centre", "office workers at laptops"]   # the repeat is searched
    assert "our own library clip «data center server racks, blue light, animation»" in shots[1].notes
    import json
    used = json.loads((out / "library_used.json").read_text(encoding="utf-8"))
    assert [u["key"] for u in used] == ["data center server racks, blue light, animation"]


def test_a_pinned_clip_keeps_its_shot(tmp_path, monkeypatch):
    shots = [stock("server racks in a data centre", 0)]
    took, fetched, _ = _build(tmp_path, monkeypatch, shots, LIB, pins={"server racks in a data centre": ["pixabay_7"]})
    assert took[0] == "pin.mp4" and fetched == []


def test_the_director_can_ask_for_a_clip_by_key_and_a_light_theme_takes_violet_ones_full_screen(tmp_path, monkeypatch):
    # founder 2026-12-13, paper option C: the dark clips play on the paper explainers too, as full-screen shots
    key = LIB[-1][0]
    took, fetched, _ = _build(tmp_path, monkeypatch, [stock(key, 0)], LIB)
    assert took[0] == "agent.mp4" and fetched == []
    took, fetched, _ = _build(tmp_path / "paper", monkeypatch, [stock(key, 0)], LIB, theme="paper")
    assert took[0] == "agent.mp4" and fetched == []


def test_a_shorts_own_clip_is_not_offered_again_by_the_library(tmp_path, monkeypatch):
    monkeypatch.setattr(visual_assets, "own_clips", lambda out: {"some short line": ["https://h/racks.mp4"]})
    shots = [stock("some short line", 0), stock("server racks in a data centre", 2)]
    took, fetched, _ = _build(tmp_path, monkeypatch, shots, LIB)
    assert took[0] == "racks.mp4" and took[1] != "racks.mp4"


def test_the_director_sees_the_library_keys_with_their_notes(monkeypatch):
    from pipeline.scripting import director
    monkeypatch.setattr(visual_assets, "library_clips", lambda path=None: list(LIB[:2]))
    monkeypatch.setattr(visual_assets, "library_catalog", lambda path=None: {
        "https://h/corridor.mp4": {"says": "Inside a data centre.", "avoid": "Outage lines."}})
    block = director.library_block({})
    assert "- data center corridor, blue light: Inside a data centre. Not under: Outage lines." in block
    assert "- data center server racks, blue light, animation" in block
    assert "clip_library" in director.SYSTEM


def test_a_paper_director_sees_the_violet_clips_marked_full_screen(monkeypatch):
    # founder 2026-12-13, paper option C
    from pipeline.scripting import director
    from pipeline.post import theme as theme_mod
    monkeypatch.setattr(visual_assets, "library_clips", lambda path=None: list(LIB))
    monkeypatch.setattr(visual_assets, "library_catalog", lambda path=None: {"https://h/agent.mp4": {"ground": "violet"}})
    monkeypatch.setattr(theme_mod, "theme_for", lambda cfg: theme_mod.load_theme("paper"))
    block = director.library_block({})
    assert f"- {LIB[-1][0]} (Dark clip: plays full-screen.)" in block
    assert "Dark clip" not in block.replace(f"- {LIB[-1][0]} (Dark clip: plays full-screen.)", "")


def test_a_dark_clip_is_known_by_its_measured_brightness():
    # founder 2026-12-16: dark clips play full-screen on the paper theme. "Violet ground" marked only the 17 clips made
    # in code; the Blender and HeyGen night scenes (agent training room 14, Qatar bay 25 of 255) were not marked dark.
    info = {"https://h/night.mp4": {"luma": 25.3}, "https://h/desert.mp4": {"luma": 126.7},
            "https://h/code.mp4": {"ground": "violet", "luma": 95.5}, "https://h/unknown.mp4": {}}
    assert visual_assets.library_dark("Gulf bay at night", "https://h/night.mp4", info)
    assert not visual_assets.library_dark("desert solar trackers", "https://h/desert.mp4", info)
    assert visual_assets.library_dark("bright gates", "https://h/code.mp4", info)          # the violet ground stays dark
    assert not visual_assets.library_dark("a clip never measured", "https://h/unknown.mp4", info)


def test_a_paper_director_sees_every_dark_clip_marked_full_screen(monkeypatch):
    from pipeline.scripting import director
    from pipeline.post import theme as theme_mod
    lib = [("Gulf bay at night", "https://h/night.mp4"), ("desert solar trackers", "https://h/desert.mp4")]
    monkeypatch.setattr(visual_assets, "library_clips", lambda path=None: lib)
    monkeypatch.setattr(visual_assets, "library_catalog", lambda path=None: {
        "https://h/night.mp4": {"luma": 25.3}, "https://h/desert.mp4": {"luma": 126.7}})
    monkeypatch.setattr(theme_mod, "theme_for", lambda cfg: theme_mod.load_theme("paper"))
    block = director.library_block({})
    assert "- Gulf bay at night (Dark clip: plays full-screen.)" in block
    assert "desert solar trackers (Dark" not in block
    monkeypatch.setattr(theme_mod, "theme_for", lambda cfg: theme_mod.load_theme("house"))
    assert "Dark clip" not in director.library_block({})                       # the house look needs no such note


def test_brightness_is_measured_from_the_clip(tmp_path):
    import shutil
    import subprocess
    if not shutil.which("ffmpeg"):
        return
    for name, colour in (("dark", "0x101018"), ("bright", "0xd8d8d0")):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"color=c={colour}:s=160x90:d=10:r=30",
                        "-pix_fmt", "yuv420p", str(tmp_path / f"{name}.mp4")], check=True)
    assert cat.measure_luma(str(tmp_path / "dark.mp4")) < 40
    assert cat.measure_luma(str(tmp_path / "bright.mp4")) > 180
    assert cat.measure_luma(str(tmp_path / "missing.mp4")) is None


def test_a_search_the_catalogue_lists_under_a_clip_takes_that_clip():
    """2026-12-21: «microchip close-up under light» and «semiconductor wafer in a cleanroom» found nothing and became
    cards (S2 ep 2, S1 ep 1 and 3) while the library held a chip macro and a wafer clip under other words."""
    lib = [("low glide over chip surface, gold cores lighting", "https://h/die.mp4"),
           ("silicon wafer under gold light, robotic arm", "https://h/wafer.mp4"),
           ("cased gold chips at control gate", "https://h/gate.mp4")]
    also = {"https://h/die.mp4": ["microchip close-up"], "https://h/wafer.mp4": ["semiconductor wafer"],
            "https://h/gate.mp4": ["microchip close-up", "chip export licence"]}
    pick = lambda q, **k: (visual_assets.library_pick(q, lib, also=also, **k) or (None, None))[1]   # noqa: E731
    assert pick("microchip close-up under light") == "https://h/die.mp4"            # the earlier clip of two
    assert pick("advanced microchip close-up under light") == "https://h/die.mp4"
    assert pick("semiconductor wafer in a cleanroom") == "https://h/wafer.mp4"
    assert pick("chip export licence office") == "https://h/gate.mp4"               # the longer listed phrase
    assert pick("microchip factory aerial view at night") is None                   # one listed word of four
    assert pick("microchip close-up under light", by_key_only={"https://h/die.mp4"}) == "https://h/gate.mp4"
    assert visual_assets.library_pick("microchip close-up under light", lib, also={}) is None   # as before, unlisted
    # the catalogue itself: the three clips answer the searches that failed
    real = visual_assets.library_clips()
    got = {q: (visual_assets.library_pick(q, real) or ("",))[0] for q in
           ("microchip close-up under light", "semiconductor wafer in a cleanroom", "accelerator card installed in a server")}
    # 2026-12-22: the HeyGen wafer clip and the code-made chip glide are retired; the Blender die answers the chip
    # searches. The wafer search goes to stock until the master of broll3d/wafer-inspection-light is recorded.
    assert got.pop("semiconductor wafer in a cleanroom") in ("", "patterned silicon wafer macro, scanning light, gold pin")
    assert got == {"microchip close-up under light": "macro of AI accelerator die, memory stacks, gold capacitors",
                   "accelerator card installed in a server": "macro of AI accelerator die, memory stacks, gold capacitors"}


def test_the_legal_searches_that_failed_reach_the_clips_we_already_own():
    """2026-12-21: «legal code book open on a desk» and «lawyer signing a contract with standard clauses» (S2 ep 6)
    found no stock and became title cards, while the library had held a law book on a lectern and a tabbed contract
    under a lamp since 13 December. Their keys use other words, so the catalogue lists the searches (`also`)."""
    real = visual_assets.library_clips()
    key = lambda q: (visual_assets.library_pick(q, real) or ("",))[0]   # noqa: E731
    book, contract = "thick open law book on a walnut lectern", "tabbed contract under lamp"
    assert key("legal code book open on a desk").startswith(book)
    assert key("person reading detailed rules in a printed document").startswith(book)
    # the signed and sealed contract (broll3d/contract-seal-desk) takes this one once its master is recorded
    assert key("lawyer signing a contract with standard clauses").startswith((contract, "signed contract"))
    # no clip of ours shows this: it still goes to the stock search
    assert key("contract signing ceremony handshake") == ""


def test_the_fifteen_failed_searches_with_a_clear_fit_reach_the_clips_we_already_own():
    """2026-12-21: all 73 searches that found no stock between 12 and 17 December were mapped against the library.
    Fifteen had a clear fit under other words (a "training workshop" is the trainees at laptops); the catalogue now
    lists them (`also`). The near fits and the subjects no clip shows are left to the stock search."""
    real = visual_assets.library_clips()
    key = lambda q: (visual_assets.library_pick(q, real) or ("",))[0]   # noqa: E731
    fits = {
        "trainees at laptops from behind": ("training session with laptops in a room",
                                            "government employees in a training workshop"),
        "engineers and sales team at a long table": ("consultants presenting to clients in a meeting room",
                                                     "software developers working in an office",
                                                     "software developers working in a modern office"),
        "empty Gulf council chamber": ("senior officials around a boardroom table with documents",
                                       "city council meeting room with screens",
                                       "regulators reviewing documents at a long table"),
        "cold aisle between server racks": ("cloud data center server aisle with blue lighting",
                                            "supercomputer cluster cabinets in a hall"),
        "concrete vault blast door": ("secure server room with locked cabinets",
                                      "server racks with blinking lights behind a secure glass door",
                                      "security guard at a data center entrance"),
        "concentric voice waveform rings": ("person talking to voice assistant on smartphone",),
    }
    assert sum(len(v) for v in fits.values()) == 14   # the towers clip (HeyGen) was retired on 2026-12-22
    for clip, searches in fits.items():
        for q in searches:
            assert key(q).startswith(clip), q
    # near fits and missing subjects stay with the stock search
    for q in ("city skyline at night, aerial",):
        assert key(q) == "", q


def test_retired_clips_stay_in_the_catalogue_and_leave_the_library():
    """Founder 2026-12-22: the clips made in code on the violet ground and the HeyGen clips "look like AI slop". Both
    groups are retired: still catalogued and on their releases, no longer offered to the director or the renders."""
    entries = cat.load()
    assert all(e.get("retired") for e in entries if e["origin"] in ("code", "heygen"))
    lib = cat.library(entries)
    assert lib and all(e["origin"] in ("blender", "ltx") for e in entries if e["key"] in lib)
    assert cat.library([{"key": "a", "url": "u", "retired": True}, {"key": "b", "url": "v"}]) == {"b": "v"}


def test_a_loose_search_leaves_a_named_clip_for_the_shot_that_named_it():
    """S2E3 draft 2026-12-22: «desert construction site aerial» took the campus clip, and the later shot that asked for
    it by key went blank."""
    key = "aerial desert AI data-centre campus at golden hour, pylons, solar"
    lib = [(key, "https://h/campus.mp4"), ("low drone pass over data-hall steel frame rising in Saudi desert", "https://h/build.mp4")]
    loose = "desert construction site aerial"
    reserved = visual_assets.named_clips([loose, key], lib)
    assert visual_assets.library_pick(loose, lib)[0] == key   # what went wrong
    assert visual_assets.library_pick(loose, visual_assets.unreserved(loose, lib, reserved)) is None
    assert visual_assets.library_pick(key, visual_assets.unreserved(key, lib, reserved))[0] == key


def test_a_library_clip_listed_in_visuals_yaml_is_named_as_ours_at_every_use(tmp_path, monkeypatch):
    """2026-12-23: a breaking Short lists its library clips in visuals.yaml; the visual check has to know they are ours,
    also when the last link listed is used up. A link that is not in the active library is not named so."""
    key, url = LIB[0]
    listed = {key.lower(): [url, url], "a clip from elsewhere": ["https://x/other.mp4"]}
    monkeypatch.setattr(visual_assets, "own_clips", lambda out: {k: list(v) for k, v in listed.items()})
    shots = [stock(key, 0), stock(key, 2), stock("a clip from elsewhere", 4)]
    _build(tmp_path, monkeypatch, shots, LIB[:1])
    assert [s.notes[0] for s in shots] == [f"our own library clip «{key}»"] * 2 + ["our own generated clip"]


LTX_BESIDE = {"container-yard-aerial": "automated-port", "desert-data-halls-flyin": "gigawatt-campus",
              "desert-road-mirage-lake": "desert-mirage", "solar-farm-sunrise-dust": "solar-power-ai",
              "gulf-waterfront-dusk": "uae-skyline-dusk", "dhows-gulf-evening": "qatar-bay-night",
              "warehouse-robot-arms": "agent-robot-cell"}

# The second seven (founder 2026-12-31), cut to the show's 12 s limit for a shot, or shorter where the end went wrong.
LTX_SECOND = {"container-ship-aerial-sunset": 12, "coastal-highway-dusk": 12, "container-ship-harbour-side": 12,
              "telecom-mast-city-dusk": 12, "satellite-dishes-dusk": 12, "desert-power-lines": 10,
              "circuit-board-assembly-line": 8}


def test_the_ai_generated_clips_join_the_library_and_leave_the_blender_ones_in_place():
    """Founder 2026-12-30: seven clips made with LTX-2.3 added beside the Blender clip of the same subject. A script that
    names either clip by its key gets that clip, so no script written before then changes its picture."""
    entries = {e["slug"]: e for e in cat.load()}
    lib = list(cat.library(cat.load()).items())
    assert {s for s, e in entries.items() if e["origin"] == "ltx"} == set(LTX_BESIDE) | set(LTX_SECOND)
    for new, old in LTX_BESIDE.items():
        assert "/broll-ltx/" in entries[new]["url"] and "/broll-v3/" in entries[old]["url"]
        for slug in (new, old):
            assert visual_assets.library_pick(entries[slug]["key"], lib)[1] == entries[slug]["url"]


def test_the_second_seven_ai_clips_are_offered_and_the_blender_neighbours_keep_their_searches():
    """Founder 2026-12-31, from eleven shown. Each is taken by its key, and a search the catalogue lists under a Blender
    clip still takes that sharper 4K clip."""
    entries = {e["slug"]: e for e in cat.load()}
    lib = list(cat.library(cat.load()).items())
    for slug, seconds in LTX_SECOND.items():
        e = entries[slug]
        assert e["seconds"] == seconds <= 12 and "/broll-ltx/" in e["url"] and e["avoid"]
        assert visual_assets.library_pick(e["key"], lib)[1] == e["url"]
    for old in ("telecom-tower-dusk", "substation-insulators", "graphics-card-board", "automated-port"):
        for search in [entries[old]["key"], *entries[old].get("also", [])]:
            assert visual_assets.library_pick(search, lib)[1] == entries[old]["url"], search
    line, mast = entries["circuit-board-assembly-line"]["url"], entries["telecom-mast-city-dusk"]["url"]
    assert visual_assets.library_pick("circuit board assembly line in a factory", lib)[1] == line
    for search, wrong in (("microchip on a circuit board macro", line), ("glowing padlock on circuit board animation", line),
                          ("city traffic time lapse night", mast), ("city lights at night seen from above", mast)):
        assert (visual_assets.library_pick(search, lib) or ("", ""))[1] != wrong, search
