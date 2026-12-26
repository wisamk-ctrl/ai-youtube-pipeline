"""Narration from ElevenLabs, as the voice-first route's automatic voice step (founder 2026-11-26: "let's also use
ElevenLabs, we have credits there"). The same voice.yaml as pipeline/video/tts.py: one entry per voice-pack chunk with
a public audio link, its length, the word timings and the text it was voiced from; HeyGen then makes only the face
clips, from that audio. Chosen with video.voice_provider: elevenlabs; off by default.

POST https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps  (xi-api-key)
    {"text", "model_id", "voice_settings"} → {"audio_base64", "alignment": {characters, character_start_times_seconds,
    character_end_times_seconds}}
The audio is published on a GitHub release of this repository (tag voice-<week>) so that the assemble step and
HeyGen's face clips can fetch it by URL. Costs one ElevenLabs character per character of text."""
from __future__ import annotations

import base64
import hashlib
import logging
import os
import random
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Callable

import requests

from pipeline.video.tts import text_sha
from pipeline import spend

log = logging.getLogger(__name__)
API = "https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps"
_BREAK = re.compile(r'<break time="([\d.]+)s"\s*/>')


def ssml_breaks(text: str, longest: float = 3.0) -> str:
    """The pack's pauses in the form ElevenLabs reads (it caps a break at 3 s)."""
    return _BREAK.sub(lambda m: f'<break time="{min(float(m[1]), longest):.1f}s" />', text)


def words_from_alignment(al: dict[str, Any]) -> list[dict[str, Any]]:
    """Character timings → [{word, start, end}], spaces and break tags dropped."""
    chars = al.get("characters") or []
    starts = al.get("character_start_times_seconds") or []
    ends = al.get("character_end_times_seconds") or []
    out, cur, a, b = [], "", None, None
    for ch, s, e in zip(chars, starts, ends):
        if ch.isspace():
            if cur:
                out.append({"word": cur, "start": round(a, 3), "end": round(b, 3)})
            cur, a = "", None
            continue
        if a is None:
            a = float(s)
        cur, b = cur + ch, float(e)
    if cur:
        out.append({"word": cur, "start": round(a, 3), "end": round(b, 3)})
    return [w for w in out if not w["word"].startswith("<") and "time=" not in w["word"] and w["word"] != "/>"]


def speak(text: str, voice_id: str, key: str, settings: dict[str, Any], http=requests,
          sleep: Callable[[float], None] = time.sleep, tries: int = 14, previous_text: str = "",
          next_text: str = "") -> tuple[bytes, float, list[dict[str, Any]]]:
    """(mp3 bytes, seconds, words) for `text` in the given voice. `previous_text`/`next_text` are the sentences
    around it, so a sentence voiced on its own keeps the flow (they are not charged)."""
    spend.guard("ElevenLabs speech")
    model = str(settings.get("model_id", "eleven_multilingual_v2"))
    # The v3/v4 models take no SSML: a break tag would be read out, so the pauses go as "..." (2026-12-05)
    said = ssml_breaks(text) if not model.startswith(("eleven_v3", "eleven_v4")) else re.sub(
        r'\s*<break time="[\d.]+s"\s*/>\s*', " ... ", text)
    body = {"text": said, "model_id": model,
            "voice_settings": {k: settings[k] for k in ("stability", "similarity_boost", "style", "use_speaker_boost",
                                                         "speed") if k in settings}}
    for k, v in (("previous_text", previous_text[-600:]), ("next_text", next_text[:600])):
        if v.strip():
            body[k] = v
    wait = 5.0
    for n in range(1, tries + 1):
        r = http.post(API.format(voice=voice_id), json=body, timeout=300,
                      headers={"xi-api-key": key, "Content-Type": "application/json"})
        if r.status_code == 200:
            d = r.json()
            words = words_from_alignment(d.get("alignment") or {})
            ends = (d.get("alignment") or {}).get("character_end_times_seconds") or [0.0]
            return base64.b64decode(d["audio_base64"]), float(ends[-1]), words
        if r.status_code in (429, 500, 502, 503, 504) and n < tries:
            # 2026-12-06: 14 of 19 weeks voiced at once were refused (the plan allows 5 requests at a time). Wait
            # up to about ten minutes in all, with jitter so the waiting runs do not retry in step.
            sleep(float(r.headers.get("Retry-After") or wait) + random.uniform(0, 3))
            wait = min(wait * 2, 60.0)
            continue
        if r.status_code in (400, 422) and ("previous_text" in body or "next_text" in body) and "text" in str(r.text):
            body.pop("previous_text", None)   # a model that takes no context: the sentence alone
            body.pop("next_text", None)
            continue
        raise RuntimeError(f"ElevenLabs speech: HTTP {r.status_code}: {str(r.text)[:300]}")
    raise RuntimeError("ElevenLabs speech: no answer")


