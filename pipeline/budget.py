"""Spend guards for Claude and HeyGen (founder 2026-12-09, after the credit run-outs of 1 and 5 December on Claude and
7 to 9 December on HeyGen). Three jobs:

1. Loud failures. `is_billing_error(exc)` knows a provider's "no money" answer (Claude's HTTP 400 "credit balance is
   too low", HeyGen's HTTP 402 `insufficient_credit`, a budget stop). A catch-all that keeps a run going when a
   check cannot run must re-raise these (`reraise_billing`): 56 news-watch runs stayed green while every draft
   crashed on an empty balance. `canary()` asks the smallest model for one token at the start of a Claude job, so an
   empty balance fails the job at once with a plain message.
2. Claude budget. Every client the pipeline builds comes from `anthropic_client()`: before each call it adds an
   estimate of the call to what this run has spent (pipeline/usage.py, the token meter) and stops with `BudgetStop`
   when that passes `budget.anthropic.max_usd_per_run.<job>`, or the day's spend (the committed ledger
   data/spend/anthropic/<day>/) would pass `budget.anthropic.daily_usd`, unless ANTHROPIC_APPROVED_USD (the
   workflow input `claude_ok`) covers it. Mirrors the ElevenLabs guard (pipeline/video/eleven_tts.budget_check).
3. HeyGen budget. `heygen_preflight()` before any HeyGen spend in phase assemble (speech characters x the speech
   price + face seconds x the face price, against the API wallet, the per-run cap and the day's cap), and
   `heygen_spend()` right before every paid HeyGen call (pipeline/video/tts.speak, faces.make_face). Approval:
   HEYGEN_APPROVED_USD (the workflow input `heygen_ok`).

Message Batches (pipeline/batching.py, 2026-12-11) go through the same guard: `client.messages.batches.create`
prices every request in the batch at the batch price before anything is sent and holds that amount against the
caps until the answers are read; `results()` then meters each answer at the batch price, as a normal call is
metered. Answers never read (a batch cancelled at its deadline that had not ended) stay counted at the estimate.

Every stop fails the run and names the number to approve. Defaults cover a normal week (config/settings.yaml
`budget:`)."""
from __future__ import annotations

import atexit
import json
import logging
import math
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]

DEFAULTS: dict[str, Any] = {
    "anthropic": {"max_usd_per_run": {"default": 1.0}, "daily_usd": 15.0, "canary_model": "claude-haiku-5-5",
                  "output_guess_tokens": 4000},
    "heygen": {"max_usd_per_run": 8.0, "daily_usd": 15.0, "min_wallet_usd": 15.0, "margin": 1.25,
               "speech_usd_per_million_chars": 15.0},
}


class BudgetStop(RuntimeError):
    """A run that would spend more than allowed without the founder's OK. Nothing more was spent."""


# ── 1. Loud failures ─────────────────────────────────────────────────────────
_BILLING_MARKERS = ("credit balance is too low", "credit balance too low", "insufficient_credit",
                    "insufficient credit", "insufficient balance", "http 402", "payment required",
                    "plans & billing", "quota_exceeded")


def is_billing_error(exc: BaseException | None) -> bool:
    """True for an answer that means "no money": a budget stop, an HTTP 402, or a provider's credit message, also
    when it is the cause of the exception raised."""
    seen = 0
    while exc is not None and seen < 6:
        if isinstance(exc, BudgetStop) or type(exc).__name__ in ("BudgetStop", "WalletShort"):
            return True
        if getattr(exc, "status_code", None) == 402:
            return True
        text = str(exc).lower()
        if any(m in text for m in _BILLING_MARKERS):
            return True
        exc, seen = exc.__cause__ or exc.__context__, seen + 1
    return False


def reraise_billing(exc: BaseException) -> None:
    """Call first in a catch-all that lets the run go on: an empty balance or a budget stop must fail the run."""
    if is_billing_error(exc):
        raise exc


def billing_message(exc: BaseException, who: str | None = None) -> str:
    """One plain line for the log, error.txt and the alert."""
    if isinstance(exc, BudgetStop) or type(exc).__name__ in ("BudgetStop", "WalletShort"):
        return str(exc)
    text = str(exc)
    if who is None:
        low = text.lower()
        who = "HeyGen" if "heygen" in low else "ElevenLabs" if "elevenlabs" in low else "Claude"
    where = {"Claude": "at console.anthropic.com (Plans & Billing)", "HeyGen": "at app.heygen.com (the API wallet)",
             "ElevenLabs": "at elevenlabs.io (subscription)"}.get(who, "with the provider")
    return f"{who}: the account has no credit left ({text[:200]}). Top it up {where}, then run this again."


