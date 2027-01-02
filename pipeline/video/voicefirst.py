"""
Voice-first render route: the narration is made as speech with the presenter's voice clone, and
the avatar is rendered only for the two face stretches (the opening and the sign-off), driven by
that same audio. About 33 credits for a 9-minute episode instead of 63, with better lip sync
(docs/STATUS_HISTORY.md, "Voice-first render").

HeyGen API credits are empty, so CI never calls HeyGen. The route runs in three steps:

1. Voice pack (CI): `write_voice_pack()` turns the directed script into
   output/<week>/voice_pack.json + voice_pack.md, an ordered list of chunks
   `{id, role: face|voice, text}`. The text is the speakable form with <break time="Xs"/> pauses.
   Face chunks are the words under the first [Face] marker (opening) and under the last one
   (sign-off), each capped to visuals.face_keep_seconds at the script's words per minute and
   ending on a sentence boundary. Everything else is in voice chunks of at most
   video.voicefirst.max_chars characters, split on sentences.
2. Speech and face videos (chat session, HeyGen connector): one `create_speech` call per chunk
   with the voice clone; for a face chunk also `create_video_from_avatar` with `audioUrl` = that
   speech's URL (Avatar IV, the look in settings). The links go into reviewed/<week>/voice.yaml:

       01-face:
         audio: https://resource2.heygen.ai/.../speech.mp3
         duration: 7.9                      # optional, as the speech tool reported it
         video: https://files2.heygen.ai/.../face.mp4
       02-voice:
         audio: https://resource2.heygen.ai/.../speech.mp3
       02-voice: https://...                # a voice chunk may also be just its audio URL

   The ids must be exactly the pack's ids; any other file is rejected.
3. Assemble (CI, phase `assemble`): `assemble()` downloads every chunk, joins the audio in order
   with a short gap into narration.wav, and builds talking_head.mp4 of the narration's length: a
   dark backdrop with each face video at its chunk's position (its audio is the chunk audio, so
   the lips line up), narration as the sound. face_spans.json says where the faces are; the shot
   plan shows the face there and nowhere else. Post-production then runs as usual.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import requests

from pipeline.script_format import (MARKER_RE, SENTENCE_END_RE, chunk_text, parse_shot, spoken_words,
                                    to_tts_text)
from pipeline.video.common import download

log = logging.getLogger(__name__)

_BREAK = re.compile(r'<break time="[\d.]+s"/>')


def _cfg(cfg: dict[str, Any]) -> dict[str, Any]:
    return cfg.get("video", {}).get("voicefirst", {})


def for_short(cfg: dict[str, Any]) -> dict[str, Any]:
    """The settings for a Short: its own, quicker speech tempo (tempo_short_<language>, else tempo_short) in place
    of the episode's. Founder 2026-11-23: viewers found the Shorts slow. The settings given are left untouched."""
    vf, lang = _cfg(cfg), cfg.get("language", "ar")
    fast = vf.get(f"tempo_short_{lang}", vf.get("tempo_short"))
    if not fast:
        return cfg
    key = f"tempo_{lang}" if f"tempo_{lang}" in vf else "tempo"
    return {**cfg, "video": {**cfg["video"], "voicefirst": {**vf, key: fast, "pace_ends": float(vf.get("pace_short_ends", 1.0) or 1.0)}}}


def pace_plan(pauses: list[tuple[float, float]], duration: float, tempo: float, ends: float) -> list[tuple[float, float, float]]:
    """(start, end, tempo) stretches of one read: the opening line and the closing line at tempo x `ends`, the middle
    at `tempo`. Founder 2026-11-24: one quick pace all the way through was tiring; a Short slows where it matters.
    The lines are found by the pauses heard in the read (the first one 1.2 to 8 s in, the last one 1.2 to 9 s before
    the end); a read too short or with no clear pause keeps one pace."""
    whole = [(0.0, duration, tempo)]
    if not ends or ends == 1.0 or duration < 12:
        return whole
    mids = [(a + b) / 2 for a, b in pauses]
    first = next((m for m in mids if 1.2 <= m <= 8.0), None)
    last = next((m for m in reversed(mids) if duration - 9.0 <= m <= duration - 1.2), None)
    if last is not None and first is not None and last - first < 3.0:
        last = None
    cuts = [0.0] + [m for m in (first, last) if m is not None] + [duration]
    if len(cuts) == 2:
        return whole
    slow = round(tempo * ends, 3)
    speeds = [slow if first is not None else tempo] + ([tempo] if len(cuts) == 4 else []) + [slow if last is not None else tempo]
    return [(a, b, x) for a, b, x in zip(cuts, cuts[1:], speeds)]


def warp(t: float, plan: list[tuple[float, float, float]]) -> float:
    """Where a time in the read lands once each stretch of `plan` plays at its own tempo."""
    out = 0.0
    for a, b, x in plan:
        if t <= a:
            break
        out += (min(t, b) - a) / x
    return out