def publish(files: list[Path], tag: str, repo: str | None = None, run=subprocess.run) -> dict[str, str]:
    """Uploads the files to the release `tag` (created if missing); file name → public download URL."""
    repo = repo or os.environ.get("GITHUB_REPOSITORY", "wisamk-ctrl/ai-youtube-pipeline")
    if run(["gh", "release", "view", tag, "--repo", repo], capture_output=True).returncode != 0:
        run(["gh", "release", "create", tag, "--repo", repo, "--title", tag, "--prerelease",
             "--notes", "Narration audio for the voice-first render (pipeline/video/eleven_tts.py)."], check=True)
    run(["gh", "release", "upload", tag, "--repo", repo, "--clobber", *map(str, files)], check=True)
    return {f.name: f"https://github.com/{repo}/releases/download/{tag}/{f.name}" for f in files}


def eleven_fixes(path: Path | None = None) -> dict[str, str]:
    """config/pronunciation_eleven.yaml: what the ElevenLabs voice says instead of a word in the voice text."""
    import yaml
    path = path or Path(__file__).resolve().parents[2] / "config" / "pronunciation_eleven.yaml"
    if not path.exists():
        return {}
    return {str(k): str(v) for k, v in (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).items()}


def _fix_rx(fixes: dict[str, str]) -> re.Pattern[str]:
    # An Arabic word can carry a one-letter prefix (و ب ل ف): «وكلود» is «و» + «كلود»
    return re.compile(r"(?<![\w-])([وبلف]?)(" + "|".join(re.escape(k) for k in sorted(fixes, key=len, reverse=True))
                      + r")(?![\w-])")


def respell(text: str, fixes: dict[str, str]) -> str:
    """Whole-word replacements, longest first."""
    if not fixes:
        return text
    rx = _fix_rx(fixes)
    def sub(m: re.Match[str]) -> str:
        pre, new = m.group(1), fixes[m.group(2)]
        return pre + (" " if pre and re.match(r"[A-Za-z]", new) else "") + new
    return rx.sub(sub, text)


_MARKS = re.compile("[\u064B-\u0652\u0670]")


def _bare(word: str) -> str:
    """A word without vowel marks, punctuation or hamza seats: what the script and the reading script share."""
    return re.sub("[أإآٱ]", "ا", re.sub(r"[^\w]|ـ", "", _MARKS.sub("", word)))


def reading_words(text: str) -> list[str]:
    """The words of reviewed/<week>/reading_script.txt as spoken: no headings, pause signs or (Latin) glosses."""
    body = "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))
    body = re.sub(r"\([A-Za-z0-9 .+&'\-]+\)|⏸", " ", body)
    return [w for w in body.split() if _bare(w)]


