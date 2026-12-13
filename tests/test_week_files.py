"""Lighter quick phases (2026-12-11, founder-approved savings). voicelisten went through the whole render job: the
week's artifact downloaded (W48-en: 5.5 GB) and all of output/ uploaded again, and publish and announce uploaded it
again too. Now voicelisten reads only the week's text files out of the artifact's zip (scripts/week_files.py pick),
and the three phases upload only their text files (light-week-<week>), laid over the week's artifact by the next run.

What each phase reads, traced through run_pipeline.py:
- voicelisten (phase_assemble listen_only): script.md, voice_pack.json/.src (and voice_pack.md when the pack is cut
  again), voice.yaml, items.json, source_map.md, legal.md, director_cache.yaml, the voice and face stores (yaml, local
  copy and voice-<week> / voice-shared release), usage.json. Its audio is fetched from release links, never from the
  artifact. Proved below by an audit hook on every file opened during a voicelisten.
- publish (run_publish, phase_announce): the rendered videos, Shorts, thumbnail, captions: the whole artifact. Writes
  youtube.json (the "one upload per week" guard), description.txt, newsletter.md: text, carried by light-week.
- announce: final_subtitled.mp4 (LinkedIn and Facebook), plan.json; writes linkedin_episode.mp4, a cache never read
  after a green announce (each channel is posted once, data/announced.json), and newsletter.md.
None of the three transcribes (no Whisper), none restores the stock cache, and all three need ffmpeg (join_mp3 and the
listen file; LinkedIn's lighter copy), so they keep the render image (44 s of setup against 76 s to 9 min without)."""
import hashlib
import io
import json
import re
import sys
import zipfile
from pathlib import Path

import pytest
import yaml

from scripts import week_files as wf

ROOT = Path(__file__).resolve().parent.parent
LIGHT = ("voicelisten", "publish", "announce")
PHASES = ["polish", "score", "direct", "video", "import", "post", "publish", "announce", "voicepack", "voicecheck",
          "voicelisten", "assemble", "shorts", "translate"]


# ── the zip, read by range ───────────────────────────────────────────────────
class Resp:
    def __init__(self, code, data=b"", headers=None):
        self.status_code, self._data, self.headers, self.closed = code, data, headers or {}, False

    @property
    def content(self):
        if self.status_code != 206:
            raise AssertionError("a body other than a range was read")
        return self._data

    def close(self):
        self.closed = True


class Store:
    """A storage link that answers range requests (Azure's, as GitHub hands out), counting what it sends."""

    def __init__(self, blob: bytes, expire_first: bool = False, ignore_range: bool = False):
        self.blob, self.sent, self.requests, self.links = blob, 0, 0, 0
        self.expire_first, self.ignore_range = expire_first, ignore_range

    def locate(self) -> str:
        self.links += 1
        return f"https://blob/{self.links}"

    def get(self, url, headers=None, **kw):
        self.requests += 1
        if self.expire_first and url == "https://blob/1":
            return Resp(403)
        if self.ignore_range:
            return Resp(200, self.blob)
        a, b = map(int, re.match(r"bytes=(\d+)-(\d+)", headers["Range"]).groups())
        part = self.blob[a:b + 1]
        self.sent += len(part)
        return Resp(206, part, {"Content-Range": f"bytes {a}-{a + len(part) - 1}/{len(self.blob)}"})


def _week_zip() -> tuple[bytes, dict[str, bytes]]:
    """A week's artifact as upload-artifact zips it: paths relative to output/, videos beside the text files."""
    import random
    rnd = random.Random(1)
    files = {"2026-W50/script.md": "[Section: a]\nمرحبا\n".encode(), "2026-W50/voice.yaml": b"01-face: {audio: x}\n",
             "2026-W50/voice_pack.json": b'{"chunks": []}', "2026-W50/voice_pack.src": b"abc\n",
             "2026-W50/youtube.json": b'{"video_id": "v"}', "2026-W50/shorts/shorts.json": b"[]",
             "2026-W50/voice_listen-1a2b.mp3": b"ID3listen"}
    big = {"2026-W50/final_subtitled.mp4": rnd.randbytes(3_000_000), "2026-W50/talking_head.mp4": rnd.randbytes(2_000_000),
           "2026-W50/eleven/s-1.mp3": rnd.randbytes(300_000), "2026-W50/card_cache/c.png": rnd.randbytes(400_000)}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        order = list(big.items())[:2] + list(files.items())[:4] + list(big.items())[2:] + list(files.items())[4:]
        for k, (name, data) in enumerate(order):
            info = zipfile.ZipInfo(name)
            info.compress_type = zipfile.ZIP_STORED if name.endswith(".mp4") else zipfile.ZIP_DEFLATED
            with z.open(info, "w", force_zip64=k % 2 == 0) as f:   # large artifacts are ZIP64
                f.write(data)
    return buf.getvalue(), files


