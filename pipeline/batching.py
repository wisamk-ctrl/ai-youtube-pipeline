"""Half-price Claude calls for work nobody waits on (founder 2026-12-11, quality-neutral savings).

The Message Batches API answers the same request (same model, effort, prompt and schema) at half the price, within
minutes usually and within 24 hours at worst. Used where a run can wait a few minutes: the radar's tagging, the
ranking judge's runs, the daily inbox sort and an explainer series written in lockstep. Never for calls that use
the refusal fallbacks (`fallbacks="default"`: the writer and reviewer, the director): a batch cannot carry them.

`run()` sends the calls as one batch through the guarded client (pipeline/budget.py meters it), polls it, and when
it has not ended by the site's deadline cancels it, keeps every answer that did come back, and sends the rest as
normal calls, so a slow batch never costs a run its time limit.

Structured outputs: a batch has no `messages.parse`, so `to_params()` sends the schema itself, exactly as
`parse(output_format=Model)` would (`output_config.format`), and `reply()` validates the answer with the same
Pydantic model into `.parsed_output`.

Switches (config/settings.yaml `batch:`): `enabled` for all, and `sites.<site>.enabled` / `deadline_minutes` each.

`staggered()` is the other half of the savings: calls that share a cached prefix start one first and the rest as
soon as its stream has begun, the moment its cache entry becomes readable (a cache entry is readable only once the
response that writes it starts streaming; calls sent together all pay full price).
"""
from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable

from pipeline import budget

log = logging.getLogger(__name__)

DEFAULTS: dict[str, Any] = {
    "enabled": True,
    "poll_seconds": 20,
    "cancel_grace_seconds": 90,    # after a cancel, wait this long for the batch to end so its answers are kept
    "sites": {
        "radar_extract": {"enabled": False, "deadline_minutes": 15},
        "ranking_judge": {"enabled": True, "deadline_minutes": 4},
        "inbox": {"enabled": True, "deadline_minutes": 4},
        "explainer": {"enabled": True, "deadline_minutes": 20, "total_minutes": 45},
    },
}

_sleep = time.sleep          # tests replace these two
_now = time.monotonic


