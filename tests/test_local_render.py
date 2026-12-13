"""The 4K final on the founder's Mac (founder 2026-12-11): no keys there, so nothing is bought or asked for, and a
missing piece stops the run with a plain message instead of being quietly replaced; GitHub prepares the week
(phase prepare), the Mac renders, GitHub publishes the Mac's video, and one episode is published once."""
import io
import json
import tarfile
import zipfile
from pathlib import Path

import pytest
import yaml

from pipeline import budget, local
from pipeline.video import eleven_tts as el
from pipeline.video import faces, tts

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def on_mac(monkeypatch):
    monkeypatch.setenv("LOCAL_RENDER", "1")
    for k in ("HEYGEN_API_KEY", "ELEVENLABS_API_KEY", "PIXABAY_API_KEY", "PEXELS_API_KEY", "LOCAL_ALLOW_FALLBACKS"):
        monkeypatch.delenv(k, raising=False)


@pytest.fixture
def on_github(monkeypatch):
    for k in ("LOCAL_RENDER", "HEYGEN_API_KEY", "ELEVENLABS_API_KEY"):
        monkeypatch.delenv(k, raising=False)


def test_local_mode_is_read_from_the_environment(monkeypatch):
    monkeypatch.delenv("LOCAL_RENDER", raising=False)
    assert not local.on()
    for v, want in (("1", True), ("0", False), ("", False), ("yes", True)):
        monkeypatch.setenv("LOCAL_RENDER", v)
        assert local.on() is want


def test_a_stop_is_a_systemexit_that_no_catch_all_swallows():
    with pytest.raises(SystemExit) as e:
        try:
            local.needs_purchase("HeyGen speech", "2026-W50")
        except Exception:  # noqa: BLE001 — the catch-alls that keep an episode going
            pytest.fail("a local stop was caught by `except Exception`")
    msg = str(e.value)
    assert "Nothing was bought" in msg and "phase `prepare`" in msg and "2026-W50" in msg


# ── The key only when buying ─────────────────────────────────────────────────
CFG_EN = {"language": "en", "video": {"heygen": {"voice_id_en": "EN"}}}
CHUNKS_EN = [{"id": "01-face", "role": "face", "text": "Hello there."}, {"id": "02-voice", "role": "voice", "text": "One. Two."}]


def _voiced(tmp_path):
    week = tmp_path / "2026-W50-en"
    week.mkdir()
    dest = tts.voice_week(CHUNKS_EN, CFG_EN, week / "voice.yaml", key="k",
                          speak_fn=lambda s, *a, **k: (f"https://a/{s}.wav", 1.0),
                          fetch_fn=lambda url, dest: dest, join_fn=lambda files, dest: 2.1)
    return week, dest


def test_heygen_voice_kept_line_by_line_needs_no_key(tmp_path, on_mac):
    week, dest = _voiced(tmp_path)
    before = yaml.safe_load(dest.read_text())

    def never(*a, **k):
        raise AssertionError("a sentence was bought")
    tts.voice_week(CHUNKS_EN, CFG_EN, dest, speak_fn=never, fetch_fn=lambda u, d: d, join_fn=lambda f, d: 2.1)
    assert yaml.safe_load(dest.read_text()) == before


def test_heygen_voice_from_the_sentence_store_needs_no_key(tmp_path, on_mac):
    week, dest = _voiced(tmp_path)
    st = {k: {"url": f"https://a/{s}.wav", "duration": 1.0, "text": s}
          for p in tts.plan(CHUNKS_EN, CFG_EN, dest) for s, k in p["sentences"]}
    (week / "heygen_sentences.yaml").write_text(yaml.safe_dump(st))
    dest.unlink()                                     # voice.yaml gone: every line comes back from the store

    def never(*a, **k):
        raise AssertionError("a sentence was bought")
    tts.voice_week(CHUNKS_EN, CFG_EN, dest, speak_fn=never, fetch_fn=lambda u, d: d, join_fn=lambda f, d: 2.1)
    assert set(yaml.safe_load(dest.read_text())) == {"01-face", "02-voice"}