def test_only_text_files_and_the_listen_file_are_small():
    for name in ("w/script.md", "w/voice.yaml", "w/voice_pack.src", "w/items.json", "w/x.srt", "w/sub/a.YAML",
                 "w/voice_listen-0f.mp3"):
        assert wf.small(name), name
    for name in ("w/final_subtitled.mp4", "w/eleven/s-1.mp3", "w/narration.wav", "w/card_cache/c.png", "w/",
                 "w/linkedin_episode.mp4", "w/thumbnail.png"):
        assert not wf.small(name), name


def test_pick_reads_the_text_files_and_not_the_videos(tmp_path):
    blob, files = _week_zip()
    store = Store(blob)
    got = wf.extract_small(wf.RangeFile(store.locate, store.get, block=1 << 16), tmp_path)
    assert sorted(got) == sorted(files)
    for name, data in files.items():
        assert (tmp_path / name).read_bytes() == data
    assert not (tmp_path / "2026-W50" / "final_subtitled.mp4").exists()
    assert store.sent < len(blob) / 10            # a few blocks, never the 5.7 MB of video


def test_pick_asks_for_a_fresh_link_when_the_signed_one_ran_out(tmp_path):
    blob, files = _week_zip()
    store = Store(blob, expire_first=True)
    assert sorted(wf.extract_small(wf.RangeFile(store.locate, store.get), tmp_path)) == sorted(files)
    assert store.links == 2


def test_pick_stops_at_once_when_ranges_are_not_honoured(tmp_path):
    store = Store(_week_zip()[0], ignore_range=True)
    with pytest.raises(wf.RangeRefused):
        wf.RangeFile(store.locate, store.get)      # Resp.content would fail the test had the body been read


def test_the_artifact_link_is_the_redirect_github_answers():
    seen = []

    def get(url, **kw):
        seen.append((url, kw))
        return Resp(302, headers={"Location": "https://blob/signed"})
    assert wf.artifact_locator("42", "o/r", "tok", get)() == "https://blob/signed"
    url, kw = seen[0]
    assert url == "https://api.github.com/repos/o/r/actions/artifacts/42/zip" and kw["allow_redirects"] is False
    assert kw["headers"]["Authorization"] == "Bearer tok"
    with pytest.raises(wf.RangeRefused):
        wf.artifact_locator("42", "o/r", "tok", lambda url, **kw: Resp(404))()


def test_a_failed_pick_says_so_and_fails_the_step(monkeypatch, capsys):
    monkeypatch.delenv("GH_TOKEN", raising=False)
    assert wf.main(["pick", "42", "output"]) == 1
    assert "whole artifact is downloaded instead" in capsys.readouterr().out


def test_stage_keeps_the_text_files_at_their_paths(tmp_path):
    src = tmp_path / "output"
    for name, data in {"W/youtube.json": "{}", "W/newsletter.md": "x", "W/final_subtitled.mp4": "v",
                       "W/linkedin_episode.mp4": "v", "W/eleven/a.mp3": "a", "W/voice_listen-1.mp3": "l",
                       "W-en/voice.yaml": "y"}.items():
        (src / name).parent.mkdir(parents=True, exist_ok=True)
        (src / name).write_text(data)
    assert wf.main(["stage", str(src), str(tmp_path / "light")]) == 0
    kept = sorted(p.relative_to(tmp_path / "light").as_posix() for p in (tmp_path / "light").rglob("*") if p.is_file())
    assert kept == ["W-en/voice.yaml", "W/newsletter.md", "W/voice_listen-1.mp3", "W/youtube.json"]


