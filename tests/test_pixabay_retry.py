from pipeline.post import visual_assets as va


class _R:
    def __init__(self, code, hits=()):
        self.status_code, self.headers, self._hits = code, {"X-RateLimit-Reset": "0"}, list(hits)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)

    def json(self):
        return {"hits": self._hits}


def test_pixabay_waits_out_a_429(monkeypatch):
    calls = []
    replies = [_R(429), _R(429), _R(200, [{"id": 7, "videos": {"large": {"url": "u", "width": 1920}}}])]
    monkeypatch.setattr(va.requests, "get", lambda *a, **k: calls.append(1) or replies.pop(0))
    monkeypatch.setattr(va.time, "sleep", lambda s: None)
    out = va._pixabay("servers", "k", 3, "film")
    assert len(calls) == 3 and out[0]["id"] == "pixabay_7"
