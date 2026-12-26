"""How was each word pronounced? (founder 2026-12-26: «مجمّع» came out "majma'" three times; a transcript shows the word,
never its vowels.) Gemini listens to each clip twice and writes the named word in Latin letters as it was said. It is
not told how the word should sound, so a person compares its answer with `want`. Advisory; buys no voice.

    python scripts/ear_check.py <words.yaml>

words.yaml: a list of {id, file, word, want}. `file` is a URL, or previews:<path> for a file on the previews branch.
Clips with the host's name are not listed (standing rule: his name is not sent out)."""
from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
ASK = """Listen to this clip of one Arabic speaker. Find the word «{word}». Write in Latin letters exactly how the speaker
pronounced it, with every short vowel (a, i, u), long vowel (aa, ii, uu) and doubled consonant you hear. Report the sound,
not the correct form. Then say whether the clip as a whole sounds "ammani", "msa", "lebanese" or "other".
Reply with JSON only: {{"heard": "...", "dialect": "...", "confidence": 0.0}}"""


def fetch(ref: str) -> bytes:
    if ref.startswith("previews:"):
        repo = os.environ.get("GITHUB_REPOSITORY", "wisamk-ctrl/ai-youtube-pipeline")
        return subprocess.run(["gh", "api", "-H", "Accept: application/vnd.github.raw",
                               f"repos/{repo}/contents/{ref.split(':', 1)[1]}?ref=previews"],
                              check=True, capture_output=True).stdout
    r = requests.get(ref, timeout=120)
    r.raise_for_status()
    return r.content


def parse(text: str) -> dict:
    try:
        got = json.loads(re.sub(r"^```(?:json)?|```$", "", text.strip()))
    except ValueError:
        return {"heard": "", "error": "unreadable reply"}
    return got[0] if isinstance(got, list) and got else got if isinstance(got, dict) else {"heard": "", "error": "unreadable reply"}


def hear(audio: bytes, word: str, model: str, post=requests.post) -> dict:
    r = post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", timeout=300,
             headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
             json={"contents": [{"role": "user", "parts": [
                 {"text": ASK.format(word=word)},
                 {"inline_data": {"mime_type": "audio/mp3", "data": base64.b64encode(audio).decode()}}]}],
                 "generationConfig": {"responseMimeType": "application/json"}})
    if r.status_code != 200:
        return {"heard": "", "error": f"HTTP {r.status_code} {r.text[:160]}"}
    try:
        return parse("".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"]))
    except (KeyError, IndexError, ValueError):
        return {"heard": "", "error": "unreadable reply"}


def main(path: str) -> int:
    from pipeline.config import load_settings
    model = load_settings()["scripting"]["council"]["gemini_model"]
    rows = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or []

    def one(row: dict) -> str:
        try:
            audio = fetch(row["file"])
            got = [hear(audio, row["word"], model) for _ in range(2)]
        except (requests.RequestException, subprocess.CalledProcessError) as exc:
            got = [{"heard": "", "error": str(exc)[:160]}]
        said = " / ".join(f"{g.get('heard') or g.get('error')} [{g.get('dialect', '')}]" for g in got)
        return f"| {row['id']} | {row['word']} | {row['want']} | {said} |"
    with ThreadPoolExecutor(4) as pool:
        lines = list(pool.map(one, rows))
    print("\n".join(["| clip | word | wanted | heard, two passes |", "|---|---|---|---|", *lines]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