def _pauses(wav: Path) -> list[tuple[float, float]]:
    """The pauses in a read (0.28 s or longer, under -35 dB), from ffmpeg's silencedetect; [] when it cannot say."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(wav), "-af", "silencedetect=noise=-35dB:d=0.28",
                        "-f", "null", "-"], capture_output=True, text=True)
    if r.returncode != 0:
        return []
    a = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    b = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return list(zip(a, b))


def _words(text: str) -> int:
    return len(spoken_words(_BREAK.sub(" ", text)))


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in SENTENCE_END_RE.split(text.replace("\n", " ")) if _words(s)]


def pack(script: str, cfg: dict[str, Any]) -> list[dict[str, str]]:
    """The directed script as ordered speech chunks; [] when it has no shot markers."""
    marks = [(m, parse_shot(m.group("body"))) for m in MARKER_RE.finditer(script)]
    marks = [(m, p) for m, p in marks if p]
    if not marks:
        return []
    pause = float(cfg["video"].get("pause_seconds", 0.8))
    bounds = [m.start() for m, _ in marks[1:]] + [len(script)]
    parts = [("visual", script[:marks[0][0].start()])] + [(p[0], script[m.end():b]) for (m, p), b in zip(marks, bounds)]
    segs = [(mode, _sentences(to_tts_text(raw, "ssml", pause))) for mode, raw in parts]
    sents = [(n, s) for n, (_, ss) in enumerate(segs) for s in ss]      # (segment, sentence), in order
    faces = [n for n, (mode, ss) in enumerate(segs) if mode == "face" and ss]
    cap = float(cfg.get("visuals", {}).get("face_keep_seconds", 8)) * cfg["scripting"]["words_per_minute"] / 60

    def take(idx: list[int]) -> set[int]:
        """Sentences from the front of `idx` while they fit the cap (always at least one)."""
        got, words = set(), 0
        for i in idx:
            w = _words(sents[i][1])
            if got and words + w > cap:
                break
            got.add(i)
            words += w
        return got

    face: set[int] = set()
    if faces and str(_cfg(cfg).get("faces", "ends")) == "all":
        # Founder 2026-11-16: the presenter also appears at each story change. Every [Face] stretch is a
        # face chunk, whole, up to face_words_max words (the script keeps each one to a sentence or two).
        cap = float(_cfg(cfg).get("face_words_max", 32))
        for n in faces:
            idx = [i for i, (m, _) in enumerate(sents) if m == n]
            face |= take(list(reversed(idx)) if n == faces[-1] and n != faces[0] else idx)
    elif faces:
        face |= take([i for i, (n, _) in enumerate(sents) if n == faces[0]])
        if faces[-1] != faces[0]:
            face |= take([i for i, (n, _) in reversed(list(enumerate(sents))) if n == faces[-1]])
    groups: list[tuple[str, list[str]]] = []
    for i, (_, s) in enumerate(sents):
        role = "face" if i in face else "voice"
        if groups and groups[-1][0] == role:
            groups[-1][1].append(s)
        else:
            groups.append((role, [s]))
    limit = int(_cfg(cfg).get("max_chars", 4500))
    chunks: list[dict[str, str]] = []
    for role, ss in groups:
        for text in chunk_text(" ".join(ss), limit) if role == "voice" else [" ".join(ss)]:
            chunks.append({"id": f"{len(chunks) + 1:02d}-{role}", "role": role, "text": text})
    return chunks


def pack_md(chunks: list[dict[str, str]], cfg: dict[str, Any], week: str) -> str:
    h = cfg["video"]["heygen"]
    wpm = cfg["scripting"]["words_per_minute"]
    mins = {r: sum(_words(c["text"]) for c in chunks if c["role"] == r) / wpm for r in ("face", "voice")}
    credits = sum(max(1.0, _words(c["text"]) / wpm * 3) for c in chunks) + mins["face"] * 21
    lines = [
        f"# Voice-first pack · {week}",
        "",
        f"{len(chunks)} chunks · about {mins['face'] + mins['voice']:.1f} min of speech, {mins['face'] * 60:.0f} s of face"
        f" · ≈ {credits:.0f} credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).",
        "",
        f"1. Every chunk: `create_speech` with voice `{h.get('voice_id')}`, the text exactly as below (keep the break tags).",
        f"2. Face chunks also: `create_video_from_avatar` with look `{h.get('avatar_id')}` ({h.get('look_name', '')}),"
        " `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.",
        f"3. Commit `reviewed/{week}/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's",
        "   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.",
        "",
    ]
    for c in chunks:
        lines += [f"## {c['id']} ({c['role']}, {len(c['text'])} chars)", "", "```", c["text"], "```", ""]
    return "\n".join(lines)


def write_voice_pack(script: str, cfg: dict[str, Any], out_dir: Path) -> Path | None:
    chunks = pack(script, cfg)
    if not chunks:
        log.info("Voice pack: the script has no shot markers yet; written once it is directed")
        return None
    (out_dir / "voice_pack.json").write_text(json.dumps({"week": out_dir.name, "chunks": chunks}, ensure_ascii=False,
                                                        indent=2), encoding="utf-8")
    p = out_dir / "voice_pack.md"
    p.write_text(pack_md(chunks, cfg, out_dir.name), encoding="utf-8")
    log.info("Voice pack → %s (%d chunks)", p, len(chunks))
    return p


def own_voice(data: dict[str, Any]) -> list[dict[str, Any]]:
    """The founder's own recording (founder decision 2026-11-08): `narration:` the audio of the read
    (one link, or a list read in order); `pickups:` further files with sentences read again, which
    replace the same sentences of the main read; optional `open:` / `close:` selfie videos of the
    opening and the sign-off, whose own sound is used, so the lips always match. Without them the
    episode has no face at all. `cut:` / `keep:` spans (first file's time) force or forbid a cut;
    `guided: false` goes back to the edit that does not follow the script. Drive and Dropbox share
    links work (they are converted to direct downloads)."""
    from pipeline.video.manual import resolve

    def links(v) -> list[str]:
        return [resolve(str(x).strip()) for x in (v if isinstance(v, list) else [v]) if str(x or "").strip()]
    out = []
    for key, role in (("open", "face"), ("narration", "voice"), ("close", "face")):
        urls = links(data.get(key))
        if not urls:
            if key == "narration":
                raise ValueError("voice.yaml: `narration:` needs the link to your recording")
            continue
        voice = role == "voice"
        out.append({"id": key, "role": role, "text": "", "audio": urls[0], "video": "" if voice else urls[0],
                    "duration": None, "clean": voice,
                    "more": urls[1:] + links(data.get("pickups")) if voice else [],
                    "guided": bool(data.get("guided", True)),
                    "cut_repeats": [str(x) for x in data.get("cut_repeats") or []] if voice else [],
                    "cut": [str(x) for x in data.get("cut") or []] if voice else [],
                    "keep": [str(x) for x in data.get("keep") or []] if voice else []})
    return out


def _words_of(raw: Any, where: str) -> list[tuple[float, float, str]] | None:
    """A chunk's word timings from voice.yaml (HeyGen speech with `with_timestamps`): a list of
    {word, start, end} or [start, end, word], seconds into that chunk's audio."""
    if raw in (None, ""):
        return None
    out = []
    try:
        for w in raw:
            if isinstance(w, dict):
                out.append((float(w["start"]), float(w["end"]), str(w.get("word", w.get("text", "")))))
            else:
                a, b, word = w
                out.append((float(a), float(b), str(word)))
    except (TypeError, ValueError, KeyError) as exc:
        raise ValueError(f"{where}: `words` must list {{word, start, end}} or [start, end, word] ({exc})") from None
    return out


def chunk_words(e: dict[str, Any], offset: float, tempo: float, plan: list[tuple[float, float, float]] | None = None):
    """The chunk's words (voice.yaml `words`) on the narration's timeline, or None when it has none. With a pace
    `plan` (pace_plan) each word lands where its stretch's tempo puts it."""
    if not e.get("words"):
        return None
    from pipeline.post.subtitles import Word
    at = (lambda x: warp(x, plan)) if plan else (lambda x: x / tempo)
    return [Word(round(offset + at(a), 3), round(offset + at(b), 3), w) for a, b, w in e["words"]]


def load_voice(path: Path, chunks: list[dict[str, str]]) -> list[dict[str, Any]]:
    """reviewed/<week>/voice.yaml checked against the pack: one entry per chunk, in pack order —
    or, with a `narration:` key, the founder's own recording (`own_voice`)."""
    import yaml
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: expected a mapping of chunk id → audio/video links")
    if "narration" in data:
        return own_voice(data)
    data = {str(k): v for k, v in data.items()}
    ids = [c["id"] for c in chunks]
    missing, extra = [i for i in ids if i not in data], [i for i in data if i not in ids]
    if missing or extra:
        raise ValueError(f"{path.name} does not match the voice pack: missing {missing or 'none'}, "
                         f"not in the pack {extra or 'none'}")
    out = []
    for c in chunks:
        e = data[c["id"]]
        e = {"audio": e} if isinstance(e, str) else dict(e or {})
        if not str(e.get("audio") or "").startswith(("http://", "https://")):
            raise ValueError(f"{path.name}: chunk {c['id']} needs an http(s) `audio` link")
        video = str(e.get("video") or "")
        if video and not video.startswith(("http://", "https://")):
            raise ValueError(f"{path.name}: chunk {c['id']}: `video` must be an http(s) link")
        if c["role"] == "face" and not video:   # narration only: the chunk keeps its id and is voice, no face shown
            c = {**c, "role": "voice"}
        words = _words_of(e.get("words"), f"{path.name}: chunk {c['id']}")
        out.append({**c, **({"top": float(e["top"])} if e.get("top") is not None else {}),
                    **({"words": words} if words else {}),
                    "audio": str(e["audio"]), "video": video if c["role"] == "face" else "",
                    "duration": float(e["duration"]) if e.get("duration") else None})
    return out


def _run(*args: str) -> None:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {r.stderr[-1500:]}")


def _size(path: Path) -> tuple[int, int]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "csv=p=0:s=x", str(path)], capture_output=True, text=True, check=True).stdout
    w, h = out.strip().split("x")[:2]
    return int(w), int(h)


