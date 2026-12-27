"""One data-library call to Firecrawl (Alexandria: docs.firecrawl.dev/features/alexandria), on the free plan's credits.

Used by the keyword list (Google searches a month) and the daily TikTok view counts. Pay-as-you-go is off on the
account: when the free credits run out Firecrawl refuses the call and the caller goes on without the figure."""
from __future__ import annotations

import logging
import os
from typing import Any

import requests

log = logging.getLogger(__name__)
SCRAPE = "https://api.firecrawl.dev/v2/scrape"
KEY_ENV = "FIRECRAWL_API_KEY"


def available() -> bool:
    return bool(os.environ.get(KEY_ENV, "").strip()) and not os.environ.get("NO_SPEND")


def tool(provider: str, capability: str, options: dict[str, Any], http=requests, timeout: float = 90) -> dict | None:
    """The tool's own answer, or None (no key, refused, failed): never raises, never logs the key."""
    if not available():
        return None
    try:
        r = http.post(SCRAPE, headers={"Authorization": f"Bearer {os.environ[KEY_ENV].strip()}"},
                      json={"alexandria": {"provider": provider, "capability": capability, "options": options}},
                      timeout=timeout)
        r.raise_for_status()
        first = ((r.json().get("data") or {}).get("alexandria") or [{}])[0]
        data = first.get("data")
        if not isinstance(data, dict):
            log.warning("Firecrawl %s/%s gave no data: %s", provider, capability, str(first.get("error"))[:200])
            return None
        return data
    except Exception as exc:  # noqa: BLE001 — an extra figure is never worth a failed run
        log.warning("Firecrawl %s/%s failed: %s", provider, capability, str(exc)[:200])
        return None
