"""Outside readers for the review panel (founder 2026-12-13): GPT, Gemini and DeepSeek each read the script
beside the Claude council (pipeline/scripting/council.py).

Each provider runs only when its key (repo secret) AND its model (settings.yaml scripting.council.<p>_model)
are set; otherwise it is "not run", never an error. A timeout or an HTTP error is "not run" too: the panel is
advisory and must never stop a week.

Standing rule: the founder's name and the channel name never go to an outside AI tool. `scrub` replaces them
(after dropping Arabic diacritics, which would hide «كِشِّك» from a plain match) before any request is built.
"""

from __future__ import annotations

import os
import re
from typing import Any, Callable

import requests

PROVIDERS: dict[str, tuple[str, str]] = {
    "openai": ("OPENAI_API_KEY", "https://api.openai.com/v1/responses"),   # its docs list models for Responses
    "gemini": ("GEMINI_API_KEY", "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"),
    "deepseek": ("DEEPSEEK_API_KEY", "https://api.deepseek.com/chat/completions"),
}
_DIACRITICS = re.compile(r"[ً-ْٰـ]")     # harakat, superscript alef, tatweel
_SHOW_WORDS = ("ai this week", "أسبوع الذكاء الاصطناعي")


def scrub(text: str, terms: list[str]) -> str:
    """The text with the host's name → "the host" and the channel's name → "the show". Longest terms first,
    so "Wissam Kishek" goes before "Wissam"; a name already replaced is not replaced again."""
    out = _DIACRITICS.sub("", text)
    for term in sorted({t for t in terms if t}, key=len, reverse=True):
        word = "the show" if any(s in term.lower() for s in _SHOW_WORDS) else "the host"
        out = re.sub(re.escape(_DIACRITICS.sub("", term)), word, out, flags=re.IGNORECASE)
    return re.sub(r"the host(\s+the host)+", "the host", out)


def _request(provider: str, model: str, brief: str, script: str, key: str) -> tuple[str, dict, dict]:
    env, url = PROVIDERS[provider]
    if provider == "gemini":
        return (url.format(model=model), {"x-goog-api-key": key, "Content-Type": "application/json"},
                {"systemInstruction": {"parts": [{"text": brief}]},
                 "contents": [{"role": "user", "parts": [{"text": script}]}]})
    if provider == "openai":
        return (url, {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                {"model": model, "instructions": brief, "input": script})
    return (url, {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            {"model": model, "messages": [{"role": "system", "content": brief}, {"role": "user", "content": script}]})


def _text(provider: str, body: dict) -> str:
    if provider == "gemini":
        return "".join(p.get("text", "") for p in body["candidates"][0]["content"]["parts"])
    if provider == "openai":
        return "".join(c.get("text", "") for item in body["output"] if item.get("type") == "message"
                       for c in item.get("content", []) if c.get("type") == "output_text")
    return body["choices"][0]["message"]["content"]


_KEYLIKE = re.compile(r"[A-Za-z0-9_\-]{20,}")


def _error_text(resp: Any) -> str:
    """The provider's own reason (OpenAI, DeepSeek and Gemini all send {"error": {"message", "type"|"code"|"status"}}),
    so a 429 reads as "insufficient_quota" or a rate limit, not a bare number. Anything key-shaped (20+ letters,
    digits, - or _ in a row) is masked: OpenAI's wrong-key error echoes part of the key."""
    try:
        err = (resp.json() or {}).get("error") or {}
    except (ValueError, AttributeError, TypeError):
        return ""
    if not isinstance(err, dict):
        return ""
    kind = str(err.get("code") or err.get("type") or err.get("status") or "")
    msg = str(err.get("message") or "")
    text = f"{kind}: {msg}" if kind and kind not in msg else msg or kind
    return _KEYLIKE.sub("…", text).strip()[:200]


def review(provider: str, brief: str, script: str, model: str | None, timeout: int,
           post: Callable[..., Any] = requests.post) -> tuple[str, str]:
    """(review text, status). `script` must already be scrubbed. Status is "ok" or "not run: <reason>"."""
    env, _ = PROVIDERS[provider]
    key = os.environ.get(env, "")
    if not key:
        return "", f"not run: no {env}"
    if not model:
        return "", f"not run: no {provider}_model in settings"
    url, headers, body = _request(provider, model, brief, script, key)
    try:
        resp = post(url, headers=headers, json=body, timeout=timeout)
    except requests.Timeout:
        return "", "not run: timeout"
    except requests.RequestException as exc:
        return "", f"not run: {type(exc).__name__}"
    if resp.status_code != 200:
        why = _error_text(resp)
        return "", f"not run: HTTP {resp.status_code}" + (f" ({why})" if why else "")
    try:
        text = _text(provider, resp.json()).strip()
    except (KeyError, IndexError, TypeError, ValueError):
        return "", "not run: unreadable reply"
    return (text, "ok") if text else ("", "not run: empty reply")


def check(opts: dict[str, Any], post: Callable[..., Any] = requests.post) -> dict[str, str]:
    """{provider: status} for every outside reader in settings, from a one-word ping instead of a script: a cheap
    way to see that a key, a model and its credit work (council.yml check_only) before paying for a full panel."""
    timeout = min(int(opts.get("timeout_s", 120)), 60)
    return {p: review(p, "Reply with the single word OK.", "Ping.", opts.get(f"{p}_model"), timeout, post)[1]
            for p in opts.get("outside") or []}