def vowelled(chunks: list[dict[str, Any]], reading: str, fixes: dict[str, str]) -> list[dict[str, Any]]:
    """The chunks as the voice is given them, with the vowel marks of the reading script (founder 2026-12-23: "do one
    episode voweled"). Words are matched in order over the whole episode; a year or number written in digits takes the
    reading script's words. A word with an entry in `fixes` (a Latin name, a founder's correction) keeps that entry.
    Raises when the two texts do not say the same words, so a stale reading script never reaches the voice."""
    from difflib import SequenceMatcher
    said = reading_words(reading)
    toks = [(n, m) for n, c in enumerate(chunks)
            for m in re.finditer(r"\S+", _BREAK.sub(lambda b: " " * len(b.group(0)), c["text"])) if _bare(m.group(0))]
    a, b = [_bare(m.group(0)) for _, m in toks], [_bare(w) for w in said]
    marked: dict[tuple[int, int], str] = {}
    off = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            for i, j in zip(range(i1, i2), range(j1, j2)):
                marked[toks[i][0], toks[i][1].start()] = said[j]
            continue
        mine, theirs = a[i1:i2], b[j1:j2]
        if "".join(mine) == "".join(theirs) or (mine and theirs and all(re.fullmatch(r"\d+", x) for x in mine)):
            for k, i in enumerate(range(i1, i2)):   # «أبوظبي» / «أبو ظبي», or a number in digits
                marked[toks[i][0], toks[i][1].start()] = " ".join(said[j1:j2]) if k == 0 else ""
        elif not any(re.search(r"[A-Za-z]", x) for x in mine):   # a Latin name in the script stays as it is
            off.append(f"«{' '.join(mine)}» / «{' '.join(theirs)}»")
    if off:
        raise ValueError(f"reading_script.txt does not say what the script says in {len(off)} place(s): "
                         + "; ".join(off[:8]))
    out = []
    for n, c in enumerate(chunks):
        text, parts, at = c["text"], [], 0

        def plain(start: int, end: int) -> str:
            return re.sub(r"\S+", lambda m: marked.get((n, start + m.start()), m.group(0)), text[start:end])
        for m in _fix_rx(fixes).finditer(text) if fixes else ():
            parts += [plain(at, m.start()), respell(m.group(0), fixes)]
            at = m.end()
        out.append({**c, "text": re.sub(r"[ \t]+", " ", "".join([*parts, plain(at, len(text))]))})
    return out


def voice_text(chunks: list[dict[str, Any]], fixes: dict[str, str], style: dict[str, Any] | None,
               week: str) -> list[dict[str, Any]]:
    """The chunks as this voice is given them: respelled, and vowelled when speech.yaml says `vowels: true`."""
    if not (style or {}).get("vowels"):
        return [{**c, "text": respell(c["text"], fixes)} for c in chunks]
    reading = Path(__file__).resolve().parents[2] / "reviewed" / week / "reading_script.txt"
    return vowelled(chunks, reading.read_text(encoding="utf-8"), fixes)


GAP = 0.12   # seconds between two sentences voiced apart


def sentences(text: str) -> list[str]:
    """A chunk cut into its sentences (after . ! ? ؟ and the pause marks), each the unit that is voiced and kept."""
    parts = re.split(r"(?<=[.!?؟…])\s+|(?<=/>)\s*", text.strip())
    return [p.strip() for p in parts if p and p.strip()]


def sentence_key(sentence: str, sig: str) -> str:
    import hashlib
    return hashlib.sha256((" ".join(sentence.split()) + sig).encode("utf-8")).hexdigest()[:16]


def _fetch(url: str, dest: Path) -> Path:
    if not dest.exists():
        r = requests.get(url, timeout=300)
        r.raise_for_status()
        dest.write_bytes(r.content)
    return dest


def _seconds(f: Path) -> float:
    """The recording's own length; 0.0 with no ffprobe (the bare tests run) or no reading: the caller uses the kept
    length."""
    try:
        return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                     str(f)], capture_output=True, text=True).stdout.strip())
    except (OSError, ValueError):
        return 0.0


def join_mp3(parts: list[Path], dest: Path) -> float:
    """The sentences one after another with a short breath between them; returns the length in seconds."""
    if len(parts) == 1:
        dest.write_bytes(parts[0].read_bytes())
    else:
        gap = dest.parent / "gap.mp3"
        if not gap.exists():
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                            "-t", str(GAP), "-b:a", "128k", str(gap)], check=True)
        lst = dest.with_suffix(".txt")
        seq = [x for p in parts for x in (p, gap)][:-1]
        lst.write_text("".join(f"file '{p.resolve()}'\n" for p in seq), encoding="utf-8")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                        "-ar", "44100", "-ac", "1", "-b:a", "192k", str(dest)], check=True)
    return _seconds(dest)


from pipeline.budget import BudgetStop as _Stop  # noqa: E402 — one kind of stop for every provider


class BudgetStop(_Stop):
    """A run that would spend more ElevenLabs credits than allowed without the founder's OK."""