def _duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def _own_read(e: dict[str, Any], wav: Path, work: Path, cfg: dict[str, Any], out_dir: Path,
              spoken: str | None) -> tuple[Path, list | None]:
    """The founder's read, cleaned. With the script: edited by following it (words returned at
    their new times). Without it, or with `guided: false`: retakes, repeats and given spans only."""
    from pipeline.video import ownvoice
    dest = work / f"{e['id']}.clean.wav"
    if spoken and e.get("guided", True):
        srcs = [work / f"{e['id']}.audio"] + [download(u, work / f"{e['id']}.{n}.audio")
                                               for n, u in enumerate(e.get("more") or [], 1)]
        wav, report, words = ownvoice.clean_guided(srcs, dest, spoken, cfg, e.get("cut"), e.get("keep"),
                                                   cache=out_dir / "heard.json")
    else:
        if e.get("more"):
            raise ValueError("voice.yaml: several files or `pickups:` need the script-guided edit (guided: true)")
        wav, report = ownvoice.clean(wav, dest, cfg, e.get("cut_repeats"), e.get("cut"))
        words = None
    (out_dir / "ownvoice.md").write_text(report, encoding="utf-8")
    return wav, words


def voice_check(entries: list[dict[str, Any]], cfg: dict[str, Any], out_dir: Path, spoken: str) -> Path:
    """The cleaned read alone, as voice_check.mp3 + ownvoice.md: a few minutes instead of the full
    edit, so the founder hears the cuts before any video is made."""
    work = out_dir / "assemble"
    work.mkdir(parents=True, exist_ok=True)
    e = next((x for x in entries if x.get("clean")), None)
    if e is None:
        raise ValueError("voice check is for the own-voice route (voice.yaml with `narration:`)")
    src = download(e["audio"], work / f"{e['id']}.audio")
    wav = work / f"{e['id']}.wav"
    _run("-i", str(src), "-vn", "-ar", "48000", "-ac", "2", str(wav))
    wav, _ = _own_read(e, wav, work, cfg, out_dir, spoken)
    try:    # the recogniser's words per recording, published with the check: a wrong cut can be traced
        heard = json.loads((out_dir / "heard.json").read_text(encoding="utf-8"))["entries"]
        (out_dir / "voice_words.json").write_text(json.dumps(
            [v["words"] for k, v in heard.items() if k.endswith(":novad")], ensure_ascii=False), encoding="utf-8")
    except (OSError, ValueError, KeyError):
        pass
    dest = out_dir / "voice_check.mp3"
    _run("-i", str(wav), "-ac", "1", "-c:a", "libmp3lame", "-b:a", "96k", str(dest))
    shutil.rmtree(work, ignore_errors=True)
    log.info("Voice check → %s (%.0f s)", dest, _duration(dest))
    return dest