def test_heygen_voice_that_must_buy_stops_on_the_mac_and_asks_for_the_key_elsewhere(tmp_path, on_mac, monkeypatch):
    week, dest = _voiced(tmp_path)
    changed = [CHUNKS_EN[0], {"id": "02-voice", "role": "voice", "text": "A new line."}]
    with pytest.raises(local.Stop, match="HeyGen speech for 02-voice"):
        tts.voice_week(changed, CFG_EN, dest, speak_fn=lambda *a, **k: pytest.fail("bought"))
    monkeypatch.delenv("LOCAL_RENDER")
    with pytest.raises(RuntimeError, match="HEYGEN_API_KEY"):
        tts.voice_week(changed, CFG_EN, dest, speak_fn=lambda *a, **k: pytest.fail("bought"))


FCFG = {"video": {"heygen": {"face_image": "assets/p.png", "face_usd_per_second": 0.04}}}
FCHUNKS = [{"id": "01-face", "role": "face", "text": "Hi."}, {"id": "02-voice", "role": "voice", "text": "News."}]


def _face_voice(tmp_path):
    p = tmp_path / "2026-W50" / "voice.yaml"
    p.parent.mkdir()
    p.write_text(yaml.safe_dump({"01-face": {"audio": "https://a/1.wav", "duration": 10.0, "text_sha": "s1"},
                                 "02-voice": {"audio": "https://a/2.wav", "duration": 5.0, "text_sha": "s2"}}))
    return p


def test_face_clips_in_the_store_are_attached_without_a_key(tmp_path, on_mac):
    p = _face_voice(tmp_path)
    image = "https://raw/x/main/assets/p.png"
    (p.parent / "faces.yaml").write_text(yaml.safe_dump(
        {faces.face_key({"text_sha": "s1"}, image, None): {"video": "https://release/face.mp4", "at": "2026-12-11T00:00:00Z"}}))
    made = faces.face_week(p, FCHUNKS, FCFG, "https://raw/x/main", make_fn=lambda *a, **k: pytest.fail("bought"),
                           balance_fn=lambda k: pytest.fail("the wallet was asked"))
    assert made == [] and yaml.safe_load(p.read_text())["01-face"]["video"] == "https://release/face.mp4"


def test_a_face_clip_to_buy_stops_on_the_mac(tmp_path, on_mac):
    p = _face_voice(tmp_path)
    with pytest.raises(local.Stop, match=r"1 HeyGen face clip\(s\) \(01-face, about 10 s, \$0.40\)"):
        faces.face_week(p, FCHUNKS, FCFG, "https://raw/x/main", make_fn=lambda *a, **k: pytest.fail("bought"))


def test_a_face_clip_to_buy_without_a_key_on_github_is_the_old_error(tmp_path, on_github):
    p = _face_voice(tmp_path)
    with pytest.raises(RuntimeError, match="HEYGEN_API_KEY is not set"):
        faces.face_week(p, FCHUNKS, FCFG, "https://raw/x/main", make_fn=lambda *a, **k: pytest.fail("bought"))


def test_elevenlabs_kept_lines_need_no_key_and_a_new_sentence_stops(tmp_path, on_mac):
    cfg = {"video": {"elevenlabs": {"voice_id": "v"}}}
    chunks = [{"id": "01-voice", "role": "voice", "text": "Hello."}]
    dest = tmp_path / "voice.yaml"
    el.voice_week(chunks, cfg, dest, "2026-X1", key="k", speak_fn=lambda t, v, k, s, **kw: (b"x", 1.0, []),
                  publish_fn=lambda files, tag: {f.name: f"https://gh/{f.name}" for f in files})
    el.voice_week(chunks, cfg, dest, "2026-X1", speak_fn=lambda *a, **k: pytest.fail("bought"),
                  publish_fn=lambda files, tag: {f.name: f"https://gh/{f.name}" for f in files})
    with pytest.raises(local.Stop, match="ElevenLabs speech"):
        el.voice_week([{"id": "01-voice", "role": "voice", "text": "Something new."}], cfg, dest, "2026-X1",
                      speak_fn=lambda *a, **k: pytest.fail("bought"), publish_fn=lambda f, t: {})


