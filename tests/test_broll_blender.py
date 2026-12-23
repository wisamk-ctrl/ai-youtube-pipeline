"""Production B-roll rendered in Blender Cycles (founder 2026-12-12): the broll-blender workflow, its chunk plan, the
segment and master encodes, the assembly's checks, the machine helper and the catalogue's v3 entries."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from scripts import broll3d, broll3d_local, broll_publish
from scripts import broll_catalog as cat

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows" / "broll-blender.yml"


def wf():
    return yaml.safe_load(WF.read_text(encoding="utf-8"))


# --- the workflow -----------------------------------------------------------------------------------------------
def test_the_workflow_takes_the_inputs_with_their_defaults():
    inputs = wf()[True]["workflow_dispatch"]["inputs"]
    assert {k: str(v.get("default")) for k, v in inputs.items()} == {
        "slugs": "all", "res": "2560x1440", "samples": "64", "chunks": "15", "upscale_to": "3840x2160",
        "max_parallel": "12"}


def test_render_jobs_run_bpy_on_python_313_with_a_pip_cache_and_the_input_parallelism():
    job = wf()["jobs"]["render"]
    assert job["runs-on"] == "ubuntu-latest" and job["timeout-minutes"] == 300
    assert job["strategy"]["max-parallel"] == "${{ fromJSON(needs.plan.outputs.max_parallel) }}"
    assert job["strategy"]["fail-fast"] is False
    py = [s for s in job["steps"] if s.get("uses", "").startswith("actions/setup-python")][0]["with"]
    assert py["python-version"] == "3.13" and py["cache"] == "pip"
    assert (ROOT / py["cache-dependency-path"]).read_text(encoding="utf-8").splitlines()[-1] == "bpy==5.3.1"
    runs = "\n".join(s.get("run", "") for s in job["steps"])
    assert 'python "broll3d/$SLUG/scene.py" --out frames --start "$START" --end "$END" --res "$RES" --samples "$SAMPLES"' in runs
    up = [s for s in job["steps"] if s.get("uses", "").startswith("actions/upload-artifact")][0]["with"]
    assert up["name"] == "seg-${{ matrix.slug }}-${{ matrix.start }}"


def test_the_twelve_job_default_leaves_runners_for_the_shows_own_workflows():
    text = WF.read_text(encoding="utf-8")
    assert "at most 20 jobs at once" in text and "weekly render" in text and "news watch" in text
    readme = (ROOT / "broll3d" / "README.md").read_text(encoding="utf-8")
    assert "at most 20 jobs at once" in readme and "Sunday weekly render" in readme
    assert broll3d.MAX_PARALLEL == 20


def test_assembly_publishes_to_broll_v3_and_one_job_records_the_catalogue():
    jobs = wf()["jobs"]
    asm = "\n".join(s.get("run", "") for s in jobs["assemble"]["steps"])
    assert "gh release upload broll-v3" in asm and "--clobber" in asm
    assert 'scripts/broll3d.py assemble "$SLUG"' in asm and '--upscale "$UPSCALE"' in asm
    plan = "\n".join(s.get("run", "") for s in jobs["plan"]["steps"])
    assert "gh release create broll-v3" in plan
    rec = "\n".join(s.get("run", "") for s in jobs["record"]["steps"])
    assert "broll_publish.py --from-release v3 --checks checks" in rec
    assert "scripts/broll_catalog.py" in rec and "bash scripts/push_main.sh" in rec
    assert "broll/catalog.yaml config/clip_library.yaml" in rec
    assert jobs["record"]["needs"] == ["plan", "assemble"]


def test_the_recording_starts_from_main_as_it_is_now():
    """2026-12-22: the consent form's run was queued while the phone clip rendered. Its record job checked out the
    commit it was queued on, from before the phone clip's entry, so its catalogue conflicted with main three times
    and the finished master was left out of the library."""
    out = [s for s in wf()["jobs"]["record"]["steps"] if str(s.get("uses", "")).startswith("actions/checkout@")]
    assert len(out) == 1 and out[0]["with"]["ref"] == "main"


def test_the_health_check_watches_it():
    doc = yaml.safe_load((WF.parent / "health.yml").read_text(encoding="utf-8"))
    assert "broll-blender" in doc[True]["workflow_run"]["workflows"]


# --- the plan ---------------------------------------------------------------------------------------------------
def test_six_clips_at_fifteen_frames_make_120_chunks_covering_every_frame():
    slugs = [f"c{i}" for i in range(6)]
    rows, chunk = broll3d.plan(slugs, 15)
    assert chunk == 15 and len(rows) == 120
    assert rows[0] == {"slug": "c0", "start": 1, "end": 15} and rows[19] == {"slug": "c0", "start": 286, "end": 300}
    for s in slugs:
        frames = [n for r in rows if r["slug"] == s for n in range(r["start"], r["end"] + 1)]
        assert frames == list(range(1, 301))


def test_an_uneven_chunk_ends_on_the_last_frame():
    rows, _ = broll3d.plan(["a"], 40)
    assert len(rows) == 8 and rows[-1] == {"slug": "a", "start": 281, "end": 300}


def test_frames_a_machine_rendered_are_not_planned_again():
    rows, _ = broll3d.plan(["a", "b"], 15, covered={"a": [(286, 300), (1, 15)]})
    a = [(r["start"], r["end"]) for r in rows if r["slug"] == "a"]
    assert a[0] == (16, 30) and a[-1] == (271, 285) and len(a) == 18
    assert sum(r["slug"] == "b" for r in rows) == 20
    assert broll3d.gaps(300, [(1, 300)]) == []


def test_a_run_past_githubs_256_job_matrix_gets_larger_chunks():
    rows, chunk = broll3d.plan([f"c{i}" for i in range(13)], 15)
    assert len(rows) <= 256 and chunk > 15


def test_parts_count_only_at_the_same_size_and_samples():
    names = ["seg-a-0286-0300-2560x1440-s64.mp4", "seg-a-0001-0015-1920x1080-s64.mp4",
             "seg-a-night-0001-0015-2560x1440-s64.mp4", "seg-a-0016-0030-2560x1440-s32.mp4"]
    assert broll3d.parse_parts(names, "2560x1440", 64) == {"a": [(286, 300)], "a-night": [(1, 15)]}


def test_unknown_slugs_and_bad_sizes_stop_the_plan():
    assert broll3d.pick_slugs("all", ["a", "b"]) == ["a", "b"]
    assert broll3d.pick_slugs("b, a b", ["a", "b"]) == ["b", "a"]
    with pytest.raises(SystemExit, match="nope"):
        broll3d.pick_slugs("a nope", ["a"])
    with pytest.raises(SystemExit):
        broll3d.size("2561x1440")
    assert broll3d.size(" ", allow_empty=True) is None and broll3d.size("3840X2160") == (3840, 2160)


def test_the_plan_prints_the_matrix_for_github(capsys, monkeypatch):
    monkeypatch.setattr(broll3d, "scene_slugs", lambda: ["a", "b"])
    broll3d.main(["plan", "--slugs", "all", "--chunk", "100", "--max-parallel", "40", "--no-parts", "--upscale", ""])
    out = dict(line.split("=", 1) for line in capsys.readouterr().out.splitlines())
    assert json.loads(out["slugs"]) == ["a", "b"] and out["chunks"] == "6" and out["max_parallel"] == "20"
    assert len(json.loads(out["matrix"])["include"]) == 6 and out["upscale"] == "" and out["res"] == "2560x1440"


# --- segments and the master ------------------------------------------------------------------------------------
def test_segment_and_master_encodes_are_the_agreed_formats(tmp_path):
    seg = broll3d.segment_cmd(tmp_path, 16, 30, tmp_path / "s.mp4")
    assert seg[seg.index("-crf") + 1] == "10" and seg[seg.index("-pix_fmt") + 1] == "yuv420p"
    assert seg[seg.index("-start_number") + 1] == "16" and seg[seg.index("-frames:v") + 1] == "15"
    m = broll3d.master_cmd(tmp_path / "l.txt", tmp_path / "m.mp4", (3840, 2160))
    assert m[m.index("-crf") + 1] == "16" and m[m.index("-preset") + 1] == "slow"
    assert "+faststart" in m and "scale=3840:2160:flags=lanczos" in m
    assert "-vf" not in broll3d.master_cmd(tmp_path / "l.txt", tmp_path / "m.mp4", None)


def test_segments_must_cover_the_clip_exactly_once(tmp_path):
    names = ["seg-a-0016-0030.mp4", "seg-a-0001-0015-2560x1440-s64.mp4", "seg-ab-0001-0030.mp4"]
    files = [tmp_path / n for n in names]
    assert [f.name for f in broll3d.order(files, "a", 30)] == [names[1], names[0]]
    with pytest.raises(SystemExit, match="frames 16..30 missing"):
        broll3d.order(files[1:], "a", 30)
    with pytest.raises(SystemExit, match="overlaps"):
        broll3d.order(files + [tmp_path / "seg-a-0010-0020.mp4"], "a", 30)


def test_seam_threshold():
    assert broll3d.seam_ok({"seam": 0.6, "ratio": 9})
    assert broll3d.seam_ok({"seam": 3.0, "ratio": 1.2})
    assert not broll3d.seam_ok({"seam": 12.0, "ratio": 8})


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_chunks_join_into_a_checked_master_with_a_sheet(tmp_path):
    import math
    from PIL import Image, ImageDraw
    total = 30
    frames = tmp_path / "frames"
    frames.mkdir()
    for n in range(1, total + 1):           # a dot circling once: frame 31 would equal frame 1
        im = Image.new("RGB", (96, 54), (20, 20, 60))
        a = 2 * math.pi * (n - 1) / total
        x, y = 48 + 20 * math.cos(a), 27 + 15 * math.sin(a)
        ImageDraw.Draw(im).ellipse((x - 6, y - 6, x + 6, y + 6), fill=(240, 180, 40))
        im.save(frames / f"frame_{n:04d}.png")
    segs = tmp_path / "segs"
    broll3d.segment(frames, 16, 30, segs / broll3d.seg_name("dot", 16, 30))
    broll3d.segment(frames, 1, 15, segs / broll3d.seg_name("dot", 1, 15, "96x54", 64))
    c = broll3d.assemble("dot", segs, tmp_path / "out", (192, 108), total)
    assert (c["width"], c["height"], c["frames"], c["segments"]) == (192, 108, 30, 2)
    assert c["length_ok"] and c["seam_ok"] and c["ratio"] < 2.5
    assert (tmp_path / "out" / "dot.sheet.jpg").stat().st_size > 0
    assert json.loads((tmp_path / "out" / "dot.check.json").read_text())["slug"] == "dot"
    with pytest.raises(SystemExit, match="frames missing"):
        broll3d.segment(frames, 25, 31, segs / "x.mp4")


# --- the machine helper -----------------------------------------------------------------------------------------
def test_the_machine_helper_runs_the_scene_contract_through_the_lock(tmp_path):
    cmd = broll3d_local.render_cmd(Path("broll3d/a/scene.py"), Path("f"), 286, 300, "2560x1440", 64)
    assert cmd[1:] == ["broll3d/a/scene.py", "--out", "f", "--start", "286", "--end", "300", "--res", "2560x1440",
                       "--samples", "64"]
    assert broll3d_local.LOCK.name == "cycles.lock"
    lock = tmp_path / "cycles.lock"
    # while the helper holds the lock, `flock -n` (what the other renders on the machine use) cannot take it
    broll3d_local.locked_run(["sh", "-c", f"flock -n {lock} true && exit 1 || exit 0"], lock)


def test_the_machine_segment_name_says_its_size_and_samples():
    assert broll3d.seg_name("a", 286, 300, "2560x1440", 64) == "seg-a-0286-0300-2560x1440-s64.mp4"
    assert broll3d.SEG_RE.match("seg-a-0286-0300-2560x1440-s64.mp4")["slug"] == "a"


# --- the catalogue ----------------------------------------------------------------------------------------------
def test_a_v3_master_is_recorded_as_a_blender_clip(tmp_path, monkeypatch):
    scenes = tmp_path / "broll3d"
    for slug in ("hall", "unfinished"):
        (scenes / slug).mkdir(parents=True)
        (scenes / slug / "scene.py").write_text("# scene\n")
    (scenes / "hall" / "meta.json").write_text(json.dumps({
        "slug": "hall", "key": "rows of lit server racks in a dark hall", "says": "Where AI runs.",
        "topics": ["data centres"], "avoid": "outage lines", "colours": ["#22D3EE"], "loop": True, "version": 3}))
    monkeypatch.setattr(broll_publish, "BROLL3D", scenes)
    entries = [{"slug": "old", "key": "an older clip", "says": "x", "origin": "code", "url": "https://h/old.mp4"}]
    n = broll_publish.record_v3(entries, {"hall.mp4", "old.mp4"}, {"hall": {"seam": 0.42, "width": 1, "height": 1}},
                                probe_fn=lambda url: {"width": 3840, "height": 2160, "seconds": 10.0},
                                luma_fn=lambda url: 25.3)
    assert n == 1 and entries[-1]["luma"] == 25.3        # measured: a dark clip plays full-screen on paper
    e = entries[-1]
    assert e["origin"] == "blender" and e["version"] == 3 and (e["width"], e["height"]) == (3840, 2160)
    assert e["url"] == cat.release_url("broll-v3", "hall.mp4") and e["loop_score"] == 0.42
    assert e["key"] == "rows of lit server racks in a dark hall" and "ground" not in e
    assert cat.problems(entries) == []
    assert cat.library(entries)["rows of lit server racks in a dark hall"].endswith("/broll-v3/hall.mp4")


def test_a_blender_clip_replaces_the_code_clip_of_the_same_slug_but_never_a_heygen_one(tmp_path, monkeypatch):
    for slug in ("chip-export-gate", "heygen-racks"):
        (tmp_path / slug).mkdir()
        (tmp_path / slug / "scene.py").write_text("")
    monkeypatch.setattr(broll_publish, "BROLL3D", tmp_path)
    v2 = "https://github.com/o/r/releases/download/broll-v2/chip-export-gate.mp4"
    entries = [{"slug": "chip-export-gate", "key": "gold chips at a gate", "says": "s", "origin": "code", "url": v2,
                "ground": "violet", "version": 2}]
    broll_publish.record_v3(entries, {"chip-export-gate.mp4"}, {}, probe_fn=lambda u: {"width": 3840})
    e = entries[0]
    assert (e["origin"], e["version"], e["url_v2"]) == ("blender", 3, v2) and "/broll-v3/" in e["url"]
    assert "ground" not in e and cat.problems(entries) == []
    with pytest.raises(SystemExit, match="slug of its own"):
        broll_publish.record_v3([{"slug": "heygen-racks", "origin": "heygen"}], {"heygen-racks.mp4"}, {},
                                probe_fn=lambda u: {})


def test_the_check_files_are_read_by_clip(tmp_path):
    (tmp_path / "a.check.json").write_text(json.dumps({"slug": "a", "seam": 1.5}))
    assert broll_publish.read_checks(tmp_path) == {"a": {"slug": "a", "seam": 1.5}}
    assert broll_publish.read_checks(tmp_path / "none") == {}


def test_blender_is_a_catalogue_origin():
    assert cat.problems([{"slug": "a", "key": "k", "says": "s", "origin": "blender"}]) == []


def test_every_scene_folder_holds_sources_only():
    for d in (ROOT / "broll3d").iterdir():
        if d.is_dir():
            assert (d / "scene.py").exists(), d.name
            assert not list(d.glob("frame_*.png")) and not (d / "stills").exists(), d.name
            assert all(f.stat().st_size < 2_000_000 for f in d.rglob("*") if f.is_file()), d.name


def test_a_code_master_blender_has_replaced_does_not_stop_the_recording(tmp_path, monkeypatch):
    """2026-12-21: broll-render recorded nothing. «chip-export-gate: the catalogue already has a blender clip of that
    name» ended `--from-release v2` at the first such slug, so two new masters on the release never reached the
    catalogue. The workflow had not run since Blender replaced those clips (13 Dec)."""
    for slug in ("chip-export-gate", "search-field-typing"):
        (tmp_path / slug).mkdir()
        (tmp_path / slug / "clip.html").write_text("")
    (tmp_path / "search-field-typing" / "meta.json").write_text(
        '{"key": "glowing search field", "says": "s", "also": ["search bar typing animation"]}')
    entries = [{"slug": "chip-export-gate", "key": "gold chips at a gate", "says": "s", "origin": "blender", "version": 3,
                "url": "https://github.com/o/r/releases/download/broll-v3/chip-export-gate.mp4"}]
    saved = {}
    monkeypatch.setattr(broll_publish, "BROLL", tmp_path)
    monkeypatch.setattr(broll_publish, "release_assets", lambda tag, repo: {"chip-export-gate.mp4", "search-field-typing.mp4"})
    monkeypatch.setattr(broll_publish, "probe", lambda u: {"width": 3840, "height": 2160, "seconds": 12.0})
    monkeypatch.setattr(cat, "load", lambda: entries)
    monkeypatch.setattr(cat, "save", lambda e: saved.update(entries=e))
    monkeypatch.setattr(cat, "write_library", lambda e: None)
    assert broll_publish.record_release("v2", "o/r") == 0
    gate, new = saved["entries"]
    assert (gate["origin"], gate["version"]) == ("blender", 3) and "/broll-v3/" in gate["url"]      # left as it was
    assert (new["slug"], new["origin"], new["version"], new["width"]) == ("search-field-typing", "code", 2, 3840)
    assert "/broll-v2/search-field-typing.mp4" in new["url"] and new["also"] == ["search bar typing animation"]