def budget_check(chars: int, cfg: dict[str, Any], key: str, http=requests) -> None:
    """Before any credit is spent (founder 2026-12-06, after 73,000 credits went in one hour): stop when this run
    needs more than `elevenlabs.max_chars_per_run`, when today's spend on the whole account would pass
    `elevenlabs.daily_cap`, or when the balance cannot cover it, unless ELEVEN_APPROVED_CHARS (the workflow input
    eleven_ok) covers this run. The stop fails the run, so the founder is alerted with the number."""
    if chars <= 0:
        log.info("ElevenLabs: nothing new to voice (every sentence kept)")
        return
    e = cfg.get("video", {}).get("elevenlabs") or {}
    per_run, per_day = int(e.get("max_chars_per_run", 5000)), int(e.get("daily_cap", 20000))
    ok = int(os.environ.get("ELEVEN_APPROVED_CHARS") or 0)
    left, today = None, None
    try:
        d = http.get("https://api.elevenlabs.io/v1/user/subscription", timeout=60, headers={"xi-api-key": key}).json()
        left = int(d["character_limit"]) - int(d["character_count"])
    except Exception:  # noqa: BLE001 — unknown balance: the per-run limit still holds
        pass
    try:
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        day0 = now.replace(hour=0, minute=0, second=0, microsecond=0)
        r = http.get("https://api.elevenlabs.io/v1/usage/character-stats", timeout=60, headers={"xi-api-key": key},
                     params={"start_unix": int(day0.timestamp() * 1000), "end_unix": int(now.timestamp() * 1000)})
        today = int(sum(sum(v) for v in (r.json().get("usage") or {}).values()))
    except Exception:  # noqa: BLE001
        pass
    log.info("ElevenLabs budget: this run %s, today so far %s, left %s (limits %s a run, %s a day; approved %s)",
             f"{chars:,}", f"{today:,}" if today is not None else "?", f"{left:,}" if left is not None else "?",
             f"{per_run:,}", f"{per_day:,}", f"{ok:,}")
    why = []
    if left is not None and chars > left:
        why.append(f"only {left:,} credits left")
    if chars > max(per_run, ok):
        why.append(f"more than the {per_run:,} a run allowed without approval")
    if today is not None and today + chars > per_day and chars > ok:
        why.append(f"today's spend would reach {today + chars:,}, over the {per_day:,} daily limit")
    if why:
        raise BudgetStop(f"ElevenLabs: this run needs about {chars:,} credits, " + "; ".join(why)
                         + f". Nothing was spent. To go ahead, run it again with eleven_ok={chars}.")