def test_assemble_preflight_on_the_mac_stops_before_anything_when_faces_are_missing(tmp_path, on_mac, monkeypatch):
    import run_pipeline as rp
    out = tmp_path / "2026-W50-en"
    out.mkdir()
    cfg = {"language": "en", "scripting": {"words_per_minute_en": 150},
           "video": {"heygen": {"voice_id_en": "EN", "face_image": "assets/p.png", "face_usd_per_second": 0.10,
                                "auto_faces": True}}}
    budget.set_job("render", cfg=cfg)
    monkeypatch.setattr(faces, "balance", lambda *a, **k: pytest.fail("the wallet was asked"))
    chunks = [{"id": "01-face", "role": "face", "text": " ".join(["word"] * 30) + "."}]
    with pytest.raises(local.Stop, match=r"12 s of face clips"):
        rp._heygen_preflight(cfg, out, chunks, None, True, False, True)


# ── The director ─────────────────────────────────────────────────────────────
def _director_cfg():
    return {"language": "en", "scripting": {"model": "m"}, "visuals": {}}


def test_the_director_is_never_asked_on_the_mac(tmp_path, on_mac, monkeypatch):
    import run_pipeline as rp
    from pipeline.scripting import director
    monkeypatch.setattr(director, "direct", lambda *a, **k: pytest.fail("the director was asked"))
    out = tmp_path / "2026-W50-en"
    out.mkdir()
    script = "Plain words only, no shots at all here."
    with pytest.raises(local.Stop, match="director's shots"):
        rp._directed(_director_cfg(), out, script)
    key = rp.director_key(_director_cfg(), script, rp._charts(out)[0])
    directed = "[Visual: stock lab]\nPlain words only, no shots at all here."
    (out / "director_cache.yaml").write_text(yaml.safe_dump({key: directed}))
    assert rp._directed(_director_cfg(), out, script) == directed


def test_the_canary_is_skipped_on_the_mac():
    text = (ROOT / "run_pipeline.py").read_text(encoding="utf-8")
    assert "if args.phase in CLAUDE_PHASES and not local.on():" in text
    assert "prepare" in text.split("CLAUDE_PHASES = ")[1].split("}")[0]


# ── Recorded stock answers ───────────────────────────────────────────────────
SCRIPT = "[Visual: stock robot lab]\nWords here.\n[Visual: stock data centre]\nMore words.\n[Visual: title Hi]\nEnd."


def test_prepare_records_every_search_the_render_can_make(tmp_path, monkeypatch):
    from pipeline.post import visual_assets as va
    from pipeline.scripting.director import HOUSE_STOCK
    out = tmp_path / "2026-W50"
    out.mkdir()
    (out / "stock_used.json").write_text(json.dumps([{"search": "robot lab", "id": "pixabay_7"}]))
    asked, ids = [], []
    va.write_stock_index(SCRIPT, {"visuals": {}}, out, search=lambda q: asked.append(q) or [{"id": f"pixabay_{len(asked)}"}],
                         by_id=lambda pid: ids.append(pid) or [{"id": pid}])
    idx = json.loads((out / "stock_index.json").read_text())
    assert "robot lab" in idx["searches"] and "data centre" in idx["searches"] and "Hi" not in idx["searches"]
    assert set(HOUSE_STOCK) <= set(idx["searches"])            # the shot plan's own house searches
    assert ids == ["pixabay_7"] and idx["ids"]["pixabay_7"] == [{"id": "pixabay_7"}]
    assert idx["rules"] == va.STOCK_RULES


def test_prepare_records_the_searches_of_the_directed_script(tmp_path, on_github, monkeypatch):
    """2026-12-11: prepare read the searches from script.md as it lay there. A script with no shots yet gave only the
    house searches, and the Mac's render, which directs it from the kept shots, stopped on the first real one."""
    import run_pipeline as rp
    from pipeline.post import visual_assets as va
    from pipeline.scripting import director
    out = tmp_path / "2026-W50-en"
    out.mkdir()
    plain = "Plain words only, no shots at all here."
    (out / "script.md").write_text(plain + "\n")
    directed = "[Visual: stock robot lab]\n" + plain
    asked, calls = [], []
    monkeypatch.setattr(director, "direct", lambda *a, **k: calls.append(1) or directed)   # never the real director
    monkeypatch.setattr(va, "stock_search", lambda cfg: ("test", lambda q: asked.append(q) or [{"id": "pixabay_1"}]))
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)
    rp._prepare_rest({**_director_cfg(), "visuals": {"enabled": True}}, out)
    idx = json.loads((out / "stock_index.json").read_text())
    assert calls == [1] and "robot lab" in idx["searches"] and "robot lab" in asked
    assert (out / "script.md").read_text().startswith("[Visual: stock robot lab]")   # the kit carries the shots
    assert (out / "local_kit.json").exists()
    rp._prepare_rest({**_director_cfg(), "visuals": {"enabled": True}}, out)          # directed already: not asked again
    assert calls == [1]