# ── what a voicelisten opens ─────────────────────────────────────────────────
_OPENED: list | None = None


def _audit(event, args):
    if event == "open" and _OPENED is not None and isinstance(args[0], (str, Path)):
        _OPENED.append((str(args[0]), args[1]))


sys.addaudithook(_audit)


def test_a_voicelisten_opens_only_the_files_the_pick_restores(tmp_path, monkeypatch):
    """The proof behind the pick: a voicelisten run against a week holding videos too opens only small files."""
    global _OPENED
    import run_pipeline as rp
    from pipeline.video import eleven_tts, faces, listen, tts
    week = "2026-W50-en"
    out, rev = tmp_path / "output" / week, tmp_path / "reviewed" / week
    out.mkdir(parents=True)
    rev.mkdir(parents=True)
    script = "[Section: a]\n\n[Face]\nHello and welcome.\n\n[Visual: stock city]\nThe news.\n"
    (out / "script.md").write_text(script)
    chunks = [{"id": "01-face", "role": "face", "text": "Hello and welcome."},
              {"id": "02-voice", "role": "voice", "text": "The news."}]
    (out / "voice_pack.json").write_text(json.dumps({"week": week, "chunks": chunks}))
    (out / "voice_pack.src").write_text(hashlib.sha256(script.encode()).hexdigest() + "\n")
    (out / "items.json").write_text("[]")
    entry = {"duration": 3.0, "text_sha": tts.text_sha("Hello and welcome."), "voice_sig": "elevenlabs:abc"}
    (out / "voice.yaml").write_text(yaml.safe_dump({
        "01-face": {"audio": "https://release/voice-w/new.mp3", **entry},
        "02-voice": {"audio": "https://release/voice-w/2.mp3", "duration": 2.0, "text_sha": tts.text_sha("The news.")}}))
    for big in ("talking_head.mp4", "final_subtitled.mp4", "eleven/s-1.mp3", "card_cache/c.png", "narration.wav"):
        (out / big).parent.mkdir(parents=True, exist_ok=True)
        (out / big).write_bytes(b"\0" * 64)
    # the standing intro, bought in an earlier episode: the listen file must play that clip's own take
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "p.png").write_bytes(b"picture")
    monkeypatch.setattr(faces, "ROOT", tmp_path)
    cfg = {"language": "en", "video": {"heygen": {"auto_faces": True, "face_image": "assets/p.png"}}}
    image = "https://raw.githubusercontent.com/wisamk-ctrl/ai-youtube-pipeline/main/assets/p.png"
    sk = faces.shared_key(entry, image, None, faces.picture_id(cfg))
    (out / "faces_shared.yaml").write_text(yaml.safe_dump(
        {sk: {"video": "https://release/voice-shared/face.mp4", "audio": "https://release/voice-shared/intro.mp3",
              "duration": 3.4}}))
    monkeypatch.setattr(rp, "ROOT", tmp_path)
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    monkeypatch.setenv("HEYGEN_API_KEY", "k")
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)

    def build(ids, after, o):
        (o / "voice_listen-1.mp3").write_bytes(b"l")
        return o / "voice_listen-1.mp3"
    monkeypatch.setattr(listen, "build", build)
    monkeypatch.setattr(eleven_tts, "publish", lambda files, tag: {f.name: f"https://release/{tag}/{f.name}" for f in files})
    _OPENED = []
    try:
        rp.phase_assemble(cfg, out, listen_only=True)
        opened = list(_OPENED)
    finally:
        _OPENED = None
    inside = sorted({Path(p).resolve().relative_to(out.resolve()).as_posix() for p, _ in opened
                     if Path(p).resolve().is_relative_to(out.resolve())})
    assert "voice.yaml" in inside and "voice_pack.json" in inside and "script.md" in inside
    assert all(wf.small(name) for name in inside), inside
    after = yaml.safe_load((out / "voice.yaml").read_text())["01-face"]
    assert after["audio"] == "https://release/voice-shared/intro.mp3" and after["duration"] == 3.4
    assert "`01-face`" in (out / "voice_listen.md").read_text()