LIPS_LATER_MAX = 0.2   # a longer hold would be a fault of its own, not a correction


def lips_later(e: dict[str, Any], cfg: dict[str, Any]) -> str:
    """The filter that plays a generated face clip a frame or two after its sound: HeyGen's lips run ahead of the voice
    (measured 2026-12-31; the founder chose the corrected side of a side-by-side). The clip's first frame is held, in
    the clip's own time, so a changed tempo changes the hold with it. "" for the founder's own footage, whose sound is
    the clip's own (own_voice `open`/`close`)."""
    if e.get("clean") or e.get("video") == e.get("audio"):
        return ""
    late = float(_cfg(cfg).get(f"lips_later_{cfg.get('language', 'ar')}", 0) or 0)
    return f"tpad=start_mode=clone:start_duration={min(late, LIPS_LATER_MAX):.3f}," if late > 0 else ""


def _picture_in_one(faces: list[tuple], tops: list[float], lates: list[str], narration: Path, dest: Path, out_dir: Path,
                    cfg: dict[str, Any], total: float, lead: float, tempo: float) -> None:
    """talking_head.mp4 as it was made until 2026-12-02: one encode that draws the backdrop for the whole length and
    lays every face over it. Kept for when the parts fail."""
    v, vf = cfg.get("visuals", {}), _cfg(cfg)
    if vf.get("open_clip"):
        log.warning("Opening shot left out: the single-encode talking head holds the face's first frame instead")
    w, h, fps = int(v.get("width", 1920)), int(v.get("height", 1080)), int(v.get("fps", 30))
    graph = f"color=c={vf.get('backdrop', '0x0B1220')}:s={w}x{h}:r={fps}:d={total:.3f}[v0];"
    extra: list[str] = []          # one looped backdrop image per upright face clip, after the narration input
    for k, (_, clip, a, b) in enumerate(faces, 1):
        cw, ch = _size(clip)
        if ch > cw and str(vf.get("upright_face", "side")) == "side":
            # An upright clip keeps its whole height (the hands and shoulders are what make it look natural)
            # on the far side of a branded frame; cropping it to the wide frame leaves a face and nothing else.
            from pipeline.post.packaging import opening_backdrop
            pw = int(round(cw * h / ch / 2) * 2)
            bg = opening_backdrop(out_dir, cfg, pw, w, h)
            idx = len(faces) + 1 + len(extra) // 4
            extra += ["-loop", "1", "-i", str(bg)]
            x = 0 if cfg.get("language", "ar") == "ar" else w - pw
            graph += (f"[{idx}:v]fps={fps},scale={w}:{h},setsar=1[bg{k}];"
                      f"[{k - 1}:v]{lates[k - 1]}setpts=PTS/{tempo:.3f},scale={pw}:{h},fps={fps},setsar=1[pf{k}];"
                      f"[bg{k}][pf{k}]overlay=x={x}:y=0:shortest=1,")
        else:
            # `top` says where the crop sits (0 = the top edge, 0.5 = the middle).
            graph += (f"[{k - 1}:v]{lates[k - 1]}setpts=PTS/{tempo:.3f},scale={w}:{h}:force_original_aspect_ratio=increase,"
                      f"crop={w}:{h}:(iw-{w})/2:(ih-{h})*{tops[k - 1]:.3f},fps={fps},setsar=1,")
        hold = f"tpad=start_mode=clone:start_duration={lead:.3f}," if lead and k == 1 and a == 0.0 else ""
        graph += (f"{hold}tpad=stop_mode=clone:stop_duration={b - a:.3f},trim=duration={b - a:.3f},"
                  f"setpts=PTS-STARTPTS+{a:.3f}/TB[f{k}];"
                  f"[v{k - 1}][f{k}]overlay=enable='between(t,{a:.3f},{b:.3f})':eof_action=pass[v{k}];")
    _run(*[x for f in faces for x in ("-i", str(f[1]))], "-i", str(narration), *extra, "-filter_complex",
         graph + f"[v{len(faces)}]format=yuv420p[v]", "-map", "[v]", "-map", f"{len(faces)}:a",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(fps), "-c:a", "aac", "-b:a", "192k",
         "-t", f"{total:.3f}", "-movflags", "+faststart", str(dest))