def opts(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    got = (cfg if cfg is not None else budget._cfg()).get("batch") or {}
    sites = {**DEFAULTS["sites"]}
    for k, v in (got.get("sites") or {}).items():
        sites[k] = {**sites.get(k, {}), **(v or {})}
    return {**DEFAULTS, **{k: v for k, v in got.items() if k != "sites"}, "sites": sites}


def site_opts(site: str, cfg: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """The site's settings, or None when batching is off for it (`batch.enabled` or `batch.sites.<site>.enabled`)."""
    o = opts(cfg)
    s = o["sites"].get(site) or {}
    if not o.get("enabled", True) or not s.get("enabled", True):
        return None
    return {"poll_seconds": float(o["poll_seconds"]), "cancel_grace_seconds": float(o["cancel_grace_seconds"]),
            "deadline_minutes": float(s.get("deadline_minutes", 15)), **{k: v for k, v in s.items()
                                                                          if k not in ("enabled", "deadline_minutes")}}


def to_params(kwargs: dict[str, Any]) -> dict[str, Any]:
    """messages.parse/create keyword arguments → one batch request's `params`. A Pydantic `output_format` becomes
    `output_config.format` built the way the SDK's parse() builds it, so the request is the same."""
    p = {k: v for k, v in kwargs.items() if k not in ("output_format", "stream", "extra_headers", "timeout")}
    fmt = kwargs.get("output_format")
    if fmt is not None:
        import pydantic
        from anthropic import transform_schema
        schema = transform_schema(pydantic.TypeAdapter(fmt).json_schema())
        p["output_config"] = {**(kwargs.get("output_config") or {}), "format": {"type": "json_schema", "schema": schema}}
    return p


class Reply:
    """A batch answer shaped like what parse()/create() return: model, content, stop_reason, usage (the SDK's own
    object, so the meter's record of it is renamed, never doubled) and parsed_output."""

    batch = True

    def __init__(self, message: Any, fmt: Any = None):
        self.message = message
        self.id = getattr(message, "id", None)
        self.model = getattr(message, "model", None)
        self.content = list(getattr(message, "content", None) or [])
        self.stop_reason = getattr(message, "stop_reason", None)
        self.stop_details = getattr(message, "stop_details", None)
        self.usage = getattr(message, "usage", None)
        self.parsed_output = None
        if fmt is not None and self.stop_reason == "end_turn":
            text = "".join(getattr(b, "text", "") for b in self.content if getattr(b, "type", "") == "text")
            try:
                import pydantic
                self.parsed_output = pydantic.TypeAdapter(fmt).validate_json(text)
            except ValueError as exc:      # pydantic.ValidationError is a ValueError
                log.error("Batch answer did not match its schema: %s", str(exc)[:200])


def _batches_of(client: Any) -> Any:
    try:
        return client.messages.batches
    except AttributeError:
        return None


def run(client: Any, calls: dict[str, dict[str, Any]], site: str,
        normal: Callable[[dict[str, dict[str, Any]]], dict[str, Any]],
        handle: Callable[[str, Reply], Any], cfg: dict[str, Any] | None = None,
        deadline_s: float | None = None) -> dict[str, Any]:
    """{custom_id: result} for `calls` ({custom_id: parse()/create() keyword arguments}).

    With batching on for `site` and a client that has batches, the calls go as one batch and each answer goes
    through `handle(custom_id, reply)`. Anything without an answer by the deadline (not done, errored, expired) goes
    through `normal({custom_id: kwargs})`, the site's own way of making the calls one by one. Batching off, or a
    client without batches: `normal(calls)` alone, exactly as before."""
    if not calls:
        return {}
    o = site_opts(site, cfg)
    batches = _batches_of(client) if o is not None else None
    if o is None or batches is None:
        return normal(calls)
    deadline = float(deadline_s if deadline_s is not None else o["deadline_minutes"] * 60)
    if deadline <= 0:
        return normal(calls)
    fmts = {cid: kw.get("output_format") for cid, kw in calls.items()}
    reqs = [{"custom_id": cid, "params": to_params(kw)} for cid, kw in calls.items()]
    try:
        b = batches.create(requests=reqs)
    except Exception as exc:  # noqa: BLE001  a batch that cannot be sent: the calls go the normal way
        budget.reraise_billing(exc)
        log.warning("%s: the batch was not accepted (%s); normal calls instead", site, str(exc)[:200])
        return normal(calls)
    log.info("%s: batch %s, %d request(s) at the batch price; waiting up to %.0f min", site, b.id, len(reqs),
             deadline / 60)
    start, status = _now(), getattr(b, "processing_status", "")
    status = _wait(batches, b.id, status, start + deadline, o["poll_seconds"])
    if status != "ended":
        log.warning("%s: batch %s not done after %.0f min; cancelled, the rest go as normal calls", site, b.id,
                    deadline / 60)
        try:
            batches.cancel(b.id)
        except Exception as exc:  # noqa: BLE001
            budget.reraise_billing(exc)
            log.warning("%s: cancel failed: %s", site, str(exc)[:200])
        status = _wait(batches, b.id, status, _now() + o["cancel_grace_seconds"], min(o["poll_seconds"], 10.0))
    done: dict[str, Any] = {}
    if status == "ended":
        try:
            for r in batches.results(b.id):
                cid = str(getattr(r, "custom_id", ""))
                res = getattr(r, "result", None)
                if cid not in calls:
                    continue
                if getattr(res, "type", "") == "succeeded":
                    done[cid] = handle(cid, Reply(res.message, fmts.get(cid)))
                else:
                    err = getattr(getattr(res, "error", None), "error", None)
                    log.warning("%s: batch request %s %s%s", site, cid, getattr(res, "type", "?"),
                                f" ({getattr(err, 'message', '')[:160]})" if err is not None else "")
        except Exception as exc:  # noqa: BLE001  unreadable results: those calls go the normal way
            budget.reraise_billing(exc)
            log.warning("%s: batch results not read (%s)", site, str(exc)[:200])
    else:
        log.warning("%s: batch %s did not end after the cancel; its answers are not used (held at the estimate)",
                    site, b.id)
    rest = {cid: kw for cid, kw in calls.items() if cid not in done}
    if rest:
        log.info("%s: %d of %d request(s) as normal calls", site, len(rest), len(calls))
        done.update(normal(rest))
    return {cid: done[cid] for cid in calls if cid in done}


def _wait(batches: Any, batch_id: str, status: str, until: float, poll: float) -> str:
    while status != "ended" and _now() < until:
        _sleep(max(0.0, min(poll, until - _now())))
        try:
            status = getattr(batches.retrieve(batch_id), "processing_status", status)
        except Exception as exc:  # noqa: BLE001  a failed poll is retried at the next one
            budget.reraise_billing(exc)
            log.warning("batch %s: status not read (%s)", batch_id, str(exc)[:160])
    return status


def plain(client: Any, kwargs: dict[str, Any]) -> Any:
    """One normal call: parse() for a schema, else create(). A call with a large token limit streams, because the SDK
    refuses a non-streaming request that could run past ten minutes (about 21,000 tokens)."""
    m = client.messages
    if int(kwargs.get("max_tokens") or 0) > 20000 and hasattr(m, "stream"):
        with m.stream(**kwargs) as s:
            return s.get_final_message()
    return m.parse(**kwargs) if kwargs.get("output_format") is not None else m.create(**kwargs)


def staggered(client: Any, calls: dict[str, dict[str, Any]], first_wait_s: float = 300.0) -> dict[str, Any]:
    """{custom_id: response, or the exception the call raised} for calls that share a cached prefix. The first
    streams; once its first event has arrived (its cache entry is then readable) the others start together, so
    they read the cache instead of each writing it. A client without streaming (tests) makes them one by one."""
    m = client.messages
    if len(calls) <= 1 or not hasattr(m, "stream"):
        out: dict[str, Any] = {}
        for cid, kw in calls.items():
            try:
                out[cid] = plain(client, kw)
            except Exception as exc:  # noqa: BLE001  the caller decides what a failed call means
                out[cid] = exc
        return out
    started = threading.Event()

    def go(kw: dict[str, Any], first: bool) -> Any:
        try:
            with m.stream(**kw) as s:
                if first:
                    next(iter(s), None)          # message_start: the prefix is written and can be read
                    started.set()
                return s.get_final_message()
        finally:
            if first:
                started.set()                    # a failed first call must not hold the others back

    items = list(calls.items())
    with ThreadPoolExecutor(max_workers=len(items)) as pool:
        futs = {items[0][0]: pool.submit(go, items[0][1], True)}
        started.wait(first_wait_s)
        for cid, kw in items[1:]:
            futs[cid] = pool.submit(go, kw, False)
        res: dict[str, Any] = {}
        for cid, f in futs.items():
            try:
                res[cid] = f.result()
            except Exception as exc:  # noqa: BLE001
                res[cid] = exc
    return {cid: res[cid] for cid, _ in items}