def test_the_mac_reads_the_recorded_answers_and_stops_on_a_search_it_has_none_for(tmp_path, on_mac):
    from pipeline.post import visual_assets as va
    out = tmp_path / "2026-W50"
    out.mkdir()
    with pytest.raises(local.Stop, match="no recorded stock answers"):
        va.offline_stock(out)
    (out / "stock_index.json").write_text(json.dumps({"rules": va.STOCK_RULES, "provider": "pixabay",
                                                       "searches": {"Robot Lab": [{"id": "pixabay_1"}]},
                                                       "ids": {"pixabay_9": [{"id": "pixabay_9"}]}}))
    provider, search, by_id = va.offline_stock(out)
    assert provider == "pixabay" and search("robot  lab") == [{"id": "pixabay_1"}]
    assert by_id("pixabay_9") == [{"id": "pixabay_9"}]
    with pytest.raises(local.Stop, match="«city at night»"):
        search("city at night")
    with pytest.raises(local.Stop, match="pixabay_5"):
        by_id("pixabay_5")
    (out / "stock_index.json").write_text(json.dumps({"rules": "old", "searches": {}, "ids": {}}))
    with pytest.raises(local.Stop, match="other footage rules"):
        va.offline_stock(out)


def test_a_failed_shot_stops_the_mac_unless_fallbacks_are_allowed():
    text = (ROOT / "pipeline" / "post" / "visual_assets.py").read_text(encoding="utf-8")
    assert text.count("if local.on() and not local.allow_fallbacks():") == 2   # the shot loop and the card pool


# ── The kit ──────────────────────────────────────────────────────────────────
def _week(tmp_path, name="2026-W50"):
    w = tmp_path / "output" / name
    for rel, body in {"script.md": "x", "voice.yaml": "a: 1", "voice_pack.json": "{}", "stock_index.json": "{}",
                      "plan.json": "{}", "final_subtitled.mp4": "V", "talking_head.mp4": "V", "faces/f.mp4": "V",
                      "card_cache/k.json": "{}", "eleven/s.mp3": "A", "final_pieces.json": "{}", "shorts/s.mp4": "V",
                      "thumbnail.png": "P", "subtitles.final.srt": "1"}.items():
        (w / rel).parent.mkdir(parents=True, exist_ok=True)
        (w / rel).write_text(body)
    return w


def test_the_kit_is_the_weeks_folder_without_media(tmp_path):
    w = _week(tmp_path)
    names = {str(p) for p in local.kit_files(w)}
    assert {"script.md", "voice.yaml", "voice_pack.json", "stock_index.json", "plan.json", "thumbnail.png"} <= names
    assert not names & {"final_subtitled.mp4", "talking_head.mp4", "faces/f.mp4", "card_cache/k.json", "eleven/s.mp3",
                        "final_pieces.json", "shorts/s.mp4"}
    with pytest.raises(FileNotFoundError):
        local.make_kit(w, tmp_path / "kit")                 # only after phase prepare wrote its manifest
    local.write_manifest(w, tmp_path)
    local.make_kit(w, tmp_path / "kit")
    assert (tmp_path / "kit" / "2026-W50" / "voice.yaml").exists()
    assert not (tmp_path / "kit" / "2026-W50" / "final_subtitled.mp4").exists()


def test_a_kit_made_for_another_script_is_refused(tmp_path):
    w = _week(tmp_path)
    rev = tmp_path / "reviewed" / "2026-W50"
    rev.mkdir(parents=True)
    (rev / "script.md").write_text("approved")
    local.write_manifest(w, tmp_path)
    assert local.kit_problem(w, tmp_path) is None
    (rev / "script.md").write_text("approved, then edited")
    assert "changed after GitHub's prepare run" in local.kit_problem(w, tmp_path)
    (w / "local_kit.json").unlink()
    assert "never prepared" in local.kit_problem(w, tmp_path)