def open_clip(cfg: dict[str, Any], work: Path) -> Path | None:
    """The cinematic opening shot (`video.voicefirst.open_clip`: a repo path or a link), or None when there is none.
    It plays, silent under the music, in the lead-in before the first word; the opening face follows on its first
    frame (founder 2026-12-13: a 3 s shot of the presenter in the same room as the greeting)."""
    src = str(_cfg(cfg).get("open_clip") or "").strip()
    if not src:
        return None
    if src.startswith("http"):
        return download(src, work / "open_clip.mp4")
    path = Path(__file__).resolve().parents[2] / src
    if not path.exists():
        log.warning("Opening shot %s not found: the lead-in holds the face's first frame instead", src)
        return None
    return path


_X264 = ["-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-bf", "0", "-pix_fmt", "yuv420p"]


def _picture_from_parts(faces: list[tuple], tops: list[float], lates: list[str], narration: Path, dest: Path, work: Path,
                        out_dir: Path, cfg: dict[str, Any], total: float, lead: float, tempo: float) -> None:
    """talking_head.mp4 from parts joined without encoding: each face clip encoded for its own span, the backdrop
    encoded once as one second and listed as often as each gap needs (plus the gap's odd frames). The single encode
    drew 4K backdrop frames for the whole episode and passed each through one overlay per face: 290 s on GitHub's
    machine for W48-en, where the face is on screen for 61 s of 764. No B-frames, so the join is exact (edit.copyable)."""
    v, vf = cfg.get("visuals", {}), _cfg(cfg)
    w, h, fps = int(v.get("width", 1920)), int(v.get("height", 1080)), int(v.get("fps", 30))
    frames = round(total * fps)
    parts = work / "parts"
    parts.mkdir(parents=True, exist_ok=True)
    out = ["-r", str(fps), "-video_track_timescale", str(fps * 1000)]
    stills: dict[int, Path] = {}
    listing: list[Path] = []
    jobs: list = []

    def backdrop(n: int) -> None:
        """n frames of the backdrop onto the list."""
        whole, rest = divmod(n, fps)
        for count in [fps] * whole + ([rest] if rest else []):
            if count not in stills:
                stills[count] = parts / f"backdrop_{count}.mp4"
                jobs.append(lambda count=count: _run(
                    "-f", "lavfi", "-i", f"color=c={vf.get('backdrop', '0x0B1220')}:s={w}x{h}:r={fps}",
                    "-frames:v", str(count), *_X264, *out, str(stills[count])))
            listing.append(stills[count])

    at = 0
    opening = open_clip(cfg, work) if lead and faces and faces[0][2] == 0.0 else None
    if opening:   # the cinematic shot in place of the held first frame, cut to the lead-in's exact length
        lf = min(frames, round(lead * fps))
        seg = parts / "open.mp4"
        jobs.append(lambda seg=seg, lf=lf: _run(
            "-i", str(opening), "-filter_complex",
            f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},setsar=1,"
            f"tpad=stop_mode=clone:stop_duration={lf / fps + 1:.3f}[v]",
            "-map", "[v]", "-frames:v", str(lf), *_X264, *out, str(seg)))
        listing.append(seg)
        at = lf
    for k, (_, clip, a, b) in enumerate(faces):
        first, last = max(at, round(a * fps)), min(frames, round(b * fps))
        if last <= first:
            continue
        backdrop(first - at)
        n = last - first
        hold = (f"tpad=start_mode=clone:start_duration={lead:.3f},"
                if lead and k == 0 and a == 0.0 and not opening else "")
        pad = f"{hold}tpad=stop_mode=clone:stop_duration={n / fps + 1:.3f}[v]"      # held on its last frame to the span's end
        cw, ch = _size(clip)
        extra: list[str] = []
        if ch > cw and str(vf.get("upright_face", "side")) == "side":
            # An upright clip keeps its whole height (the hands and shoulders are what make it look natural)
            # on the far side of a branded frame; cropping it to the wide frame leaves a face and nothing else.
            from pipeline.post.packaging import opening_backdrop
            pw = int(round(cw * h / ch / 2) * 2)
            extra = ["-loop", "1", "-i", str(opening_backdrop(out_dir, cfg, pw, w, h))]
            x = 0 if cfg.get("language", "ar") == "ar" else w - pw
            graph = (f"[1:v]fps={fps},scale={w}:{h},setsar=1[bg];"
                     f"[0:v]{lates[k]}setpts=PTS/{tempo:.3f},scale={pw}:{h},fps={fps},setsar=1[pf];"
                     f"[bg][pf]overlay=x={x}:y=0:shortest=1,{pad}")
        else:
            # `top` says where the crop sits (0 = the top edge, 0.5 = the middle).
            graph = (f"[0:v]{lates[k]}setpts=PTS/{tempo:.3f},scale={w}:{h}:force_original_aspect_ratio=increase,"
                     f"crop={w}:{h}:(iw-{w})/2:(ih-{h})*{tops[k]:.3f},fps={fps},setsar=1,{pad}")
        seg = parts / f"face_{k:02d}.mp4"
        jobs.append(lambda clip=clip, extra=extra, graph=graph, n=n, seg=seg: _run(
            "-i", str(clip), *extra, "-filter_complex", graph, "-map", "[v]", "-frames:v", str(n), *_X264, *out, str(seg)))
        listing.append(seg)
        at = last
    backdrop(frames - at)
    from pipeline.post.jobs import run_all, workers
    run_all(jobs, workers(cfg))
    (parts / "list.txt").write_text("".join(f"file '{p.resolve()}'\n" for p in listing), encoding="utf-8")
    joined = work / "talking_head.parts.mp4"
    _run("-f", "concat", "-safe", "0", "-i", str(parts / "list.txt"), "-i", str(narration), "-map", "0:v", "-map", "1:a",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}", "-movflags", "+faststart", str(joined))
    got = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=nb_frames",
                          "-of", "csv=p=0", str(joined)], capture_output=True, text=True, check=True).stdout.strip().strip(",")
    if int(got) != frames:
        raise RuntimeError(f"the parts joined to {got} frames, expected {frames}")
    joined.replace(dest)


