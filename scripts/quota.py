"""What is left on each paid service the episodes use, without spending any of it (founder 2026-11-26).

    python scripts/quota.py

ElevenLabs: characters used and left this period. HeyGen API: the API balance (separate from the web app's plan
credits, which the HeyGen connector reports). Anthropic has no balance endpoint: its usage is on the console."""
from __future__ import annotations

import os
from datetime import datetime, timezone

import requests


def elevenlabs() -> str:
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        return "ElevenLabs: no key"
    d = requests.get("https://api.elevenlabs.io/v1/user/subscription", timeout=60, headers={"xi-api-key": key}).json()
    if "character_count" not in d:
        return f"ElevenLabs: could not read the subscription ({str(d)[:200]})"
    used, limit = int(d["character_count"]), int(d["character_limit"])
    reset = d.get("next_character_count_reset_unix")
    when = datetime.fromtimestamp(reset, timezone.utc).strftime("%Y-%m-%d") if reset else "?"
    return (f"ElevenLabs ({d.get('tier', '?')}): {used:,} of {limit:,} characters used, {limit - used:,} left, "
            f"resets {when}; professional voice clones allowed: {d.get('professional_voice_limit', '?')}")


def elevenlabs_usage(days: int = 20) -> list[str]:
    """Where the ElevenLabs characters went (founder 2026-12-06: "how did we blow through 130,000?"): the usage
    stats by source and by model per day, and the generation history summed by day, model and voice."""
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        return []
    h = {"xi-api-key": key}
    end = int(datetime.now(timezone.utc).timestamp() * 1000)
    start = end - days * 86400 * 1000
    out = []
    for kind in ("model", "voice", "voice_multiplier", "api_keys", "user"):
        r = requests.get("https://api.elevenlabs.io/v1/usage/character-stats", timeout=60, headers=h,
                         params={"start_unix": start, "end_unix": end, "breakdown_type": kind, "aggregation_interval": "hour" if days <= 3 else "day"})
        if r.status_code != 200:
            out.append(f"usage by {kind}: HTTP {r.status_code} {r.text[:150]}")
            continue
        d = r.json()
        times, usage = d.get("time") or [], d.get("usage") or {}
        out.append(f"## Usage by {kind}, last {days} days")
        for name, series in usage.items():
            total = sum(series)
            if total:
                per_day = ", ".join(f"{datetime.fromtimestamp(t / 1000, timezone.utc):%m-%d %H:00} {v:,.0f}"
                                    for t, v in zip(times, series) if v)
                out.append(f"- {name}: {total:,.0f} ({per_day})")
    rows, after = [], None
    for _ in range(20):
        params = {"page_size": 1000, **({"start_after_history_item_id": after} if after else {})}
        r = requests.get("https://api.elevenlabs.io/v1/history", timeout=60, headers=h, params=params)
        if r.status_code != 200:
            out.append(f"history: HTTP {r.status_code}")
            break
        d = r.json()
        rows += d.get("history") or []
        if not d.get("has_more"):
            break
        after = d.get("last_history_item_id")
    agg: dict[tuple, list] = {}
    for x in rows:
        day = datetime.fromtimestamp(x.get("date_unix", 0), timezone.utc).strftime("%m-%d")
        k = (day, x.get("model_id"), x.get("voice_name"))
        cost = (x.get("character_count_change_to") or 0) - (x.get("character_count_change_from") or 0)
        a = agg.setdefault(k, [0, 0, 0])
        a[0] += 1
        a[1] += cost
        a[2] += len(x.get("text") or "")
    out.append(f"## Generation history ({len(rows)} items): day, model, voice: calls, credits charged, text characters")
    for k in sorted(agg):
        out.append(f"- {k[0]} {k[1]} {k[2]}: {agg[k][0]} calls, {agg[k][1]:,} credits, {agg[k][2]:,} chars of text")
    return out


def heygen_api() -> str:
    """The wallet the pipeline's key bills (GET /v3/users/me, as faces.balance reads it), with its billing type and
    the account it belongs to (2026-12-09: a $30 top-up did not reach the key; this says which account it sees)."""
    key = os.environ.get("HEYGEN_API_KEY")
    if not key:
        return "HeyGen API: no key"
    r = requests.get("https://api.heygen.com/v3/users/me", timeout=60, headers={"X-Api-Key": key, "Accept": "application/json"})
    try:
        d = (r.json() or {}).get("data") or {}
    except ValueError:
        return f"HeyGen API: HTTP {r.status_code}"
    if r.status_code != 200:
        return f"HeyGen API: HTTP {r.status_code} {str(r.text)[:200]}"
    w = d.get("wallet") or {}
    who = d.get("username") or "?"
    return (f"HeyGen API (key's account {who}, billing {d.get('billing_type', '?')}): wallet "
            f"{w.get('remaining_balance', '?')} {w.get('currency', '')} (separate from the web plan's credits)")


if __name__ == "__main__":
    import sys
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    for line in (elevenlabs(), heygen_api(), *elevenlabs_usage(days)):
        print(line)