# ── settings and the ledger ──────────────────────────────────────────────────
_STATE: dict[str, Any] = {"job": None, "units": 1.0, "cfg": None, "heygen_usd": 0.0, "anthropic_usd": 0.0,
                          "flushed": False, "held": {}, "batch_models": {}}
_LOCK = threading.RLock()    # several threads spend at once (the radar's workers, the critic's samples)


def _cfg() -> dict[str, Any]:
    if _STATE["cfg"] is None:
        try:
            from pipeline.config import load_settings
            _STATE["cfg"] = load_settings()
        except Exception as exc:  # noqa: BLE001 — no settings: the built-in limits still hold
            log.warning("Budget: settings not readable (%s); using the built-in limits", exc)
            _STATE["cfg"] = {}
    return _STATE["cfg"]


def opts(provider: str, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    got = ((cfg if cfg is not None else _cfg()).get("budget") or {}).get(provider) or {}
    return {**DEFAULTS[provider], **got}


def set_job(job: str, units: float = 1.0, cfg: dict[str, Any] | None = None) -> None:
    """Names what this process is (news-watch, script, render, translate, explainer, inbox): it picks the per-run
    cap. `units` multiplies it (an explainer run writing three episodes gets three episodes' budget)."""
    _STATE.update(job=job, units=max(1.0, float(units)), flushed=False)
    if cfg is not None:
        _STATE["cfg"] = cfg
    if not _STATE.get("registered"):
        atexit.register(flush)
        _STATE["registered"] = True


def reset() -> None:
    """Tests: forget the job, the settings and the HeyGen spend of this process."""
    _STATE.update(job=None, units=1.0, cfg=None, heygen_usd=0.0, anthropic_usd=0.0, flushed=False, held={},
                  batch_models={})


def job() -> str:
    return str(_STATE["job"] or os.environ.get("BUDGET_JOB") or "default")


def ledger_dir() -> Path:
    return Path(os.environ.get("SPEND_LEDGER_DIR") or ROOT / "data" / "spend")


def today_spent(provider: str, now: datetime | None = None) -> float:
    """What the committed ledger says was spent today (UTC) on `provider`, by every job."""
    day = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%d")
    total = 0.0
    for f in (ledger_dir() / provider / day).glob("*.json"):
        try:
            total += float(json.loads(f.read_text(encoding="utf-8")).get("usd") or 0)
        except (OSError, ValueError):
            continue
    return total


def write_ledger(provider: str, usd: float, now: datetime | None = None, keep_days: int = 14) -> Path | None:
    """One small file per run (never a shared file two runs could both change: their pushes would conflict)."""
    if usd <= 0:
        return None
    now = now or datetime.now(timezone.utc)
    d = ledger_dir() / provider / now.strftime("%Y-%m-%d")
    d.mkdir(parents=True, exist_ok=True)
    run = os.environ.get("GITHUB_RUN_ID", "local")
    f = d / f"{job()}-{now:%H%M%S}-{run}-{os.getpid()}.json"
    f.write_text(json.dumps({"usd": round(usd, 4), "job": job(), "at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                             "run": run}) + "\n", encoding="utf-8")
    cutoff = (now.timestamp() - keep_days * 86400)
    for old in (ledger_dir() / provider).glob("*"):
        try:
            if old.is_dir() and datetime.strptime(old.name, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() < cutoff:
                for x in old.glob("*"):
                    x.unlink()
                old.rmdir()
        except (ValueError, OSError):
            continue
    return f


def flush() -> None:
    """At the end of the process: this run's spend goes into the ledger (only for a process that named its job)."""
    if not _STATE["job"] or _STATE["flushed"]:
        return
    _STATE["flushed"] = True
    try:
        write_ledger("anthropic", anthropic_spent() + anthropic_held())
        write_ledger("heygen", float(_STATE["heygen_usd"]))
    except OSError as exc:
        log.warning("Spend ledger not written: %s", exc)


def _approved(var: str) -> float:
    try:
        return float(os.environ.get(var) or 0)
    except ValueError:
        return 0.0


def _suggest(usd: float) -> str:
    return f"{math.ceil(usd * 1.25 * 10) / 10:.2f}"


# ── 2. Claude ────────────────────────────────────────────────────────────────
def anthropic_spent() -> float:
    """This run's Claude spend so far: every call through a guarded client, priced as pipeline/usage.py prices it
    (a model with no price counts nothing). Kept apart from the token meter, which a Short or an explainer episode
    resets to write its own usage.json."""
    return float(_STATE["anthropic_usd"])


def anthropic_held() -> float:
    """What batches this run sent and has not read back yet may still cost (their estimate at the batch price)."""
    with _LOCK:
        return float(sum(sum(v.values()) for v in _STATE["held"].values()))


def count_anthropic(model: str, usage_obj: Any, batch: bool = False) -> float:
    """Adds one answered call to the run's spend; returns its cost (`batch`: at the batch price)."""
    if usage_obj is None:
        return 0.0
    from pipeline import usage
    cost = usage._cost(usage.entry("", model, usage_obj, batch=batch), (_cfg().get("pricing") or {}).get(model)) or 0.0
    with _LOCK:
        _STATE["anthropic_usd"] = anthropic_spent() + cost
    return cost


def run_cap(provider: str = "anthropic") -> float:
    o = opts(provider)
    caps = o["max_usd_per_run"]
    if isinstance(caps, dict):
        cap = float(caps.get(job(), caps.get("default", DEFAULTS["anthropic"]["max_usd_per_run"]["default"])))
    else:
        cap = float(caps)
    return cap * float(_STATE["units"] if provider == "anthropic" else 1.0)


def _content_tokens(x: Any) -> int:
    """A rough count, high rather than low: 3 characters a token, an image 1,600 tokens."""
    if x is None:
        return 0
    if isinstance(x, str):
        return len(x) // 3 + 1
    if isinstance(x, (list, tuple)):
        return sum(_content_tokens(i) for i in x)
    if isinstance(x, dict):
        if x.get("type") in ("image", "document"):
            return 1600
        return sum(_content_tokens(v) for k, v in x.items() if k not in ("type", "cache_control", "role"))
    return len(str(x)) // 3 + 1


def estimate(kwargs: dict[str, Any]) -> float:
    """The cost of one call before it is made: its input, and the output it may write (up to
    `output_guess_tokens`; thinking counts as output)."""
    model = str(kwargs.get("model") or "")
    p = (_cfg().get("pricing") or {}).get(model) or {}
    if not p:
        return 0.0
    tin = _content_tokens(kwargs.get("system")) + _content_tokens(kwargs.get("messages"))
    tout = min(int(kwargs.get("max_tokens") or 4000), int(opts("anthropic")["output_guess_tokens"]))
    return (tin * float(p.get("input") or 0) + tout * float(p.get("output") or 0)) / 1e6


def check_anthropic(next_usd: float, now: datetime | None = None) -> None:
    """Before a Claude call (or a batch of them): stop when this run's spend, plus what its batches still out may
    cost, plus the call passes what is allowed."""
    spent = anthropic_spent() + anthropic_held()
    need = spent + max(0.0, next_usd)
    o = opts("anthropic")
    cap, ok, daily = run_cap(), _approved("ANTHROPIC_APPROVED_USD"), float(o["daily_usd"])
    why = []
    if need > max(cap, ok):
        why.append(f"more than the ${cap:.2f} a {job()} run may spend without approval")
    today = today_spent("anthropic", now)
    if today + need > daily and need > ok:
        why.append(f"today's Claude spend would reach ${today + need:.2f}, over the ${daily:.2f} daily limit")
    if why:
        raise BudgetStop(f"Claude budget: this {job()} run has spent ${spent:.2f} and the next call needs about "
                         f"${next_usd:.2f}; " + "; ".join(why) + ". The call was not made. To go ahead, run it "
                         f"again with claude_ok={_suggest(need)} (ANTHROPIC_APPROVED_USD).")


class _Stream:
    def __init__(self, mgr, model: str):
        self._mgr, self._model, self._stream = mgr, model, None

    def __enter__(self):
        self._stream = self._mgr.__enter__()
        return _StreamProxy(self._stream, self._model)

    def __exit__(self, *a):
        return self._mgr.__exit__(*a)


class _StreamProxy:
    def __init__(self, stream, model: str):
        self._s, self._model = stream, model

    def get_final_message(self, *a, **k):
        msg = self._s.get_final_message(*a, **k)
        _record(self._model, msg)
        return msg

    def __getattr__(self, name):
        return getattr(self._s, name)

    def __iter__(self):
        return iter(self._s)


def _record(model: str, resp: Any, batch: bool = False) -> None:
    from pipeline import usage
    m = str(getattr(resp, "model", None) or model)
    count_anthropic(m, getattr(resp, "usage", None), batch=batch)
    usage.record(f"{job()} (unlabelled)", m, getattr(resp, "usage", None), batch=batch)


def batch_estimate(requests: list[dict[str, Any]]) -> dict[str, float]:
    """{custom_id: what the request may cost at the batch price}, estimated exactly as a normal call is."""
    from pipeline import usage
    return {str(r["custom_id"]): estimate(dict(r["params"])) * usage.BATCH_PRICE_FACTOR for r in requests}


class _Batches:
    """client.messages.batches with the guard: create is checked against the caps like a call, and each answer
    read through results() is metered at the batch price."""

    def __init__(self, batches):
        self._b = batches

    def create(self, **kwargs):
        reqs = [dict(r) for r in (kwargs.get("requests") or [])]
        each = batch_estimate(reqs)
        check_anthropic(sum(each.values()))
        try:
            b = self._b.create(**{**kwargs, "requests": reqs})
        except Exception as exc:
            if is_billing_error(exc):
                log.error("%s", billing_message(exc))
            raise
        with _LOCK:
            _STATE["held"][str(b.id)] = each
            _STATE["batch_models"][str(b.id)] = {str(r["custom_id"]): str(dict(r["params"]).get("model") or "")
                                                 for r in reqs}
        return b

    def results(self, batch_id, *a, **k):
        bid = str(batch_id)
        for r in self._b.results(batch_id, *a, **k):
            cid = str(getattr(r, "custom_id", ""))
            res = getattr(r, "result", None)
            if getattr(res, "type", "") == "succeeded":
                with _LOCK:
                    model = (_STATE["batch_models"].get(bid) or {}).get(cid, "")
                _record(model, res.message, batch=True)
            with _LOCK:      # answered, errored, cancelled or expired: no longer an unknown
                (_STATE["held"].get(bid) or {}).pop(cid, None)
                if bid in _STATE["held"] and not _STATE["held"][bid]:
                    del _STATE["held"][bid]
            yield r

    def __getattr__(self, name):
        return getattr(self._b, name)


class _Messages:
    def __init__(self, messages):
        self._m = messages

    def _go(self, name: str, kwargs: dict[str, Any]):
        check_anthropic(estimate(kwargs))
        try:
            resp = getattr(self._m, name)(**kwargs)
        except Exception as exc:
            if is_billing_error(exc):
                log.error("%s", billing_message(exc))
            raise
        _record(str(kwargs.get("model") or ""), resp)
        return resp

    def create(self, **kwargs):
        return self._go("create", kwargs)

    def parse(self, **kwargs):
        return self._go("parse", kwargs)

    def stream(self, **kwargs):
        check_anthropic(estimate(kwargs))
        return _Stream(self._m.stream(**kwargs), str(kwargs.get("model") or ""))

    @property
    def batches(self) -> _Batches:
        """Never the bare SDK object: a batch is guarded and metered like the calls it holds."""
        return _Batches(self._m.batches)

    def __getattr__(self, name):
        return getattr(self._m, name)


class _Beta:
    def __init__(self, beta):
        self._b = beta
        self.messages = _Messages(beta.messages)

    def __getattr__(self, name):
        return getattr(self._b, name)


class GuardedClient:
    """anthropic.Anthropic with the budget check before every call and the meter after it."""

    def __init__(self, client):
        self._c = client
        self.messages = _Messages(client.messages)
        if getattr(client, "beta", None) is not None:
            self.beta = _Beta(client.beta)

    def __getattr__(self, name):
        return getattr(self._c, name)


def anthropic_client(**kwargs) -> GuardedClient:
    """The only way the pipeline builds a Claude client (kwargs as for anthropic.Anthropic)."""
    import anthropic
    return GuardedClient(anthropic.Anthropic(**kwargs))


def canary(cfg: dict[str, Any] | None = None, client=None) -> None:
    """One token from the smallest model before a Claude job starts. An empty balance stops the job here, with a
    plain message (SystemExit); any other trouble (an outage) is only logged: the job's own calls will say."""
    if client is None and not os.environ.get("ANTHROPIC_API_KEY"):
        return
    model = str(opts("anthropic", cfg)["canary_model"])
    try:
        if client is None:
            import anthropic
            client = anthropic.Anthropic(max_retries=2)
        r = client.messages.create(model=model, max_tokens=1, messages=[{"role": "user", "content": "ok"}])
        from pipeline import usage
        usage.record("canary", model, getattr(r, "usage", None))
    except Exception as exc:  # noqa: BLE001
        if is_billing_error(exc):
            raise SystemExit(billing_message(exc)) from exc
        log.warning("Claude canary did not answer (%s); carrying on", str(exc)[:200])


def canary_problem(cfg: dict[str, Any] | None = None, client=None) -> str | None:
    """For the daily health check: None when Claude answers, else the problem in a line."""
    try:
        canary(cfg, client)
    except SystemExit as exc:
        return str(exc.code)
    return None


# ── 3. HeyGen ────────────────────────────────────────────────────────────────
def heygen_speech_usd(chars: int, cfg: dict[str, Any] | None = None) -> float:
    return chars * float(opts("heygen", cfg)["speech_usd_per_million_chars"]) / 1e6


def heygen_spent() -> float:
    return float(_STATE["heygen_usd"])


def check_heygen(usd: float, wallet: float | None = None, now: datetime | None = None, what: str = "this run") -> None:
    """Stop when `usd` more would pass the per-run cap, the day's cap, or (when given) the wallet with its margin."""
    o = opts("heygen")
    need = heygen_spent() + max(0.0, usd)
    cap, ok, daily = float(o["max_usd_per_run"]), _approved("HEYGEN_APPROVED_USD"), float(o["daily_usd"])
    why = []
    if wallet is not None and usd * float(o["margin"]) > wallet:
        why.append(f"the API wallet holds ${wallet:.2f}, under the ${usd * float(o['margin']):.2f} it must hold "
                   f"(the cost x {float(o['margin']):g}); top it up at app.heygen.com")
    if need > max(cap, ok):
        why.append(f"more than the ${cap:.2f} a run may spend without approval")
    today = today_spent("heygen", now)
    if today + need > daily and need > ok:
        why.append(f"today's HeyGen spend would reach ${today + need:.2f}, over the ${daily:.2f} daily limit")
    if why:
        raise BudgetStop(f"HeyGen budget: {what} needs about ${usd:.2f} (this run ${need:.2f} in all); "
                         + "; ".join(why) + ". Nothing was spent on it. To go ahead, run it again with "
                         f"heygen_ok={_suggest(need)} (HEYGEN_APPROVED_USD).")


def heygen_spend(usd: float, what: str) -> None:
    """Right before a paid HeyGen call: check, then count it as spent."""
    check_heygen(usd, what=what)
    _STATE["heygen_usd"] = heygen_spent() + max(0.0, usd)


def heygen_preflight(speech_chars: int, face_seconds: float, cfg: dict[str, Any], key: str | None,
                     balance_fn: Callable[[str], float | None] | None = None, week: str | None = None) -> float:
    """Before any HeyGen spend in a render: the whole run's estimate against the wallet and both caps. Returns it."""
    from pipeline.video import faces
    speech = heygen_speech_usd(speech_chars, cfg)
    face = faces.cost(face_seconds, cfg, week) if face_seconds > 0 else 0.0
    usd = speech + face
    if usd <= 0:
        log.info("HeyGen budget: nothing new to buy (every line and face clip kept)")
        return 0.0
    wallet = None
    if key:
        try:
            wallet = (balance_fn or faces.balance)(key)
        except Exception as exc:  # noqa: BLE001 — unknown wallet: the caps still hold
            log.warning("HeyGen wallet not readable (%s)", str(exc)[:160])
    log.info("HeyGen budget: %s characters of speech ($%.2f) + %.1f s of face clips ($%.2f) = $%.2f; wallet %s; "
             "today so far $%.2f", f"{speech_chars:,}", speech, face_seconds, face, usd,
             f"${wallet:.2f}" if wallet is not None else "?", today_spent("heygen"))
    check_heygen(usd, wallet=wallet, what="this render")
    return usd