VOICE_RECIPE = 1   # raise when `assemble` changes how the same recordings and settings become the narration


def placing(cfg: dict[str, Any]) -> dict[str, float]:
    """The settings that place the voice on the narration's timeline."""
    vf = _cfg(cfg)
    # lead_in: seconds the opening face holds its first frame, with the music, before the first word; lead_out: a beat
    # after the last word (founder 2026-11-25: the trailer's first word on frame one felt abrupt). Both default 0.
    lead = max(0.0, float(vf.get("lead_in", 0) or 0))
    if vf.get("open_clip"):   # a cinematic opening shot plays in the lead-in (founder 2026-12-13): at least its length
        lead = max(lead, float(vf.get("open_seconds", 3.0) or 3.0))
    lead_out = max(0.0, float(vf.get("lead_out", 0) or 0))
    # Generated speech can be slowed (pitch kept); a face clip is slowed with its audio so the lips still match.
    tempo = float(vf.get(f"tempo_{cfg.get('language', 'ar')}", vf.get("tempo", 1.0)) or 1.0)
    tempo = tempo if 0.5 <= tempo <= 2.0 else 1.0
    ends = float(vf.get("pace_ends", 1.0) or 1.0)
    ends = ends if 0.7 <= ends <= 1.0 else 1.0
    return {"gap": float(vf.get("gap_seconds", 0.25)), "lead": lead, "lead_out": lead_out, "tempo": tempo, "ends": ends}


