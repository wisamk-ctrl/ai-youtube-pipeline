"""Voice-first route: voice pack, voice.yaml, assemble, and face-only shot plan."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from pipeline.config import load_settings
from pipeline.post.visuals import plan
from pipeline.video import voicefirst

SENT = "هاي جملة فيها خمس كلمات."          # 5 words


def directed(n_mid: int = 40) -> str:
    return ("[Face]\n" + " ".join([SENT] * 6) + "\n[Pause]\n" + SENT
            + "\n[Visual: stock robot]\n" + " ".join([SENT] * n_mid)
            + "\n[Face]\nكلام بالنص.\n[Corner: stock chip]\n" + " ".join([SENT] * n_mid)
            + "\n[Face]\n" + " ".join([SENT] * 6) + " مع السلامة.")


def test_pack_face_first_and_last_capped_on_sentences():
    cfg = load_settings()
    cfg["video"]["voicefirst"]["faces"] = "ends"
    chunks = voicefirst.pack(directed(), cfg)
    assert chunks[0]["role"] == "face" and chunks[-1]["role"] == "face"
    assert [c["role"] for c in chunks].count("face") == 2          # the middle [Face] is voice
    cap = cfg["visuals"]["face_keep_seconds"] * cfg["scripting"]["words_per_minute"] / 60
    for c in (chunks[0], chunks[-1]):
        assert voicefirst._words(c["text"]) <= cap and c["text"].rstrip().endswith(".")
    assert chunks[0]["text"].startswith("هاي") and chunks[-1]["text"].endswith("مع السلامة.")
    # Every spoken word is in exactly one chunk, in order.
    joined = " ".join(c["text"] for c in chunks)
    assert voicefirst._words(joined) == 6 * 5 + 5 + 80 * 5 + 2 + 6 * 5 + 2
    assert [c["id"] for c in chunks] == [f"{n:02d}-{c['role']}" for n, c in enumerate(chunks, 1)]


def test_pack_can_show_the_presenter_at_every_face_stretch():
    cfg = load_settings()
    cfg["video"]["voicefirst"]["faces"] = "all"
    chunks = voicefirst.pack(directed(), cfg)
    assert [c["role"] for c in chunks].count("face") == 3          # opening, the middle one, sign-off
    assert all(voicefirst._words(c["text"]) <= cfg["video"]["voicefirst"]["face_words_max"] or c["text"].count(".") == 1
               for c in chunks if c["role"] == "face")
    assert voicefirst._words(" ".join(c["text"] for c in chunks)) == 6 * 5 + 5 + 80 * 5 + 2 + 6 * 5 + 2


def test_pack_voice_chunks_fit_the_limit_and_keep_breaks():
    cfg = load_settings()
    cfg["video"]["voicefirst"]["max_chars"] = 600
    chunks = voicefirst.pack(directed(200), cfg)
    voice = [c for c in chunks if c["role"] == "voice"]
    assert len(voice) > 2 and all(len(c["text"]) <= 600 for c in voice)
    assert any('<break time="0.8s"/>' in c["text"] for c in chunks)
    assert not any("[" in c["text"] for c in chunks)


def test_undirected_script_has_no_pack(tmp_path):
    assert voicefirst.pack("كلام بدون علامات.", load_settings()) == []
    assert voicefirst.write_voice_pack("كلام بدون علامات.", load_settings(), tmp_path) is None


def test_voice_yaml_must_match_the_pack(tmp_path):
    chunks = [{"id": "01-face", "role": "face", "text": "a"}, {"id": "02-voice", "role": "voice", "text": "b"}]
    p = tmp_path / "voice.yaml"
    p.write_text("01-face: {audio: https://r/a.mp3, video: https://f/a.mp4, duration: 2.5}\n02-voice: https://r/b.mp3\n")
    got = voicefirst.load_voice(p, chunks)
    assert [e["id"] for e in got] == ["01-face", "02-voice"] and got[0]["duration"] == 2.5 and got[1]["video"] == ""
    p.write_text("01-face: {audio: https://r/a.mp3, video: https://f/a.mp4}\n03-voice: https://r/b.mp3\n")
    with pytest.raises(ValueError, match="does not match"):
        voicefirst.load_voice(p, chunks)
    p.write_text("01-face: https://r/a.mp3\n02-voice: https://r/b.mp3\n")
    got = voicefirst.load_voice(p, chunks)          # no face video: the chunk is narration only
    assert (got[0]["id"], got[0]["role"], got[0]["video"]) == ("01-face", "voice", "")
    p.write_text("01-face: {audio: https://r/a.mp3, video: face.mp4}\n02-voice: https://r/b.mp3\n")
    with pytest.raises(ValueError, match="video"):
        voicefirst.load_voice(p, chunks)


def test_face_only_spans_are_the_only_faces():
    script = directed()
    shots = plan(script, 120.0, corner=False, face_mode="minimal", face_keep=8.0, face_only=[(0.0, 7.0), (110.0, 118.0)])
    faces = [(s.start, s.end) for s in shots if s.mode == "face"]
    assert faces == [(0.0, 7.0), (110.0, 118.0)]
    assert shots[0].start == 0.0 and shots[-1].end == 120.0
    assert all(abs(a.end - b.start) < 1e-6 for a, b in zip(shots, shots[1:]))


def _media(path, src: str, seconds: float, video: bool = False):
    args = ["ffmpeg", "-y", "-loglevel", "error"]
    if video:
        args += ["-f", "lavfi", "-i", f"testsrc=size=320x180:rate=30:duration={seconds}"]
    args += ["-f", "lavfi", "-i", f"{src}:duration={seconds}"]
    args += (["-shortest", "-c:v", "libx264", "-c:a", "aac"] if video else []) + [str(path)]
    subprocess.run(args, check=True)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_assemble_places_faces_on_the_narration(tmp_path, monkeypatch):
    media = tmp_path / "media"
    media.mkdir()
    _media(media / "a.wav", "sine=frequency=300", 2.0)
    _media(media / "b.wav", "sine=frequency=500", 3.0)
    _media(media / "c.wav", "sine=frequency=700", 1.5)
    _media(media / "fa.mp4", "sine=frequency=300", 2.0, video=True)
    _media(media / "fc.mp4", "sine=frequency=700", 1.5, video=True)
    files = {"https://r/a": "a.wav", "https://r/b": "b.wav", "https://r/c": "c.wav",
             "https://f/a": "fa.mp4", "https://f/c": "fc.mp4"}

    def fake_download(url, dest):
        shutil.copy(media / files[url], dest)
        return dest
    monkeypatch.setattr(voicefirst, "download", fake_download)
    cfg = load_settings()
    cfg["visuals"].update(width=320, height=180)
    out = tmp_path / "week"
    out.mkdir()
    entries = [{"id": "01-face", "role": "face", "audio": "https://r/a", "video": "https://f/a", "duration": None},
               {"id": "02-voice", "role": "voice", "audio": "https://r/b", "video": "", "duration": None},
               {"id": "03-face", "role": "face", "audio": "https://r/c", "video": "https://f/c", "duration": None}]
    dest = voicefirst.assemble(entries, cfg, out)
    gap = cfg["video"]["voicefirst"]["gap_seconds"]
    total = 2.0 + 3.0 + 1.5 + 2 * gap
    assert abs(voicefirst._duration(out / "narration.wav") - total) < 0.05
    assert abs(voicefirst._duration(dest) - total) < 0.1
    streams = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(dest)],
                             capture_output=True, text=True).stdout.split()
    assert "video" in streams and "audio" in streams
    spans = json.loads((out / "face_spans.json").read_text())
    assert [s["id"] for s in spans] == ["01-face", "03-face"]
    assert spans[0]["start"] == 0.0 and abs(spans[0]["end"] - 2.0) < 0.02
    assert abs(spans[1]["start"] - (5.0 + 2 * gap)) < 0.02
    assert voicefirst.face_spans(out) == [(s["start"], s["end"]) for s in spans]
    # where one chunk ends and the next begins: the x10 review listens to these joins (2026-12-16)
    joins = json.loads((out / "voice_joins.json").read_text())
    assert [j["after"] for j in joins] == ["01-face", "02-voice"]
    assert abs(joins[0]["at"] - 2.0) < 0.05 and abs(joins[1]["at"] - (5.0 + gap)) < 0.05

    def mean_luma(t):   # testsrc is bright; the backdrop is dark
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(t), "-i", str(dest), "-frames:v", "1",
                              "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
        return sum(raw) / len(raw)
    assert mean_luma(1.0) > 60 and mean_luma(3.5) < 30 and mean_luma(spans[1]["start"] + 0.7) > 60
    (out / "talking_head.source.txt").write_text("manual import\n")
    assert voicefirst.face_spans(out) is None


def test_own_voice_narration_with_optional_selfies(tmp_path, monkeypatch):
    from pipeline.video import manual, voicefirst
    monkeypatch.setattr(manual, "resolve", lambda ref, api_key=None: ref.replace("share", "direct"))
    p = tmp_path / "voice.yaml"
    p.write_text("narration: https://x/share/read.m4a\nclose: https://x/share/bye.mp4\n", encoding="utf-8")
    e = voicefirst.load_voice(p, [])
    assert [x["id"] for x in e] == ["narration", "close"]
    assert e[0]["role"] == "voice" and e[1]["role"] == "face" and e[1]["video"] == "https://x/direct/bye.mp4"
    p.write_text("open: https://x/a.mp4\n", encoding="utf-8")
    import pytest
    with pytest.raises(ValueError):
        voicefirst.load_voice(p, [])


def test_generated_speech_tempo_is_per_language_and_spares_the_own_read():
    import inspect
    src = inspect.getsource(voicefirst.placing) + inspect.getsource(voicefirst.assemble) + inspect.getsource(voicefirst._picture_from_parts)
    assert 'tempo_{cfg.get(\'language\', \'ar\')}' in src and 'e.get("clean") or tempo == 1.0' in src
    assert "setpts=PTS/{tempo:.3f}" in src          # a face clip slows with its audio, so the lips still match


def test_openers_mode_keeps_a_face_at_each_story_start():
    """Founder 2026-11-21: "more of me" — a face at every story start: in voice-first each [Face] chunk is shown whole."""
    voice_first = plan(directed(), 120.0, corner=False, face_mode="openers", face_keep=8.0,
                       face_only=[(0.0, 7.0), (40.0, 52.0), (110.0, 118.0)])
    assert [(s.start, s.end) for s in voice_first if s.mode == "face"] == [(0.0, 7.0), (40.0, 52.0), (110.0, 118.0)]
    assert all(abs(a.end - b.start) < 1e-6 for a, b in zip(voice_first, voice_first[1:]))


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_a_lead_in_holds_the_twin_before_the_first_word_and_a_lead_out_holds_the_end(tmp_path, monkeypatch):
    """Founder 2026-11-25: the trailer's start felt abrupt (the first word on frame one) and the end too quick
    (the end card 0.6 s after 'Subscribe'). lead_in holds the twin's first frame with the music before he
    speaks; lead_out leaves a beat after the last word."""
    media = tmp_path / "media"
    media.mkdir()
    _media(media / "a.wav", "sine=frequency=300", 2.0)
    _media(media / "b.wav", "sine=frequency=500", 3.0)
    _media(media / "fa.mp4", "sine=frequency=300", 2.0, video=True)
    files = {"https://r/a": "a.wav", "https://r/b": "b.wav", "https://f/a": "fa.mp4"}

    def fake_download(url, dest):
        shutil.copy(media / files[url], dest)
        return dest
    monkeypatch.setattr(voicefirst, "download", fake_download)
    cfg = load_settings()
    cfg["visuals"].update(width=320, height=180)
    cfg["video"]["voicefirst"].update(lead_in=1.0, lead_out=0.8, tempo_en=1.0, tempo=1.0)
    out = tmp_path / "week"
    out.mkdir()
    entries = [{"id": "01-face", "role": "face", "audio": "https://r/a", "video": "https://f/a", "duration": None},
               {"id": "02-voice", "role": "voice", "audio": "https://r/b", "video": "", "duration": None}]
    dest = voicefirst.assemble(entries, cfg, out)
    gap = cfg["video"]["voicefirst"]["gap_seconds"]
    total = 1.0 + 2.0 + gap + 3.0 + 0.8
    assert abs(voicefirst._duration(out / "narration.wav") - total) < 0.05
    assert abs(voicefirst._duration(dest) - total) < 0.1
    spans = json.loads((out / "face_spans.json").read_text())
    assert spans[0]["start"] == 0.0 and abs(spans[0]["end"] - 3.0) < 0.02     # the twin is on screen from frame one
    vol = subprocess.run(["ffmpeg", "-t", "0.9", "-i", str(out / "narration.wav"), "-af", "volumedetect", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    assert "max_volume: -91" in vol or "max_volume: -inf" in vol               # silent until he speaks


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_an_opening_shot_plays_in_the_lead_in_and_the_face_follows(tmp_path, monkeypatch):
    """Founder 2026-12-13: a silent cinematic shot of the presenter (open_clip) plays before the first word; the
    lead-in is at least open_seconds long, the face span still starts at 0 (nothing is laid over the shot), and
    the face clip plays from its own first frame when the shot ends."""
    media = tmp_path / "media"
    media.mkdir()
    _media(media / "a.wav", "sine=frequency=300", 2.0)
    _media(media / "fa.mp4", "sine=frequency=300", 2.0, video=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=red:s=640x360:r=24:d=5",
                    "-c:v", "libx264", str(media / "open.mp4")], check=True)
    files = {"https://r/a": "a.wav", "https://f/a": "fa.mp4", "https://o/open": "open.mp4"}

    def fake_download(url, dest):
        shutil.copy(media / files[url], dest)
        return dest
    monkeypatch.setattr(voicefirst, "download", fake_download)
    cfg = load_settings()
    cfg["visuals"].update(width=320, height=180)
    cfg["video"]["voicefirst"].update(lead_in=0, lead_out=0, tempo_en=1.0, tempo=1.0,
                                      open_clip="https://o/open", open_seconds=1.5)
    out = tmp_path / "week"
    out.mkdir()
    entries = [{"id": "01-face", "role": "face", "audio": "https://r/a", "video": "https://f/a", "duration": None}]
    dest = voicefirst.assemble(entries, cfg, out)
    assert abs(voicefirst._duration(out / "narration.wav") - 3.5) < 0.05          # 1.5 s shot + 2 s of speech
    assert abs(voicefirst._duration(dest) - 3.5) < 0.1
    spans = json.loads((out / "face_spans.json").read_text())
    assert spans[0]["start"] == 0.0

    def pixel(t):
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(t), "-i", str(dest), "-frames:v", "1",
                              "-vf", "crop=8:8:4:4,scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             capture_output=True, check=True).stdout
        return tuple(raw[:3])
    r, g, b = pixel(0.7)
    assert r > 200 and g < 60 and b < 60                                          # the red opening shot
    assert pixel(2.5) != (r, g, b)                                                # then the face clip (testsrc)


def test_a_week_can_hold_a_longer_face_passage(tmp_path, monkeypatch):
    """Founder 2026-12-15: his personal view on camera, about 60 words; the channel's 32 cut it at 11 s."""
    import run_pipeline as rp
    week = tmp_path / "reviewed" / "2026-s9e01-x"
    week.mkdir(parents=True)
    (week / "speech.yaml").write_text("face_words_max: 80\n", encoding="utf-8")
    monkeypatch.setattr(rp, "ROOT", tmp_path)
    cfg = {"video": {"voicefirst": {"face_words_max": 32}}}
    rp._face_words_from_style(cfg, tmp_path / "output" / "2026-s9e01-x")
    assert cfg["video"]["voicefirst"]["face_words_max"] == 80
    style = {"face_words_max": 80}
    rp._timing_from_style(cfg, style)
    assert "face_words_max" not in style            # never sent to the voice as a delivery setting