# ── The Mac's video on its way to the publish run ────────────────────────────
def test_a_video_is_cut_into_parts_and_joined_back_checked(tmp_path):
    from scripts import local_release as lr
    src = tmp_path / "final_subtitled.mp4"
    src.write_bytes(bytes(range(256)) * 41)                # 10,496 bytes
    parts = lr.split(src, tmp_path / "up", part_bytes=4000)
    assert [p["size"] for p in parts] == [4000, 4000, 2496]
    out = lr.join(parts, tmp_path / "up", tmp_path / "joined.mp4", lr.sha256(src))
    assert out.read_bytes() == src.read_bytes()
    (tmp_path / "up" / parts[1]["name"]).write_bytes(b"x" * 4000)
    with pytest.raises(ValueError, match="damaged"):
        lr.join(parts, tmp_path / "up", tmp_path / "joined2.mp4", lr.sha256(src))


def test_the_weeks_files_leave_the_heavy_media_and_keep_what_publish_reads(tmp_path):
    from scripts import local_release as lr
    w = _week(tmp_path)
    names = {str(p) for p in lr.week_files(w)}
    assert {"plan.json", "thumbnail.png", "subtitles.final.srt", "shorts/s.mp4", "script.md"} <= names
    assert not names & {"final_subtitled.mp4", "talking_head.mp4", "faces/f.mp4", "eleven/s.mp3"}


def test_an_archive_that_reaches_outside_the_week_is_refused(tmp_path):
    from scripts import local_release as lr
    bad = tmp_path / "bad.tar.gz"
    with tarfile.open(bad, "w:gz") as tar:
        info = tarfile.TarInfo("../../evil.txt")
        info.size = 3
        tar.addfile(info, io.BytesIO(b"bad"))
    with pytest.raises(ValueError, match="refusing"):
        lr.safe_extract(bad, tmp_path / "week")
    assert not (tmp_path.parent / "evil.txt").exists()


def test_local_video_names_this_weeks_release_only():
    from scripts import local_release as lr
    assert lr.parse_tag("final4k-2026-W50", "2026-W50") == "final4k-2026-W50"
    assert lr.parse_tag("true", "2026-W50") == "final4k-2026-W50"
    for bad in ("final4k-2026-W49", "final4k-2026-W50-en", "voice-2026-W50"):
        with pytest.raises(ValueError):
            lr.parse_tag(bad, "2026-W50")


class FakeResp:
    def __init__(self, code=200, data=None, body=b""):
        self.status_code, self._d, self._b = code, data, body

    def json(self):
        return self._d

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def iter_content(self, n):
        yield self._b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_the_publish_run_fetches_the_macs_video_from_the_draft_release(tmp_path, monkeypatch):
    """Every part downloaded, checked and joined; the week's files land beside the video in output/<week>/."""
    from scripts import local_release as lr
    w = _week(tmp_path / "mac")
    up = tmp_path / "up"
    tarball = lr.make_tarball(w, tmp_path / lr.TARBALL)
    files = [{"name": f.name, "size": f.stat().st_size, "sha256": lr.sha256(f), "parts": lr.split(f, up, part_bytes=7)}
             for f in (w / lr.VIDEO, tarball)]
    (up / lr.MANIFEST).write_text(json.dumps({"week": "2026-W50", "files": files}))
    blobs = {p.name: p.read_bytes() for p in up.iterdir()}
    assets = [{"id": i, "name": n, "size": len(b)} for i, (n, b) in enumerate(sorted(blobs.items()))]

    class Http:
        def get(self, url, **kw):
            if url.endswith("/releases"):
                return FakeResp(data=[{"tag_name": "final4k-2026-W50", "draft": True, "assets": assets}])
            aid = int(url.rsplit("/", 1)[1])
            return FakeResp(body=blobs[assets[aid]["name"]])
    monkeypatch.setenv("GH_TOKEN", "t")
    out_root = tmp_path / "runner" / "output"
    video = lr.fetch("final4k-2026-W50", "2026-W50", repo="o/r", out_root=out_root, http=Http())
    assert video.read_text() == "V" and (out_root / "2026-W50" / "plan.json").exists()
    assert (out_root / "2026-W50" / "shorts" / "s.mp4").exists()
    # an unfinished upload (no manifest) is refused, never published half
    assets[:] = [a for a in assets if a["name"] != lr.MANIFEST]
    with pytest.raises(RuntimeError, match="did not finish"):
        lr.fetch("final4k-2026-W50", "2026-W50", repo="o/r", out_root=tmp_path / "r2" / "output", http=Http())


