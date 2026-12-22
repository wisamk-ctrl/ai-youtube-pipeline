"""Instagram reel numbers with our own Meta app's token (founder 2026-12-22: Meta's numbers on the dashboard)."""
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


class _Resp:
    def __init__(self, data):
        self._d = data

    def json(self):
        return self._d


def _channel(monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    return importlib.import_module("channel")


def test_instagram_views_are_read_with_the_own_app_token(monkeypatch):
    ch = _channel(monkeypatch)
    monkeypatch.delenv("INSTAGRAM_TOKEN", raising=False)
    monkeypatch.setenv("INSTAGRAM_GRAPH_TOKEN", "EAAtoken")
    seen = {}

    def get(url, **kw):
        seen["url"], seen["tok"] = url, kw["params"]["access_token"]
        return _Resp({"data": [{"name": "views", "values": [{"value": 120}]},
                               {"name": "likes", "values": [{"value": 4}]}]})

    monkeypatch.setattr(ch.requests, "get", get)
    assert ch.platform_stats("instagram", {"media_id": "178"}) == {"views": 120, "likes": 4}
    assert seen["url"].startswith("https://graph.facebook.com/") and seen["tok"] == "EAAtoken"


def test_the_instagram_login_token_still_uses_instagram_host(monkeypatch):
    ch = _channel(monkeypatch)
    monkeypatch.setenv("INSTAGRAM_TOKEN", "IGtoken")
    monkeypatch.setenv("INSTAGRAM_GRAPH_TOKEN", "EAAtoken")
    seen = {}

    def get(url, **kw):
        seen["url"], seen["tok"] = url, kw["params"]["access_token"]
        return _Resp({"data": []})

    monkeypatch.setattr(ch.requests, "get", get)
    assert ch.platform_stats("instagram", {"media_id": "178"}) == {}
    assert seen["url"].startswith("https://graph.instagram.com/") and seen["tok"] == "IGtoken"
