from pathlib import Path

import requests

from pipeline.video import common


class _Resp:
    def __init__(self, data: bytes):
        self.data = data

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size):
        yield self.data


def test_download_retries_a_dropped_connection(tmp_path: Path, monkeypatch):
    calls = []

    def fake_get(url, stream, timeout):
        calls.append(url)
        if len(calls) == 1:
            raise requests.ConnectionError("Connection reset by peer")
        return _Resp(b"ok")

    monkeypatch.setattr(common.requests, "get", fake_get)
    monkeypatch.setattr(common.time, "sleep", lambda s: None)
    out = common.download("https://x/a.mp4", tmp_path / "a.mp4")
    assert out.read_bytes() == b"ok" and len(calls) == 2


def test_download_gives_up_after_its_tries(tmp_path: Path, monkeypatch):
    def fake_get(url, stream, timeout):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(common.requests, "get", fake_get)
    monkeypatch.setattr(common.time, "sleep", lambda s: None)
    try:
        common.download("https://x/a.mp4", tmp_path / "a.mp4", tries=2)
    except requests.ConnectionError:
        assert not (tmp_path / "a.mp4").exists()
    else:
        raise AssertionError("expected a ConnectionError")