def voice_week(chunks: list[dict[str, Any]], cfg: dict[str, Any], dest: Path, week: str, key: str | None = None,
               speak_fn=speak, publish_fn=publish, style: dict[str, Any] | None = None,
               names: dict[str, str] | None = None) -> Path:
    """Voice every chunk with ElevenLabs and write voice.yaml (chunk id → audio link, duration, words, text_sha)."""
    import yaml
    key = key or os.environ.get("ELEVENLABS_API_KEY", "")
    voice = (str((style or {}).get("eleven_voice_id") or "") or os.environ.get("ELEVENLABS_VOICE_ID")
             or cfg["video"].get("elevenlabs", {}).get("voice_id", ""))   # speech.yaml may name the week's voice
    if not voice:
        raise RuntimeError("ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID are needed for the ElevenLabs voice")
    # Founder 2026-12-11: the key is checked below, only when a sentence must be bought; a week whose every line is
    # kept is voiced without one (the founder's Mac has no keys).
    settings = dict(cfg["video"].get("elevenlabs") or {})
    if (style or {}).get("eleven_model"):   # e.g. eleven_v4, the model the trained voice is fine-tuned on
        settings["model_id"] = str(style["eleven_model"])
    work = dest.parent / "eleven"
    work.mkdir(parents=True, exist_ok=True)
    made: dict[str, dict[str, Any]] = {}
    files = []
    from pipeline.video.tts import _previous
    old, kept = _previous(dest), {}
    fixes = {**(names or {}), **eleven_fixes()}   # Latin names from the script's braces; the voice's own file wins
    chunks = voice_text(chunks, fixes, style, week)
    todo = [c for c in chunks if not old.get(text_sha(c["text"], style))]
    for c in chunks:
        if c not in todo:   # unchanged line: keep its audio and face clip (founder 2026-11-29)
            kept[c["id"]] = old[text_sha(c["text"], style)]
            log.info("Kept %s: unchanged", c["id"])
    # Founder 2026-12-06 ("any fix I ask shouldn't re-render the whole thing"): a changed chunk is voiced sentence
    # by sentence, and every sentence voiced before is reused from the week's sentence store, so a one-word fix
    # costs one sentence. The run is checked against the budget before anything is spent.
    from pipeline.video import store as store_mod
    store_f, tag = dest.parent / "eleven_sentences.yaml", f"voice-{week}"
    # 2026-12-09: the store is also kept on the week's release and read back from there, so a run that failed after
    # voicing (it leaves no artifact the next run reads) still hands every voiced sentence to the next run
    store = store_mod.load(store_f, tag)
    plan = {c["id"]: sentences(c["text"]) for c in todo}
    sig = repr((voice, settings.get("model_id"), {k: settings.get(k) for k in ("stability", "similarity_boost",
                                                                              "style", "speed")}))
    # The voice a line was spoken with (2026-12-11): with text_sha, what lets another episode reuse its face clip
    voice_sig = "elevenlabs:" + hashlib.sha256(sig.encode("utf-8")).hexdigest()[:12]
    need = [s_ for ss in plan.values() for s_ in ss if sentence_key(s_, sig) not in store]
    if need and not key:
        from pipeline import local
        if local.on():
            local.needs_purchase(f"ElevenLabs speech ({len(need)} sentence(s), about "
                                 f"{sum(len(x) for x in dict.fromkeys(need)):,} characters)", week)
        raise RuntimeError("ELEVENLABS_API_KEY and ELEVENLABS_VOICE_ID are needed for the ElevenLabs voice")
    budget_check(sum(len(x) for x in dict.fromkeys(need)), cfg, key)
    fetched: dict[str, Path] = {}

    def keep_new() -> None:
        """Every sentence voiced and not yet on the release goes there now, with the store that lists it."""
        new_sent = [store[k] for k in store if "file" in store[k]]
        if not new_sent:
            return
        urls_s = publish_fn([work / e["file"] for e in new_sent], tag)
        for e in new_sent:
            e["url"] = urls_s[e.pop("file")]
        store_mod.save(store_f, store, tag, publish_fn)
    try:
        for c in todo:
            ss = plan[c["id"]]
            for k, sent in enumerate(ss):
                sk = sentence_key(sent, sig)
                if sk not in store:
                    mp3, secs, words = speak_fn(sent, voice, key, settings, previous_text=" ".join(ss[:k]),
                                                next_text=" ".join(ss[k + 1:]))
                    f = work / f"s-{sk}.mp3"
                    f.write_bytes(mp3)
                    store[sk] = {"file": f.name, "duration": round(secs, 3), "words": words, "text": sent}
                    fetched[sk] = f
            keep_new()   # paid for: on the release before the next chunk can fail
    finally:
        keep_new()       # a run that dies half-way still hands what it bought to the next run
    for c in todo:
        ss = plan[c["id"]]
        parts: list[Path] = []
        for sent in ss:
            sk = sentence_key(sent, sig)
            if sk not in fetched:
                fetched[sk] = _fetch(store[sk]["url"], work / f"s-{sk}.mp3")
            parts.append(fetched[sk])
        f = work / f"{week}-{c['id']}-{text_sha(c['text'])[:8]}.mp3"
        secs = join_mp3(parts, f) or (sum(float(store[sentence_key(x, sig)]["duration"]) for x in ss)
                                      + GAP * (len(ss) - 1))
        words, at = [], 0.0
        for sent, part in zip(ss, parts):
            e = store[sentence_key(sent, sig)]
            words += [{**w, "start": round(w["start"] + at, 3), "end": round(w["end"] + at, 3)} for w in e["words"]]
            # The service reports some sentences 0.08 s longer than their recording, which put the captions 1.1 s late
            # by the end of a long chunk (TAMM Short, 2026-12-26): the file itself says where the next one starts.
            at += (_seconds(part) or float(e["duration"])) + GAP
        files.append(f)
        made[c["id"]] = {"file": f.name, "duration": round(secs, 3), "words": words,
                         "text_sha": text_sha(c["text"], style),   # the same key tts.is_current checks
                         "voice_sig": voice_sig}
        log.info("Voiced %s with ElevenLabs: %.1f s, %d sentences (%d new)", c["id"], secs, len(ss),
                 sum(1 for x in ss if x in need))
    urls = publish_fn(files, tag) if files else {}
    new = {cid: {"audio": urls[e.pop("file")], **e} for cid, e in made.items()}
    out = {c["id"]: (kept.get(c["id"]) or new[c["id"]]) for c in chunks}
    dest.write_text("# Voiced automatically through ElevenLabs (pipeline/video/eleven_tts.py).\n"
                    + yaml.safe_dump(out, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return dest