def test_chunks_are_levelled_to_their_median_and_never_into_clipping():
    """2026-12-17: the x10 review heard the voice jump 4 to 5 dB where two chunks met (s2e06)."""
    from pipeline.video.voicefirst import level_gains
    # three chunks at -20, one 5 dB quieter, one 0.5 dB off (left alone), one not measured
    got = level_gains([(-20.0, -6.0), (-25.0, -9.0), (-20.0, -5.0), (-20.5, -6.0), None, (-20.0, -4.0)])
    assert got == [0.0, 5.0, 0.0, 0.0, 0.0, 0.0]
    assert level_gains([(-30.0, -3.0), (-20.0, -5.0), (-20.0, -5.0)])[0] == 1.5     # held under -1.5 dBTP
    assert level_gains([(-40.0, -30.0), (-20.0, -5.0), (-20.0, -5.0)])[0] == 8.0    # never more than 8 dB
    assert level_gains([(-20.0, -5.0)]) == [0.0] and level_gains([]) == []


def test_levelling_measures_real_audio(tmp_path):
    import shutil
    import subprocess
    import pytest
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg not installed")
    from pipeline.video.voicefirst import _loudness, level_gains
    paths = []
    for n, vol in enumerate((0.5, 0.5, 0.25)):       # the third is 6 dB quieter
        p = tmp_path / f"{n}.wav"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency=300:duration=4",
                        "-af", f"volume={vol}", str(p)], check=True)
        paths.append(p)
    gains = level_gains([_loudness(p) for p in paths])
    assert gains[0] == 0.0 and gains[1] == 0.0 and 5.5 <= gains[2] <= 6.5


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_a_dead_audio_link_takes_the_same_line_from_the_last_render(tmp_path, monkeypatch):
    """S2 ep 2 4K, 2026-12-25: HeyGen's link had expired. The take the founder heard is cut from narration.wav, at its
    tempo once; a line that changed, or whose length does not fit, still stops the render."""
    import requests
    media = tmp_path / "media"
    media.mkdir()
    for name, hz, secs in (("a", 300, 2.0), ("b", 500, 3.0), ("c", 700, 1.5)):
        _media(media / f"{name}.wav", f"sine=frequency={hz}", secs)
    dead = set()

    def fake_download(url, dest):
        if url in dead:
            r = requests.Response()
            r.status_code = 403
            raise requests.HTTPError("403", response=r)
        shutil.copy(media / f"{url[-1]}.wav", dest)
        return dest
    monkeypatch.setattr(voicefirst, "download", fake_download)
    cfg = load_settings()
    cfg["visuals"].update(width=320, height=180)
    cfg["video"]["voicefirst"].update(tempo=1.1, lead_in=0.5)
    cfg["video"]["voicefirst"].pop(f"tempo_{cfg.get('language', 'ar')}", None)
    out = tmp_path / "week"
    out.mkdir()

    def entries():
        return [{"id": f"0{n}-voice", "role": "voice", "audio": f"https://r/{x}", "video": "", "duration": d}
                for n, (x, d) in enumerate((("a", 2.0), ("b", 3.0), ("c", 1.5)), 1)]

    def pcm():
        return subprocess.run(["ffmpeg", "-v", "error", "-i", str(out / "narration.wav"), "-ac", "1", "-ar", "8000", "-f",
                               "s16le", "-"], capture_output=True, check=True).stdout
    voicefirst.assemble(entries(), cfg, out)
    first, joins = pcm(), (out / "voice_joins.json").read_text()
    dead.update({"https://r/a", "https://r/b"})
    for _ in range(2):                                  # and again: the next render finds it the same way
        voicefirst.assemble(entries(), cfg, out)
        again = pcm()
        assert abs(len(again) - len(first)) <= 160
        old = [json.loads(joins)[k]["at"] for k in (0, 1)]
        assert all(abs(j["at"] - x) < 0.01 for j, x in zip(json.loads((out / "voice_joins.json").read_text()), old))
    changed = entries()
    changed[1]["audio"] = "https://r/other-b"
    dead.add("https://r/other-b")
    with pytest.raises(requests.HTTPError):
        voicefirst.assemble(changed, cfg, out)
    longer = entries()
    longer[1]["duration"] = 4.0
    with pytest.raises(requests.HTTPError):
        voicefirst.assemble(longer, cfg, out)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_a_face_clip_made_from_another_recording_stops_the_render(tmp_path, monkeypatch):
    """2026-12-31: a clip kept from an older take of the line put the lips ahead of the voice; the assembly now listens."""
    import subprocess

    def sound(name, seed):
        f = tmp_path / name
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"anoisesrc=d=2:c=pink:seed={seed}:r=48000", str(f)], check=True)
        return f
    one, two = sound("one.wav", 1), sound("two.wav", 2)
    clip = tmp_path / "clip.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=gray:s=320x180:r=25:d=2", "-i", str(one),
                    "-shortest", "-c:v", "libx264", "-c:a", "aac", str(clip)], check=True)
    assert voicefirst.lips_match(clip, one) > 0.9 and voicefirst.lips_match(clip, two) < 0.3
    silent = tmp_path / "silent.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-an", "-c:v", "copy", str(silent)], check=True)
    assert voicefirst.lips_match(silent, one) is None
    import shutil
    monkeypatch.setattr(voicefirst, "download", lambda url, dest: Path(shutil.copy(url, dest)))
    cfg = {"visuals": {"width": 320, "height": 180, "fps": 30}, "video": {"voicefirst": {"gap_seconds": 0.2}}}
    line = {"id": "01-face", "role": "face", "video": str(clip), "duration": 2.0}
    with pytest.raises(RuntimeError, match="another recording"):
        voicefirst.assemble([{**line, "audio": str(two)}], cfg, tmp_path / "bad")
    assert voicefirst.assemble([{**line, "audio": str(one)}], cfg, tmp_path / "good").exists()


