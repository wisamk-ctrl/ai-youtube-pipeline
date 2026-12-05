"""ElevenLabs voice test (founder 2026-12-05: "I have finished training ElevenLabs, I want us to test with it", and
Arabic names said the Arabic way). Lists the account's own voices, then reads each lab/eleven_test/*.txt with the
chosen voice on each model, so the founder can hear the trained voice and compare names written in Latin letters
against names written in Arabic script inside the English text.

    python scripts/eleven_voice_test.py lab/eleven_test out_dir [voice_id]

The voice is the argument if given, else the newest of the account's own professional voices, else
ELEVENLABS_VOICE_ID. Writes <text>__<model>.mp3 and voices.md (the account's own voices, so the right one can be
saved as ELEVENLABS_VOICE_ID). Costs one ElevenLabs character per character read."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import requests

EL = "https://api.elevenlabs.io/v1"
MODELS = ("eleven_v4", "eleven_v4_hq")   # the models the trained voice is fine-tuned on (2026-12-05: multilingual_v2 still training)


def own_voices(key: str) -> list[dict]:
    r = requests.get(f"{EL}/voices", timeout=60, headers={"xi-api-key": key})
    r.raise_for_status()
    return [v for v in r.json().get("voices", []) if v.get("category") not in ("premade",)]


def pick(voices: list[dict], given: str) -> str:
    if given:
        return given
    pro = [v for v in voices if v.get("category") == "professional"]
    pro.sort(key=lambda v: v.get("created_at_unix") or 0, reverse=True)
    return pro[0]["voice_id"] if pro else os.environ.get("ELEVENLABS_VOICE_ID", "")


def main(src: str, out: str, given: str = "") -> int:
    key = os.environ.get("ELEVENLABS_API_KEY", "")
    if not key:
        print("no ELEVENLABS_API_KEY")
        return 1
    dest = Path(out)
    dest.mkdir(parents=True, exist_ok=True)
    voices = own_voices(key)
    vid = pick(voices, given.strip())
    lines = ["| name | voice_id | category | fine-tuning |", "|---|---|---|---|"]
    for v in voices:
        ft = (v.get("fine_tuning") or {}).get("state") or {}
        lines.append(f"| {v.get('name')} | {v['voice_id']} | {v.get('category')} | {ft} |")
    lines.append(f"\nVoice used for the test: {vid}")
    report = []
    for txt in sorted(Path(src).glob("*.txt")):
        for model in MODELS:
            r = requests.post(f"{EL}/text-to-speech/{vid}", timeout=300,
                              headers={"xi-api-key": key, "Accept": "audio/mpeg"},
                              json={"text": txt.read_text(encoding="utf-8").strip(), "model_id": model,
                                    "voice_settings": {"stability": 0.5, "similarity_boost": 0.85, "style": 0.15,
                                                       "use_speaker_boost": True}})
            name = f"{txt.stem}__{model}.mp3"
            if r.status_code == 200:
                (dest / name).write_bytes(r.content)
                report.append(f"- {name}: {len(r.content) // 1024} KB")
            else:
                report.append(f"- {name}: HTTP {r.status_code} {r.text[:200]}")
    (dest / "voices.md").write_text("\n".join(lines + ["", *report]) + "\n", encoding="utf-8")
    print("\n".join(lines + report))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