# ── the workflow, step by step ───────────────────────────────────────────────
def _weekly() -> dict:
    return yaml.safe_load((ROOT / ".github" / "workflows" / "weekly.yml").read_text(encoding="utf-8"))


class NS:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def __getattr__(self, name):          # anything not set reads as GitHub's empty value
        return ""


def _truth(expr: str, ctx: dict) -> bool:
    """A GitHub `if:` in the small dialect weekly.yml uses, evaluated in Python."""
    e = expr.strip()
    if e.startswith("${{") and e.endswith("}}"):
        e = e[3:-2]
    status = re.search(r"\b(success|failure|always|cancelled)\(\)", e)
    py = re.sub(r"!(?!=)", " not ", e.replace("&&", " and ").replace("||", " or "))
    py = re.sub(r"\btrue\b", "True", re.sub(r"\bfalse\b", "False", py))
    env = {"success": lambda: True, "failure": lambda: False, "always": lambda: True, "cancelled": lambda: False,
           "contains": lambda seq, x: x in seq, "fromJSON": json.loads, "hashFiles": lambda *a: "",
           "format": lambda f, *a: f.format(*a), **ctx}
    ok = bool(eval(py, env))   # noqa: S307 — our own workflow file, in a test
    return ok if status else ok and env["success"]()


def _render_steps(phase: str, pick_ok: bool = True, light_newer: bool = False, image: bool = True,
                  local_video: str = "") -> list[str]:
    """The names (or uses) of the render job's steps that run for `phase` on a green run."""
    job = _weekly()["jobs"]["render"]
    steps, ran = NS(), []
    art = {"name": f"week-W", "run_id": "1", "artifact_id": "9",
           **({"light_name": "light-week-W", "light_run_id": "2"} if light_newer else {})}
    steps.art = NS(outputs=NS(**art), outcome="success")
    ctx = {"inputs": NS(phase=phase, week="W", test_run=False, final4k=False, chain=False, draft=False, image=image,
                            local_video=local_video),
           "github": NS(event_name="workflow_dispatch"), "needs": NS(image=NS(outputs=NS(ref="ghcr.io/x" if image else ""))),
           "steps": steps, "env": NS()}
    for s in job["steps"]:
        label = s.get("name") or s.get("uses", "").split("@")[0]
        if "if" in s and not _truth(str(s["if"]), ctx):
            if s.get("id"):
                setattr(steps, s["id"], NS(outcome="skipped", outputs=NS()))
            continue
        if s.get("id") and s["id"] != "art":
            setattr(steps, s["id"], NS(outcome="success" if (s["id"] != "pick" or pick_ok) else "failure", outputs=NS()))
        ran.append(label)
    return ran


def _uploads(phase: str, **kw) -> list[str]:
    job = _weekly()["jobs"]["render"]
    names = {s.get("name") or s.get("uses", "").split("@")[0]: s for s in job["steps"]}
    return [names[x]["with"]["name"] for x in _render_steps(phase, **kw)
            if names[x].get("uses", "").startswith("actions/upload-artifact") and "partial" not in names[x]["with"]["name"]]


def test_voicelisten_reads_the_small_files_and_uploads_only_them():
    ran = _render_steps("voicelisten")
    assert "Only the week's small files (voicelisten)" in ran
    assert "Download the week's artifact" not in ran
    assert "Cache the Whisper model" not in ran and "Restore stock clips and photos" not in ran
    assert _uploads("voicelisten") == ["${{ inputs.test_run && 'test-' || '' }}light-week-${{ inputs.week }}"]
    assert "The small files only (voicelisten, publish, announce)" in ran


def test_a_failed_pick_falls_back_to_the_whole_artifact():
    ran = _render_steps("voicelisten", pick_ok=False)
    assert "Download the week's artifact" in ran
    assert _uploads("voicelisten", pick_ok=False) == ["${{ inputs.test_run && 'test-' || '' }}light-week-${{ inputs.week }}"]


