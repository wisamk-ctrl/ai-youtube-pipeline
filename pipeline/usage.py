"""
Token meter: every Claude call records its usage here, the run writes usage.json, and the
review issue shows tokens per model plus a cost from `pricing` in settings.yaml.

Prices are NOT hard-coded here: they change, and a wrong number is worse than none. They live in
`pricing.<model>` (USD per million tokens: input, output, cache_read, cache_write, cache_write_1h),
taken from platform.claude.com/docs/en/about-claude/pricing; a model with no price reports tokens only.
"""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

_calls: list[dict[str, Any]] = []
# The guarded client (pipeline/budget.py) records every call as it returns; the code that made the call then records
# the same Usage object under its own step name. That second record names the entry instead of adding one.
_seen: dict[int, tuple[Any, int]] = {}
_lock = threading.Lock()          # the radar, the judge and the critic record from several threads at once
_tag: dict[str, str | None] = {"now": None}

# A Message Batches answer (pipeline/batching.py) is billed at half the price of the same call, every token kind
# alike (input, output, cache reads and writes): platform.claude.com/docs/en/build-with-claude/batch-processing.
BATCH_PRICE_FACTOR = 0.5


def set_tag(tag: str | None) -> None:
    """Calls recorded from now on carry `tag` (an explainer episode's slug), so one run that writes several
    episodes in lockstep can still write each episode's own usage.json (`write(..., tag=slug)`)."""
    _tag["now"] = tag


def record(step: str, model: str, usage: Any, batch: bool = False, tag: str | None = None) -> None:
    """usage is the SDK's Usage object (input_tokens / output_tokens, plus cache fields when present).
    `input` here is the UNCACHED input only, as the API reports it; cache reads and writes are kept apart
    because each is billed at its own rate (and a 1-hour write costs more than a 5-minute one). `batch`: the
    call came back from a Message Batch, billed at BATCH_PRICE_FACTOR."""
    if usage is None:
        return
    with _lock:
        known = _seen.get(id(usage))
        if known is not None and known[0] is usage:
            c = _calls[known[1]]
            if not step.endswith("(unlabelled)"):
                c["step"] = step
            if tag is not None:
                c["tag"] = tag
            if batch:
                c["batch"] = True
            return
        _calls.append(entry(step, model, usage, batch=batch, tag=tag if tag is not None else _tag["now"]))
        _seen[id(usage)] = (usage, len(_calls) - 1)


def entry(step: str, model: str, usage: Any, batch: bool = False, tag: str | None = None) -> dict[str, Any]:
    """One call's tokens, as the meter keeps them."""
    g = lambda o, k: int(getattr(o, k, 0) or 0)  # noqa: E731
    write = g(usage, "cache_creation_input_tokens")
    split = getattr(usage, "cache_creation", None)
    write_1h = min(write, g(split, "ephemeral_1h_input_tokens")) if split is not None else 0
    out = {"step": step, "model": model, "input": g(usage, "input_tokens"),
           "output": g(usage, "output_tokens"), "cache_read": g(usage, "cache_read_input_tokens"),
           "cache_write": write, "cache_write_1h": write_1h}
    if batch:
        out["batch"] = True
    if tag is not None:
        out["tag"] = tag
    return out


def reset() -> None:
    with _lock:
        _calls.clear()
        _seen.clear()
        _tag["now"] = None


def _cost(c: dict[str, Any], p: dict[str, Any] | None) -> float | None:
    """One call's cost in USD, or None when a price it needs is missing. A cache READ with no price of its
    own is billed at the input price (never too low); a cache WRITE with no price gives None, because its
    real price is above the input price and a guess would understate the bill."""
    if not p or p.get("input") is None or p.get("output") is None:
        return None
    w1h = c.get("cache_write_1h", 0)
    w5m = c["cache_write"] - w1h
    if (w5m and p.get("cache_write") is None) or (w1h and p.get("cache_write_1h") is None):
        return None
    read = p["cache_read"] if p.get("cache_read") is not None else p["input"]
    usd = (c["input"] * float(p["input"]) + c["cache_read"] * float(read) + c["output"] * float(p["output"])
           + w5m * float(p.get("cache_write") or 0) + w1h * float(p.get("cache_write_1h") or 0)) / 1e6
    return usd * BATCH_PRICE_FACTOR if c.get("batch") else usd


def summary(pricing: dict[str, Any] | None = None, tag: str | None = None) -> dict[str, Any]:
    """Per model (`input` is everything sent: uncached + cache reads + cache writes), per step with its cost,
    and the run's total cost (None unless every call could be priced). With `tag`, only the calls carrying it."""
    per_model: dict[str, dict[str, int]] = {}
    steps: dict[str, dict[str, Any]] = {}
    total, priced = 0.0, True
    calls = [c for c in _calls if tag is None or c.get("tag") == tag]
    for c in calls:
        sent = c["input"] + c["cache_read"] + c["cache_write"]
        cost = _cost(c, (pricing or {}).get(c["model"]))
        cached = bool(c["cache_read"] or c["cache_write"])
        m = per_model.setdefault(c["model"], {"calls": 0, "input": 0, "output": 0})
        st = steps.setdefault(c["step"], {"calls": 0, "input": 0, "output": 0, "cache_read": 0, "cache_write": 0,
                                          "cost_usd": 0.0})
        for d in (m, st):
            d["calls"] += 1
            d["input"] += sent
            d["output"] += c["output"]
        if cached or "cache_read" in m:
            m["cache_read"] = m.get("cache_read", 0) + c["cache_read"]
            m["cache_write"] = m.get("cache_write", 0) + c["cache_write"]
        st["cache_read"] += c["cache_read"]
        st["cache_write"] += c["cache_write"]
        if c.get("batch"):
            st["batch_calls"] = st.get("batch_calls", 0) + 1
        if cost is None:
            priced, st["cost_usd"] = False, None
        else:
            total += cost
            if st["cost_usd"] is not None:
                st["cost_usd"] += cost
    for st in steps.values():
        if st["cost_usd"] is not None:
            st["cost_usd"] = round(st["cost_usd"], 4)
    return {"models": per_model, "steps": steps, "calls": list(calls),
            "cost_usd": round(total, 2) if priced and per_model else None}


def write(out_dir: Path, pricing: dict[str, Any] | None = None, tag: str | None = None) -> dict[str, Any]:
    s = summary(pricing, tag)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "usage.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    line = " · ".join(f"{m}: {v['calls']} calls, {v['input']:,} in / {v['output']:,} out" for m, v in s["models"].items())
    log.info("Usage: %s%s", line or "no model calls", f" · ≈ ${s['cost_usd']}" if s["cost_usd"] is not None else " (set pricing in settings.yaml for a cost)")
    for step, st in sorted(s["steps"].items(), key=lambda kv: -(kv[1]["cost_usd"] or 0)):
        log.info("  %s: %d calls, %s in (%s from cache) / %s out%s", step, st["calls"], f"{st['input']:,}",
                 f"{st['cache_read']:,}", f"{st['output']:,}",
                 f" · ${st['cost_usd']}" if st["cost_usd"] is not None else "")
    return s
