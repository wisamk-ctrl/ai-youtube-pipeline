"""Speech straight from HeyGen's API, so the voice step runs without anyone in the loop (founder 2026-11-18:
breaking-news Shorts go out within a couple of hours; until now each chunk was voiced by hand through the
HeyGen connector).

POST https://api.heygen.com/v3/models/audio/tts   (X-Api-Key)
    {"voice_id", "text", "language", "model"}  →  {"data": {"audio_url", "duration"}}
The request stays open until the audio is ready. 30 requests a minute per member; HTTP 429 and 5xx are
retried with backoff (following Retry-After when sent)."""
from __future__ import annotations

import logging
import os
import re
import time
from pathlib import Path
from typing import Any, Callable

import requests

log = logging.getLogger(__name__)
URL = "https://api.heygen.com/v3/models/audio/tts"


def speak(text: str, voice_id: str, language: str, key: str, model: str = "heygen-voice-1",
          http=requests, sleep: Callable[[float], None] = time.sleep, tries: int = 5,
          opts: dict[str, Any] | None = None) -> tuple[str, float]:
    """(audio URL, seconds) for `text` in the cloned voice. `opts` adds delivery fields to the body
    (speed 0.75-1.25, pitch_variance 0.5-2, expressiveness_boost 0-1)."""
    body = {"voice_id": voice_id, "text": text, "language": language, "model": model, **(opts or {})}
    wait = 5.0
    for n in range(1, tries + 1):
        r = http.post(URL, json=body, timeout=300, headers={"X-Api-Key": key, "Content-Type": "application/json"})
        if r.status_code == 200:
            data = r.json().get("data") or {}
            if not data.get("audio_url"):
                raise RuntimeError(f"HeyGen speech: no audio_url in the answer: {str(r.text)[:300]}")
            return str(data["audio_url"]), float(data.get("duration") or 0.0)
        if r.status_code == 400 and "break tags are not supported" in str(r.text) and "<break" in body["text"]:
            # Instant voice clones refuse SSML breaks (W47-en, 2026-11-20): say the pauses as "..." instead.
            log.warning("HeyGen speech: this voice takes no break tags; sending the pauses as '...'")
            body["text"] = re.sub(r'\s*<break time="[\d.]+s"/>\s*', " ... ", body["text"])
            continue
        if r.status_code in (429, 500, 502, 503, 504) and n < tries:
            delay = float(r.headers.get("Retry-After") or wait)
            log.warning("HeyGen speech: HTTP %s, retrying in %.0f s (%d/%d)", r.status_code, delay, n, tries)
            sleep(delay)
            wait *= 2
            continue
        raise RuntimeError(f"HeyGen speech: HTTP {r.status_code}: {str(r.text)[:300]}")
    raise RuntimeError("HeyGen speech: no answer")


TAG_SPAN = 200   # HeyGen: an emotion tag colours about 233 characters of speech after it, so it is repeated


def _tones(text: str, style: dict[str, Any] | None) -> list[dict[str, str]]:
    """The style's `tones` that start in `text`: a stretch read in its own tone, e.g. {tag: serious,
    from: "<words of its first sentence>", to: "<words of its last sentence>"} (founder 2026-12-04:
    the opinion segment in a serious voice while the news stays excited)."""
    return [t for t in (style or {}).get("tones") or [] if t.get("from") and str(t["from"]) in text]


def styled(text: str, style: dict[str, Any] | None, last: bool = False) -> str:
    """`text` with the style's audio tag (e.g. "excited") at its start and again at the first sentence
    break after every TAG_SPAN characters. Instant voices perform the tag; it is not spoken. A `tones`
    stretch takes its own tag from its `from` sentence through its `to` sentence, then the main tag resumes."""
    base, end = (style or {}).get("tag"), (style or {}).get("last_tag") if last else None
    if not base and not end and not _tones(text, style):
        return text
    parts = re.split(r"(?<=[.!?؟])\s+", text.strip())
    span = int((style or {}).get("tag_span") or TAG_SPAN)   # founder 2026-12-04: the tone faded before the next tag
    tones = _tones(text, style)
    out, run, tag, until, fresh = [], 0, base, None, True
    for k, s in enumerate(parts):
        hit = next((t for t in tones if str(t["from"]) in s), None)
        if hit:
            tag, until, fresh = str(hit.get("tag") or base or ""), str(hit.get("to") or ""), True
        if end and k == len(parts) - 1:       # the sign-off in its own tone (one tag at a spot, never two)
            out.append(f"[{end}] {s}")
        elif tag and (fresh or not out or run >= span):
            out.append(f"[{tag}] {s}")
            run = 0
        else:
            out.append(s)
        fresh = False
        run += len(s) + 1
        if until is not None and (not until or until in s):
            tag, until, fresh = base, None, True
    return " ".join(out)


def speech_opts(style: dict[str, Any] | None) -> dict[str, Any]:
    return {k: v for k, v in (style or {}).items() if k in ("speed", "pitch_variance", "pitch_shift", "expressiveness_boost")}