# ── One episode, one upload ──────────────────────────────────────────────────
Q = [{"week": "2026-W50", "video_id": "AAA", "status": "waiting", "release_at": "2026-12-13T13:00:00Z"},
     {"week": "2026-W50-en", "video_id": "EEE", "status": "waiting"},
     {"week": "2026-W49", "video_id": "OLD", "status": "deleted"}]


def test_a_second_publish_of_a_week_is_refused():
    from scripts.publish_guard import verdict
    ok, why = verdict(Q, "2026-W50", set(), again=False)
    assert not ok and "AAA" in why and "publish_again" in why
    assert verdict(Q, "2026-W51", set(), again=False)[0]                   # a week with no upload
    assert verdict(Q, "2026-W49", set(), again=False)[0]                   # its upload was deleted
    assert verdict(Q, "2026-W50", {"AAA"}, again=False)[0]                 # the same upload: only announcing is left
    assert verdict(Q, "2026-W50", set(), again=True)[0]                    # the founder's deliberate second upload
    assert not verdict(Q, "2026-W50-en", {"AAA"}, again=False)[0]          # W50 is not W50-en


def test_the_guard_reads_main_as_it_is_now_and_never_guesses():
    import base64
    from scripts import publish_guard as pg

    class Done:
        def __init__(self, code, out="", err=""):
            self.returncode, self.stdout, self.stderr = code, out, err
    body = base64.b64encode(json.dumps(Q).encode()).decode()
    seen = []
    assert pg.main_releases("o/r", run=lambda cmd, **k: seen.append(cmd) or Done(0, body + "\n")) == Q
    assert "repos/o/r/contents/data/releases.json?ref=main" in seen[0]
    assert pg.main_releases("o/r", run=lambda cmd, **k: Done(1, err="HTTP 404: Not Found")) == []
    with pytest.raises(RuntimeError):
        pg.main_releases("o/r", run=lambda cmd, **k: Done(1, err="HTTP 502"))


def test_own_video_ids_come_from_the_weeks_record(tmp_path):
    from scripts.publish_guard import own_video_ids
    (tmp_path / "youtube.json").write_text(json.dumps({"video_id": "AAA"}))
    (tmp_path / "plan.json").write_text(json.dumps({"youtube_video_id": "BBB"}))
    assert own_video_ids(tmp_path) == {"AAA", "BBB"}


# ── The Mac's command ────────────────────────────────────────────────────────
def test_the_mac_render_never_carries_a_paid_key_and_matches_githubs_whisper(monkeypatch):
    from scripts import render_local as rl
    for k in rl.PAID_KEYS:
        monkeypatch.setenv(k, "secret")
    monkeypatch.setenv("NO_SPEND", "1")
    env = rl.child_env("o/r", "final", False, "/opt/ff/bin")
    assert not any(k in env for k in rl.PAID_KEYS) and "NO_SPEND" not in env
    assert {"ANTHROPIC_API_KEY", "HEYGEN_API_KEY", "ELEVENLABS_API_KEY", "PIXABAY_API_KEY"} <= set(rl.PAID_KEYS)
    assert env["LOCAL_RENDER"] == "1" and env["FINAL_4K"] == "1" and "DRAFT" not in env
    assert env["GITHUB_REPOSITORY"] == "o/r" and env["PATH"].startswith("/opt/ff/bin")
    wf = yaml.safe_load((ROOT / ".github/workflows/weekly.yml").read_text())["jobs"]["render"]["env"]
    assert env["WHISPER_MODEL"] == wf["WHISPER_MODEL"] and env["WHISPER_MODEL_EN"] == wf["WHISPER_MODEL_EN"]
    d = rl.child_env("o/r", "draft", True, None)
    assert d["DRAFT"] == "1" and "FINAL_4K" not in d and d["LOCAL_ALLOW_FALLBACKS"] == "1"