@pytest.mark.parametrize("phase", ["publish", "announce"])
def test_publish_and_announce_download_the_week_but_upload_only_its_small_files(phase):
    ran = _render_steps(phase)
    assert "Download the week's artifact" in ran and "Only the week's small files (voicelisten)" not in ran
    assert "Cache the Whisper model" not in ran and "Restore stock clips and photos" not in ran
    assert _uploads(phase) == ["${{ inputs.test_run && 'test-' || '' }}light-week-${{ inputs.week }}"]


def test_a_publish_of_the_macs_render_uploads_the_whole_week_and_no_light_files():
    """2026-12-11: the Mac's 4K final is fetched into output/ by the publish run itself. Uploaded only as light-week
    (text files), the later announce run read GitHub's older render (in the draft-first flow, the 1280x720 draft)
    and would have posted that to LinkedIn and Facebook."""
    ran = _render_steps("publish", local_video="final.mp4")
    assert "Fetch the Mac's render (publish with local_video)" in ran
    assert "Find the run that holds the week's artifact" not in ran
    assert _uploads("publish", local_video="final.mp4") == ["${{ inputs.test_run && 'test-' || '' }}week-${{ inputs.week }}"]
    assert "The small files only (voicelisten, publish, announce)" not in ran
    # GitHub's own publish (no local_video) is unchanged: the small files only
    assert _uploads("publish") == ["${{ inputs.test_run && 'test-' || '' }}light-week-${{ inputs.week }}"]
    assert "Fetch the Mac's render (publish with local_video)" not in _render_steps("publish")


@pytest.mark.parametrize("phase", [p for p in PHASES if p not in LIGHT])
def test_every_other_phase_runs_as_before(phase):
    ran = _render_steps(phase)
    assert "Download the week's artifact" in ran and "Cache the Whisper model" in ran
    assert "Only the week's small files (voicelisten)" not in ran
    ups = _uploads(phase)
    assert ups[0] == "${{ inputs.test_run && 'test-' || '' }}week-${{ inputs.week }}"
    assert not any("light-week" in u for u in ups)
    assert ("Restore stock clips and photos" in ran) == (phase in ("post", "import", "assemble"))


@pytest.mark.parametrize("phase", PHASES)
def test_a_newer_light_upload_is_laid_over_the_week_in_every_phase(phase):
    on = _render_steps(phase, light_newer=True)
    assert "The small files of a later light run, over it" in on
    assert "The small files of a later light run, over it" not in _render_steps(phase)
    # laid over before the reviewed script is applied and before the phase runs
    assert on.index("The small files of a later light run, over it") < on.index("Apply an edited script, if one was committed")


def test_the_light_files_go_where_the_week_artifact_goes():
    job = _weekly()["jobs"]["render"]
    by = {s.get("name"): s for s in job["steps"] if s.get("name")}
    over = by["The small files of a later light run, over it"]["with"]
    assert over["path"] == "output/" and over["name"] == "${{ steps.art.outputs.light_name }}"
    find = by["Find the run that holds the week's artifact"]["with"]["script"]
    # only a light upload newer than the week's artifact counts; a test run has its own
    assert "light-week-" in find and "new Date(light.updated_at) > new Date(live[0].updated_at)" in find
    assert "(name.startsWith('test-') ? 'test-' : '')" in find and "setOutput('artifact_id'" in find
    ups = [s for s in job["steps"] if s.get("uses", "").startswith("actions/upload-artifact")]
    light = next(s for s in ups if "light-week" in s["with"]["name"])
    week = next(s for s in ups if s["with"]["name"].endswith("}}week-${{ inputs.week }}"))
    assert light["with"]["retention-days"] == week["with"]["retention-days"] and light["with"]["overwrite"] is True
    assert light["with"]["path"] == "light-out/"


def test_the_quick_phases_keep_the_render_image_for_ffmpeg():
    """voicelisten joins and plays audio with ffmpeg, announce makes LinkedIn's lighter copy: the image holds it
    (setup 44 s; without it apt's mirror took 76 s to 9 min), so the image job is not skipped for them."""
    img = _weekly()["jobs"]["image"]["if"]
    for phase in LIGHT:
        assert _truth(img, {"github": NS(event_name="workflow_dispatch"), "inputs": NS(phase=phase, image=True)})