def voice_name(entries: list[dict[str, Any]], sources: list[Path], cfg: dict[str, Any]) -> str | None:
    """A name for the narration these recordings make: the same on every machine, another when a line is voiced
    again or a setting that places the voice changes. The kept transcript goes by it (subtitles.voice_name), because
    the talking head's own bytes differ between machines (2026-12-02). None for the founder's own read: its edit
    depends on more than is named here, so that file goes by its bytes."""
    if any(e.get("clean") for e in entries):
        return None
    h = hashlib.sha256(json.dumps({"recipe": VOICE_RECIPE, **placing(cfg)}, sort_keys=True).encode())
    for e, src in zip(entries, sources):
        h.update(f"|{e['role']}:".encode())
        with open(src, "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
    return h.hexdigest()[:32]


def _loudness(path: Path) -> tuple[float, float] | None:
    """(integrated loudness in LUFS, true peak in dBTP) of one chunk, pauses left out by the meter's own gate; None
    when ffmpeg cannot measure it (too short, silent)."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "loudnorm=print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr or "")
    try:
        got = json.loads(m.group(0)) if m else {}
        i, tp = float(got["input_i"]), float(got["input_tp"])
    except (KeyError, ValueError):
        return None
    return (i, tp) if i > -70 else None


def level_gains(measured: list[tuple[float, float] | None], most: float = 8.0, least: float = 1.0,
                ceiling: float = -1.5) -> list[float]:
    """The gain in dB that brings each chunk to the chunks' median loudness (founder 2026-12-17: the x10 review heard
    the voice jump 4 to 5 dB where two chunks met; the master's loudnorm evens the whole, not a jump inside it).
    A chunk within `least` dB is left alone, none moves more than `most`, and none is lifted past `ceiling` dBTP."""
    known = sorted(m[0] for m in measured if m)
    if len(known) < 2:
        return [0.0] * len(measured)
    target = known[len(known) // 2] if len(known) % 2 else (known[len(known) // 2 - 1] + known[len(known) // 2]) / 2
    out = []
    for m in measured:
        if not m:
            out.append(0.0)
            continue
        g = max(-most, min(most, target - m[0]))
        g = min(g, ceiling - m[1])                      # never lifted into clipping
        out.append(round(g, 2) if abs(g) >= least else 0.0)
    return out


def hushed(chunk: str, vf: dict[str, Any], tempo: float) -> str:
    """The filter that silences one stretch of one chunk, `hush: {id: [from, to]}` in seconds of its own recording
    (speech.yaml); "" without one. For a laugh or a sound the voice added in a pause (2027-01-02: W53's English goodbye).
    The length stays, so a face clip still fits its voice."""
    span = (vf.get("hush") or {}).get(chunk)
    if not span:
        return ""
    return f"volume=0:enable='between(t,{span[0] / tempo:.3f},{span[1] / tempo:.3f})',"


def lifted(chunk: str, vf: dict[str, Any]) -> str:
    """The filter that raises one chunk by its `lift` dB (speech.yaml), its peaks held by a limiter; "" without one.
    For a line whose average matches its neighbours but whose words fade (2027-01-02: W53's English goodbye; one loud
    syllable hides it from level_gains, and the peak ceiling would refuse a plain gain). Timing is unchanged, so the
    lips still fit."""
    g = float((vf.get("lift") or {}).get(chunk, 0) or 0)
    return f"volume={g:g}dB,alimiter=limit=0.84:attack=2:release=60:level=disabled," if g else ""


def _last_takes(entries: list[dict[str, Any]], out_dir: Path, lead: float, lead_out: float = 0.0) -> dict[str, tuple[float, float]]:
    """Chunk id -> (start, end) in the last render's narration.wav, for the chunks it took from the same audio link.
    The last chunk ends where the closing silence (`lead_out`) starts (2026-12-29: it was left out, and S2 ep 3 stopped
    on its sign-off's dead link); _retake checks the length, so a render with another lead-out is refused, not cut wrong."""
    try:
        said = dict(ln.split(": ", 1) for ln in (out_dir / "talking_head.source.txt").read_text(encoding="utf-8").splitlines()
                    if ": http" in ln)
        joins = json.loads((out_dir / "voice_joins.json").read_text(encoding="utf-8"))
        ends = [(j["after"], float(j["at"]), float(j["gap"])) for j in joins]
        ends.append((list(said)[-1], _duration(out_dir / "narration.wav") - lead_out, 0.0))
    except (OSError, ValueError, KeyError, IndexError, TypeError, subprocess.CalledProcessError):
        return {}
    now, out, t = {e["id"]: e["audio"] for e in entries}, {}, lead
    for i, at, gap in ends:
        if said.get(i, "").split(" ")[0] == now.get(i):
            out[i] = (t, at)
        t = at + gap
    return out


def _retake(e: dict[str, Any], takes: dict[str, tuple[float, float]], out_dir: Path, dest: Path, tempo: float) -> bool:
    """A line whose audio link has died, cut from the last render's narration: the very take that was heard, already at
    its tempo. HeyGen's links last a week (S2 ep 2 4K, 2026-12-25). Only when its length is the line's own."""
    if e.get("clean") or not e.get("duration") or e["id"] not in takes:
        return False
    a, b = takes[e["id"]]
    if abs((b - a) - float(e["duration"]) / tempo) > 0.15:
        return False
    _run("-i", str(out_dir / "narration.wav"), "-af", f"atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS",
         "-ar", "48000", "-ac", "2", str(dest))
    log.warning("Chunk %s: its audio link is dead; the same take cut from the last render's narration (%.1f-%.1f s)",
                e["id"], a, b)
    return True


LIPS_SAME = 0.6     # measured 2026-12-31 on 41 clips: 1.00 with the clip's own recording, under 0.2 with another take


def lips_match(clip: Path, voice: Path, slack: float = 0.12) -> float | None:
    """How well a face clip's own sound is the recording laid under it: about 1.0 for the recording it was made from,
    near 0 for another take of the same words. None when either has no sound to compare. HeyGen's clip carries the
    audio it was given from its first sample, so only `slack` seconds of shift are tried."""
    import numpy as np
    sr = 8000

    def sound(p: Path) -> Any:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                             capture_output=True).stdout
        return np.frombuffer(raw[:len(raw) // 4 * 4], "<f4").astype(float)
    a, b = sound(clip), sound(voice)
    n = min(len(a), len(b))
    if n < sr // 2 or not a[:n].any() or not b[:n].any():
        return None
    a, b = a[:n], b[:n]
    size = 1 << (2 * n - 1).bit_length()
    x = np.fft.irfft(np.fft.rfft(a, size) * np.conj(np.fft.rfft(b, size)), size)
    k = int(slack * sr)
    return float(max(x[:k + 1].max(), x[-k:].max()) / np.sqrt((a @ a) * (b @ b)))


def assemble(entries: list[dict[str, Any]], cfg: dict[str, Any], out_dir: Path, spoken: str | None = None) -> Path:
    """narration.wav + talking_head.mp4 (+ face_spans.json, talking_head.source.txt) from the chunks."""
    v, vf = cfg.get("visuals", {}), _cfg(cfg)
    w, h, fps = int(v.get("width", 1920)), int(v.get("height", 1080)), int(v.get("fps", 30))
    gap, lead, lead_out, tempo, ends = (placing(cfg)[k] for k in ("gap", "lead", "lead_out", "tempo", "ends"))
    work = out_dir / "assemble"
    work.mkdir(parents=True, exist_ok=True)
    wavs, faces, tops, lates, srcs, t = [], [], [], [], [], lead
    joins: list[dict[str, Any]] = []   # where one voice chunk ends and the next begins (the x10 review listens there)
    known: list | None = []            # every word of the narration with its time, when all chunks know theirs
    takes = _last_takes(entries, out_dir, lead, lead_out) if ends == 1.0 else {}
    for n, e in enumerate(entries):
        wav, retaken = work / f"{e['id']}.wav", False
        try:
            src = download(e["audio"], work / f"{e['id']}.audio")
        except requests.HTTPError as exc:
            if exc.response is None or exc.response.status_code not in (403, 404, 410) \
                    or not _retake(e, takes, out_dir, wav, tempo):
                raise
            src, retaken = wav, True
        srcs.append(src)
        slow = [] if e.get("clean") or tempo == 1.0 else ["-af", f"atempo={tempo:.3f}"]   # never the founder's own read
        plan = None
        if ends != 1.0 and e["role"] == "voice" and not e.get("clean"):
            # A Short: the opening and the closing line slower than the middle (a face clip keeps one tempo: its lips).
            plan = pace_plan(_pauses(src), _duration(src), tempo, ends)
            plan = plan if len(plan) > 1 else None
        if retaken:
            pass
        elif plan:
            cut = "".join(f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,atempo={x:.3f}[p{k}];" for k, (a, b, x) in enumerate(plan))
            _run("-i", str(src), "-vn", "-filter_complex",
                 cut + "".join(f"[p{k}]" for k in range(len(plan))) + f"concat=n={len(plan)}:v=0:a=1[a]",
                 "-map", "[a]", "-ar", "48000", "-ac", "2", str(wav))
            log.info("Chunk %s paced: %s", e["id"], ", ".join(f"{a:.1f}-{b:.1f}s x{x:.2f}" for a, b, x in plan))
        else:
            _run("-i", str(src), "-vn", *slow, "-ar", "48000", "-ac", "2", str(wav))
        words = None
        if e.get("clean"):   # the founder's own read: retakes cut, pauses capped, voice polished
            wav, words = _own_read(e, wav, work, cfg, out_dir, spoken)
        if words is None:
            # HeyGen speech voiced with word timings (voice.yaml `words`): captions need no Whisper pass.
            got = chunk_words(e, t, 1.0 if e.get("clean") else tempo, plan)
            if got is None:
                known = None
            elif known is not None:
                known += got
        elif known is not None:
            known += [type(x)(round(x.start + t, 3), round(x.end + t, 3), x.word) for x in words]
        d = _duration(wav)
        if e.get("duration") and abs(d - e["duration"]) > 0.5:
            log.warning("Chunk %s is %.1fs, voice.yaml says %.1fs", e["id"], d, e["duration"])
        if e["role"] == "face":
            start = 0.0 if n == 0 else round(t, 3)       # the opening face also covers the lead-in, held still
            clip = download(e["video"], work / f"{e['id']}.face.mp4")
            same = None if retaken or e.get("clean") else lips_match(clip, src)
            if same is not None and same < LIPS_SAME:
                raise RuntimeError(f"Face clip {e['id']} was made from another recording of its line (match {same:.2f}): the "
                                   "lips would not follow the voice. Give the line the recording the clip was made from, or "
                                   "ask the founder for a new clip.")
            faces.append((e["id"], clip, start, round(t + d, 3)))
            tops.append(min(1.0, max(0.0, float(e.get("top", vf.get("face_top", 0.5))))))
            lates.append(lips_later(e, cfg))
        wavs.append(wav)
        if n < len(entries) - 1:
            joins.append({"after": e["id"], "at": round(t + d, 3), "gap": gap})
        t += d + (gap if n < len(entries) - 1 else 0.0)
    total = t + lead_out
    narration = out_dir / "narration.wav"
    delay = f"adelay={int(round(lead * 1000))}:all=1," if lead else ""
    gains = level_gains([_loudness(p) for p in wavs]) if vf.get("level_chunks", True) else [0.0] * len(wavs)
    if any(gains):
        log.info("Voice chunks levelled: %s", ", ".join(f"{e['id']} {g:+.1f} dB" for e, g in zip(entries, gains) if g))
    pads = "".join(f"[{n}:a]{f'volume={gains[n]}dB,' if gains[n] else ''}{hushed(entries[n]['id'], vf, tempo)}{lifted(entries[n]['id'], vf)}{delay if n == 0 else ''}"
                   f"apad=pad_dur={gap if n < len(wavs) - 1 else lead_out}[a{n}];" for n in range(len(wavs)))
    _run(*[x for p in wavs for x in ("-i", str(p))], "-filter_complex",
         pads + "".join(f"[a{n}]" for n in range(len(wavs))) + f"concat=n={len(wavs)}:v=0:a=1[a]",
         "-map", "[a]", "-c:a", "pcm_s16le", str(narration))
    dest = out_dir / "talking_head.mp4"
    try:
        _picture_from_parts(faces, tops, lates, narration, dest, work, out_dir, cfg, total, lead, tempo)
    except Exception as exc:  # noqa: BLE001 — the single encode is slower, never wrong
        log.warning("Talking head from parts failed (%s); one encode of the whole length instead", str(exc)[:300])
        _picture_in_one(faces, tops, lates, narration, dest, out_dir, cfg, total, lead, tempo)
    spans = [{"id": i, "start": a, "end": b} for i, _, a, b in faces]
    (out_dir / "face_spans.json").write_text(json.dumps(spans, indent=2), encoding="utf-8")
    (out_dir / "voice_joins.json").write_text(json.dumps(joins, indent=1), encoding="utf-8")
    facts = {"duration": round(total, 3), "width": w, "height": h, "faces": len(faces)}
    voice = voice_name(entries, srcs, cfg)     # before the note is read: `remember` and the captions go by it
    (out_dir / "talking_head.source.txt").write_text(
        "voice-first assemble\n" + "\n".join(f"{e['id']}: {e['audio']} {e['video']}".rstrip() for e in entries)
        + f"\n{json.dumps(dict(facts, voice=voice) if voice else facts)}\n", encoding="utf-8")
    if known:   # the edit already knows every word and its time: captions need no second Whisper pass
        from pipeline.post.subtitles import remember
        remember(dest, known)
    shutil.rmtree(work, ignore_errors=True)
    log.info("Assembled %s: %.0f s narration, %d chunks, %d face videos", dest, total, len(entries), len(faces))
    return dest


def face_spans(out_dir: Path) -> list[tuple[float, float]] | None:
    """The face spans of a voice-first talking_head.mp4; None for any other render."""
    src, spans = out_dir / "talking_head.source.txt", out_dir / "face_spans.json"
    if not (src.exists() and spans.exists()) or not src.read_text(encoding="utf-8").startswith("voice-first"):
        return None
    return [(float(s["start"]), float(s["end"])) for s in json.loads(spans.read_text(encoding="utf-8"))]


def missing_faces(data: dict, chunks: list[dict]) -> list[str]:
    """Face chunks with no presenter video in the voice list (founder 2026-11-20: W47-en went out with no face
    because automatic voicing makes speech only)."""
    out = []
    for c in chunks:
        e = data.get(c["id"])
        if c["role"] == "face" and not (isinstance(e, dict) and str(e.get("video") or "").startswith("http")):
            out.append(c["id"])
    return out