def pronunciations(path: Path | None = None) -> dict[str, str]:
    import yaml
    path = path or Path(__file__).resolve().parents[2] / "config" / "pronunciations_en.yaml"
    return {str(k): str(v) for k, v in ((yaml.safe_load(path.read_text(encoding="utf-8")) or {}) if path.exists() else {}).items()}


def pronounced(text: str, table: dict[str, str] | None = None) -> str:
    """English speech with Arabic names said the Arabic way: each listed term wrapped in HeyGen's inline IPA
    (<pron ipa="/…/">term</pron>), longest terms first, never inside a tag already placed. Speech only: the
    script and the subtitles keep the spelling (founder 2026-11-29)."""
    table = pronunciations() if table is None else table
    if not table:
        return text
    terms = sorted(table, key=len, reverse=True)
    rx = re.compile(r"<pron [^>]*>.*?</pron>|(?<![\w-])(" + "|".join(re.escape(t) for t in terms) + r")(?![\w-])", re.I)
    lookup = {t.lower(): v for t, v in table.items()}
    def say(m: re.Match[str]) -> str:
        if not m.group(1):
            return m.group(0)
        how = lookup[m.group(1).lower()]
        # A value without slashes is a plain respelling, spoken in place of the term (founder 2026-12-04: GITEX
        # sounded right as "Jytex" and off with every IPA tried).
        return f'<pron ipa="{how}">{m.group(1)}</pron>' if how.startswith("/") else how
    return rx.sub(say, text)


def text_sha(text: str, style: dict[str, Any] | None = None) -> str:
    import hashlib
    # `tones` count only for a text they touch, so adding one re-voices just that stretch
    st = {k: v for k, v in (style or {}).items() if k != "tones"}
    used = _tones(text, style)
    if used:
        st["tones"] = used
    key = " ".join(text.split()) + (repr(sorted(st.items())) if st else "")
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def is_current(path: Path, chunks: list[dict[str, Any]], style: dict[str, Any] | None = None) -> bool:
    """An automatic voice.yaml still matches the chunks: same ids, each voiced from the same text. A restored
    run whose script changed afterwards must be voiced again (2026-11-18: the California Short kept its old voice)."""
    import yaml
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return False
    return (isinstance(data, dict) and set(data) == {c["id"] for c in chunks}
            and all(isinstance(data[c["id"]], dict) and data[c["id"]].get("text_sha") in
                    (text_sha(c["text"], style), text_sha(pronounced(c["text"]), style)) for c in chunks))


def _previous(dest: Path) -> dict[str, dict[str, Any]]:
    """The last voice.yaml's entries by their text_sha: what an edit can reuse line by line."""
    import yaml
    try:
        data = yaml.safe_load(dest.read_text(encoding="utf-8")) or {} if dest.exists() else {}
    except (OSError, yaml.YAMLError):
        return {}
    return {str(v["text_sha"]): dict(v) for v in data.values()
            if isinstance(v, dict) and v.get("text_sha") and v.get("audio")}


def voice_week(chunks: list[dict[str, Any]], cfg: dict[str, Any], dest: Path, key: str | None = None,
               speak_fn: Callable[..., tuple[str, float]] = speak, style: dict[str, Any] | None = None) -> Path:
    """Voice every chunk of the pack and write voice.yaml (chunk id → audio link). A face chunk is voiced
    too and stays narration (no presenter video is made automatically)."""
    import yaml
    key = key or os.environ.get("HEYGEN_API_KEY", "")
    if not key:
        raise RuntimeError("HEYGEN_API_KEY is not set: the voice step cannot run on its own")
    h = cfg["video"]["heygen"]
    en = cfg.get("language") == "en"
    voice = (os.environ.get("HEYGEN_VOICE_ID_EN") or h.get("voice_id_en")) if en else (os.environ.get("HEYGEN_VOICE_ID") or h.get("voice_id"))
    voice = str((style or {}).get("voice_id") or voice or "")   # reviewed/<week>/speech.yaml may name the week's voice
    if not voice:
        raise RuntimeError("no voice id for this language in video.heygen")
    model = str(h.get("tts_model", "heygen-voice-1"))
    out: dict[str, Any] = {}
    old = _previous(dest)
    for c in chunks:
        extra = {"opts": speech_opts(style)} if speech_opts(style) else {}
        said = pronounced(c["text"]) if en else c["text"]
        kept = old.get(text_sha(said, style))
        if kept:   # an unchanged line keeps its audio and its face clip (founder 2026-11-29: re-render only what changed)
            out[c["id"]] = kept
            log.info("Kept %s: unchanged", c["id"])
            continue
        url, secs = speak_fn(styled(said, style, last=c is chunks[-1]), voice, "en" if en else "ar", key, model, **extra)
        log.info("Voiced %s: %.1f s", c["id"], secs)
        out[c["id"]] = {"audio": url, "duration": round(secs, 3), "text_sha": text_sha(said, style)}
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("# Voiced automatically through the HeyGen API (pipeline/video/tts.py).\n"
                    + yaml.safe_dump(out, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return dest
