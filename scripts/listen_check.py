"""Listen to a voice-check recording (founder 2026-12-11: words came out wrong, "kul" said as "pill", and a name said
differently in the middle of an episode than at the start). Transcribes the audio with faster-whisper and prints the
transcript with timestamps, so what was SAID can be compared with what was written.

    python scripts/listen_check.py <audio file> <language: en|ar> [model]

Prints `@@ <start>s <text>` lines between ==== markers. Reads nothing paid: the model runs on the runner."""
from __future__ import annotations

import sys


def main(path: str, lang: str = "en", model: str = "large-v3-turbo") -> int:
    from faster_whisper import WhisperModel
    wm = WhisperModel(model, device="cpu", compute_type="int8")
    segs, info = wm.transcribe(path, language=lang, beam_size=5, vad_filter=False, word_timestamps=False,
                               condition_on_previous_text=False)
    print("==== transcript", path, "language", info.language, "duration", round(info.duration, 1), "====")
    for s in segs:
        print(f"@@ {s.start:7.1f}s {s.text.strip()}")
    print("==== end ====")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