def test_ffmpeg_lacking_libass_is_named():
    from scripts.render_local import ffmpeg_missing
    enc = " V....D libx264              libx264 H.264\n A....D aac                  AAC\n A....D libmp3lame  MP3\n A....D pcm_s16le PCM\n"
    fil = "\n".join(f" ... {f}  V->V  x" for f in ("subtitles", "drawtext", "loudnorm", "ebur128", "zoompan", "xfade",
                                                    "overlay", "scale"))
    assert ffmpeg_missing(enc, fil) == ["filter ass"]
    assert ffmpeg_missing(enc, fil + "\n ... ass  V->V  x") == []


def test_the_kit_zip_cannot_write_outside_its_week(tmp_path):
    from scripts import render_local as rl
    z = tmp_path / "k.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("2026-W50/voice.yaml", "a: 1")
        f.writestr("2026-W50/../2026-W49/voice.yaml", "x")
    with pytest.raises(rl.Stop, match="outside"):
        rl.safe_unzip(z, tmp_path / "output", "2026-W50")
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("2026-W50/voice.yaml", "a: 1")
    assert rl.safe_unzip(z, tmp_path / "output", "2026-W50") == 1


def test_a_week_name_is_a_folder_name():
    from scripts.render_local import WEEK_RE
    for ok in ("2026-W50", "2026-W50-en", "2026-12-11-gitex-wrap-en"):
        assert WEEK_RE.match(ok)
    for bad in ("../etc", "a/b", "", "W"):
        assert not WEEK_RE.match(bad)


# ── The workflow ─────────────────────────────────────────────────────────────
def _wf():
    return yaml.safe_load((ROOT / ".github/workflows/weekly.yml").read_text(encoding="utf-8"))


def test_prepare_is_a_phase_that_uploads_the_kit_and_renders_nothing():
    wf = _wf()
    assert "prepare" in wf[True]["workflow_dispatch"]["inputs"]["phase"]["options"]
    steps = wf["jobs"]["render"]["steps"]
    kit = [s for s in steps if "kit-week-" in str(s.get("with", {}).get("name", ""))]
    assert kit and "inputs.phase == 'prepare'" in kit[0]["if"] and "inputs.test_run && 'test-'" in kit[0]["with"]["name"]
    make = [s for s in steps if "pipeline.local kit" in str(s.get("run", ""))]
    assert make and steps.index(make[0]) < steps.index(kit[0])
    ff = [s for s in steps if s.get("name") == "Install ffmpeg + Arabic font (post phase)"][0]
    assert "inputs.phase == 'prepare'" in ff["if"]           # the voice step joins sentences with ffmpeg


def test_publish_takes_the_macs_video_only_when_asked_and_is_guarded_both_ways():
    wf = _wf()
    assert wf[True]["workflow_dispatch"]["inputs"]["local_video"]["default"] == ""
    assert len(wf[True]["workflow_dispatch"]["inputs"]) <= 25          # GitHub's limit
    steps = wf["jobs"]["render"]["steps"]
    names = [s.get("name") for s in steps]
    find = steps[names.index("Find the run that holds the week's artifact")]
    assert find["if"] == "inputs.local_video == ''"                   # GitHub's own publish: as before
    fetch = steps[names.index("Fetch the Mac's render (publish with local_video)")]
    assert fetch["if"] == "inputs.phase == 'publish' && inputs.local_video != ''"
    guard = steps[names.index("One episode, one upload (publish)")]
    assert guard["if"] == "inputs.phase == 'publish'" and "publish_guard.py" in guard["run"]
    assert names.index("Fetch the Mac's render (publish with local_video)") < names.index("Apply an edited script, if one was committed") \
        < names.index("One episode, one upload (publish)") < names.index("Run phase")
    assert "inputs.publish_again && '1'" in guard["env"]["PUBLISH_AGAIN"]
    assert "week={1}" in (ROOT / ".github/workflows/weekly.yml").read_text().split("run-name:")[1].splitlines()[0]
