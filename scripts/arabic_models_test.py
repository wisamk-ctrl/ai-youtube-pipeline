"""Blind test of Arabic models (founder 2026-12-16): the same English lines, the same instructions, three writers.

    python scripts/arabic_models_test.py llama <name> <out.json>   # a model served by llama-server on :8080
    python scripts/arabic_models_test.py claude claude <out.json>   # the show's writer model (scripting.model)

Every writer gets the show's own style guide (sections 1-3 and 5) and the same request: say this line the way the
presenter would, in Jordanian colloquial Arabic. Lines: experiments/arabic_models/lines.json.
"""

import json
import os
import re
import sys
import time
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
LINES = ROOT / "experiments" / "arabic_models" / "lines.json"


def system_prompt() -> str:
    guide = (ROOT / "config" / "style_guide.md").read_text(encoding="utf-8")
    parts = re.split(r"(?m)^## ", guide)
    keep = [p for p in parts if re.match(r"(1|2|3|5)\.", p)]
    return ("You write the Arabic edition of a YouTube explainer about AI in the Gulf. The presenter speaks "
            "Jordanian colloquial Arabic (urban Ammani), never Modern Standard Arabic. Rewrite the English line "
            "the way he would say it on camera: same facts, figures, names and attributions, nothing added or "
            "dropped. Reply with the Arabic line only, no notes, no quotation marks.\n\nThe show's style guide:\n\n## "
            + "\n## ".join(keep))


def ask_llama(system: str, line: str) -> str:
    # Jais-3 thinks before it answers, and the server's reasoning switch does not stop it. The reply is started
    # for it with an empty thinking block, so it answers straight away; the server returns the raw text.
    r = requests.post("http://127.0.0.1:8080/v1/chat/completions", timeout=900, json={
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": line},
                     {"role": "assistant", "content": "<think>\n\n</think>\n\n"}],
        "temperature": 0.3, "max_tokens": 400,
        "chat_template_kwargs": {"enable_thinking": False}})
    r.raise_for_status()
    msg = r.json()["choices"][0]["message"]
    raw = ((msg.get("content") or "") + "").strip()
    text = re.sub(r"<(ifm\|)?think>.*?</(ifm\|)?think>", "", raw, flags=re.S).strip()   # Jais-3 tags: <ifm|think>
    if re.search(r"<(ifm\|)?think>", text):   # thinking never closed: keep its start so the log shows what happened
        return "(no answer: still reasoning) " + re.split(r"<(?:ifm\|)?think>", text, 1)[1].strip()[:150]
    if not text:
        return "(no answer: empty) " + (msg.get("reasoning_content") or "")[:150]
    return text


def ask_claude(system: str, line: str, client, model: str) -> str:
    # The writer model can think before it answers; 600 tokens left some lines empty or cut off (2026-12-16).
    resp = client.messages.create(model=model, max_tokens=4000, system=system,
                                  messages=[{"role": "user", "content": line}])
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()
    if resp.stop_reason == "max_tokens" or not text:
        return f"(no answer: stopped at {resp.stop_reason}) " + text
    return text


def main(kind: str, name: str, out: Path) -> None:
    system = system_prompt()
    lines = json.loads(LINES.read_text(encoding="utf-8"))[: int(os.environ.get("LIMIT") or 999)]
    client = model = None
    if kind == "claude":
        sys.path.insert(0, str(ROOT))
        from pipeline import budget
        cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
        client, model = budget.anthropic_client(max_retries=4), cfg["scripting"]["model"]
    res = []
    for ln in lines:
        t = time.time()
        try:
            ar = ask_claude(system, ln["en"], client, model) if kind == "claude" else ask_llama(system, ln["en"])
        except Exception as exc:          # one failed line is recorded, not fatal
            ar = f"(no answer: {str(exc)[:120]})"
        res.append({"n": ln["n"], "model": name, "ar": re.sub(r"<think>.*?</think>", "", ar, flags=re.S).strip(),
                    "seconds": round(time.time() - t, 1)})
        print(f"{name} {ln['n']}: {res[-1]['seconds']} s | {res[-1]['ar'][:200]}", flush=True)
        out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")   # kept if the job times out


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], Path(sys.argv[3]))
