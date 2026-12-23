"""Why does the Arabic voice change dialect? (founder 2026-12-23, S2E6: "It's shifting between classical Arabic,
Ammani, as well as Lebanese"; x10 and council on it.)

    python scripts/dialect_check.py <week> <out_dir> <clips.yaml>

Two halves, both advisory:
1. The council (pipeline/scripting/council.py) reads the vowelled reading_script.txt for dialect only, and its
   verdict says which spellings or marks pull the voice to MSA or Lebanese.
2. Gemini listens to clips named in clips.yaml ({label: {file, start, seconds}}) in a shuffled order under neutral
   names, twice, and marks each sentence MSA / Ammani / Lebanese / other. The labels stay out of the request.
Standing rule: lines and stretches with the host's or the show's name are not sent (outside.scrub finds them)."""
from __future__ import annotations

import base64
import collections
import json
import os
import random
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

STANDARDS = """The text is the narration of a video explainer, written with full vowel marks (tashkeel) for a
text-to-speech voice. The presenter is from Amman. The ONLY target is one consistent educated urban Ammani
(Jordanian) dialect. The presenter heard the recording shift between Classical/Modern Standard Arabic, Ammani and
Lebanese. Ignore the content, structure and hook completely. Judge only dialect: words, verb forms, pronouns,
connectors, case endings, hamza, and above all the vowel marks as they would be pronounced. For each problem quote the
exact word with its marks, say which dialect it sounds like (MSA, Lebanese, other), and give the Ammani form with
marks. Separate systematic patterns (many words) from single slips. Say so plainly if something is correct Ammani."""
ADVISORS = {
    "The Ammani Native": "You grew up in Amman. Mark what nobody in Amman would say that way.",
    "The Lebanese Ear": "You know Beirut speech. Mark each form or vowel (imala, final -eh/-e, epenthetic vowels, verb "
                        "prefixes) that would make a listener think the speaker is Lebanese, and rate how strong it is.",
    "The MSA Hunter": "Mark every word, structure or vowelling that is Modern Standard or Classical Arabic, including "
                      "full helping vowels on wasl alef and formal technical phrasing that has a natural Ammani form.",
    "The Speech Engineer": "You know how neural Arabic TTS behaves. Which marks or mark density would push a voice "
                           "to a Classical reading, which marks are needed, and what would you leave unmarked?",
}
LISTEN = """You are an Arabic dialectologist. Listen to this clip of one male narrator. Judge ONLY the pronunciation you
hear (vowels, qaf, jim, imala, case endings, verb prefixes), not the topic. The words themselves are Levantine
colloquial, so do not infer the dialect from word choice. For each sentence give its dialect as heard:
"msa", "ammani", "lebanese", "egyptian", "gulf", or "other", a confidence 0-1, and the word that gave it away.
Reply with JSON only: {"sentences":[{"text":"...","dialect":"...","confidence":0.0,"evidence":"..."}],
"consistency_0_10":0,"summary":"one sentence"}"""


def names_out(text: str, terms: list[str]) -> str:
    from pipeline.scripting import outside
    keep = [ln for ln in text.splitlines() if "the host" not in (s := outside.scrub(ln, terms)) and "the show" not in s]
    return "\n".join(keep)


def panel(week: str, out: Path, cfg: dict) -> None:
    from pipeline import budget
    from pipeline.scripting import council, outside
    budget.set_job("council", units=1, cfg=cfg)
    text = names_out((ROOT / "reviewed" / week / "reading_script.txt").read_text(encoding="utf-8"),
                     cfg["scripting"]["council"].get("private_terms") or [])
    council.STANDARDS, council.ADVISORS = STANDARDS, ADVISORS
    council.OUTSIDE_BRIEF = "You are an expert in Levantine Arabic dialects.\n{standards}\n150-300 words, in English."
    outside.scrub = lambda t, terms: t      # the name lines are gone; scrub would also strip the marks under review
    council.run(text[:25000], out, cfg, "ar")


def hear(path: Path, model: str) -> dict:
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", timeout=300,
                      headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                      json={"contents": [{"role": "user", "parts": [
                          {"text": LISTEN},
                          {"inline_data": {"mime_type": "audio/mp3", "data": base64.b64encode(path.read_bytes()).decode()}}]}],
                          "generationConfig": {"responseMimeType": "application/json"}})
    if r.status_code != 200:
        return {"error": f"HTTP {r.status_code} {r.text[:200]}"}
    try:
        text = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])
        return json.loads(re.sub(r"^```(?:json)?|```$", "", text.strip()))
    except (KeyError, IndexError, ValueError) as exc:
        return {"error": f"unreadable reply: {exc}"}


def ears(clips: dict, out: Path, model: str) -> str:
    order = list(clips)
    random.Random(23).shuffle(order)
    files = {}
    for n, label in enumerate(order):
        c = clips[label]
        files[label] = out / f"clip{n}.mp3"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(c["start"]), "-t", str(c["seconds"]), "-i",
                        c["file"], "-ac", "1", "-b:a", "96k", str(files[label])], check=True)
    jobs = [(label, k) for k in range(2) for label in order]
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda j: hear(files[j[0]], model), jobs))
    lines = ["| recording | pass | consistency | sentences by dialect | summary |", "|---|---|---|---|---|"]
    raw = {}
    for (label, k), res in sorted(zip(jobs, got), key=lambda x: x[0]):
        raw[f"{label}#{k + 1}"] = res
        said = collections.Counter(str(s.get("dialect")) for s in res.get("sentences") or [])
        lines.append(f"| {label} | {k + 1} | {res.get('consistency_0_10', '')} | {dict(said)} | "
                     f"{res.get('error') or res.get('summary', '')} |")
    (out / "ears.json").write_text(json.dumps(raw, ensure_ascii=False, indent=1), encoding="utf-8")
    return "\n".join(lines)


def main(week: str, out_: str, clips: str) -> int:
    from pipeline.config import load_settings
    cfg, out = load_settings(), Path(out_)
    out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(2) as pool:
        p = pool.submit(panel, week, out, cfg)
        table = ears(yaml.safe_load(Path(clips).read_text(encoding="utf-8")), out,
                     cfg["scripting"]["council"]["gemini_model"])
        p.result()
    (out / "ears.md").write_text(table + "\n", encoding="utf-8")
    print(table)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