def test_one_line_can_be_lifted_and_the_voice_is_not_bought_again():
    """Founder 2027-01-02: the goodbye was quieter than the line before it."""
    import run_pipeline
    from pipeline.video.voicefirst import lifted
    cfg, style = {"video": {}}, {"tag": "warm", "lift": {"15-face": 3}}
    run_pipeline._timing_from_style(cfg, style)
    assert style == {"tag": "warm"}          # the speech's key does not change, so nothing is voiced again
    vf = cfg["video"]["voicefirst"]
    assert lifted("15-face", vf).startswith("volume=3dB,alimiter=") and lifted("14-voice", vf) == ""
    assert lifted("15-face", {}) == ""


def test_a_laugh_in_a_pause_is_silenced_in_the_recordings_own_seconds():
    """Founder 2027-01-02: "I don't like the giggles ... so remove it" (the voice laughed before the goodbye)."""
    import run_pipeline
    from pipeline.video.voicefirst import hushed
    cfg, style = {"video": {}}, {"tag": "warm", "hush": {"15-face": [0.25, 0.88]}}
    run_pipeline._timing_from_style(cfg, style)
    assert style == {"tag": "warm"}
    vf = cfg["video"]["voicefirst"]
    assert hushed("15-face", vf, 1.0) == "volume=0:enable='between(t,0.250,0.880)',"
    assert "0.221,0.779" in hushed("15-face", vf, 1.13) and hushed("14-voice", vf, 1.13) == ""
