"""HeyGen ended support for its v1 and v2 API on 2026-10-31: every call goes to v3."""
import json
import re
import sys
from pathlib import Path

import pytest

from pipeline.config import load_settings
from pipeline.video import heygen_client, manual

ROOT = Path(__file__).resolve().parents[1]
VID = "0123456789abcdef0123456789abcdef"


class Reply:
    status_code, ok, text = 200, True, ""

    def __init__(self, body):
        self.body = body

    def json(self):
        return self.body

    def raise_for_status(self):
        pass


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("HEYGEN_API_KEY", "k")
    for name in ("HEYGEN_AVATAR_ID", "HEYGEN_VOICE_ID", "HEYGEN_AVATAR_TYPE"):
        monkeypatch.delenv(name, raising=False)
    return heygen_client.HeyGenClient(load_settings())


def test_no_code_calls_a_retired_heygen_endpoint():
    retired = re.compile(r"/v2/(video/|avatars|voices|avatar_group)|video_status\.get")
    files = [p for d in ("pipeline", "scripts", ".github/workflows") for p in (ROOT / d).rglob("*") if p.suffix in (".py", ".yml")]
    assert [str(p.relative_to(ROOT)) for p in files if retired.search(p.read_text(encoding="utf-8"))] == []


def test_every_chunk_is_a_scene_with_the_engine_named(client):
    body = client.build_payload(["one", "two"], "t")
    assert body["type"] == "studio" and [s["input"]["script"] for s in body["scenes"]] == ["one", "two"]
    for s in body["scenes"]:
        assert s["type"] == "avatar_video" and s["input"]["type"] == "avatar"
        assert s["input"]["engine"] == {"type": "avatar_iii"}
        assert s["input"]["avatar_id"] == client.avatar_id and s["input"]["voice_id"] == client.voice_id
        assert re.fullmatch(r"#[0-9A-Fa-f]{6}", s["input"]["background"]["color"])


def test_only_a_filmed_avatar_on_avatar_iii_is_asked_for_in_4k(client):
    assert client.build_payload(["a"], "t")["resolution"] == "1080p"      # the presenter is a photo look
    client.hcfg["avatar_type"] = "avatar"
    assert client.build_payload(["a"], "t")["resolution"] == "4k"
    client.hcfg["full_render_engine"] = "heygen-avatar-6"
    assert client.build_payload(["a"], "t")["resolution"] == "1080p"


def test_submit_and_wait_use_v3(client, monkeypatch):
    calls = []
    monkeypatch.setattr(heygen_client.spend, "guard", lambda *_: None)
    monkeypatch.setattr(heygen_client, "http_once", lambda s, m, url, **k: calls.append((m, url)) or Reply({"data": {"video_id": VID}}))
    monkeypatch.setattr(heygen_client, "http", lambda s, m, url, **k: calls.append((m, url)) or Reply(
        {"data": {"status": "completed", "video_url": "https://cdn/x.mp4"}}))
    assert client.wait(client.submit(["a"], "t")) == "https://cdn/x.mp4"
    assert calls == [("POST", "https://api.heygen.com/v3/videos"), ("GET", f"https://api.heygen.com/v3/videos/{VID}")]


def test_a_failed_render_stops_with_heygens_reason(client, monkeypatch):
    monkeypatch.setattr(heygen_client, "http", lambda *a, **k: Reply({"data": {"status": "failed", "failure_message": "bad look"}}))
    with pytest.raises(heygen_client.VideoGenerationError, match="bad look"):
        client.wait(VID)


def test_import_by_id_reads_v3(monkeypatch):
    seen = []
    monkeypatch.setattr(manual.requests, "get", lambda url, **k: seen.append(url) or Reply(
        {"data": {"status": "completed", "video_url": "https://cdn/x.mp4"}}))
    assert manual.heygen_url(VID, "k") == "https://cdn/x.mp4"
    assert seen == [f"https://api.heygen.com/v3/videos/{VID}"]
    monkeypatch.setattr(manual.requests, "get", lambda url, **k: Reply({"data": {"status": "failed", "failure_message": "bad look"}}))
    with pytest.raises(RuntimeError, match="bad look"):
        manual.heygen_url(VID, "k")


def test_the_asset_list_reads_every_page(monkeypatch, tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import heygen_assets

    def get(self, url, params=None, **_):
        p = dict(params)
        if url.endswith("/v3/avatars"):
            return Reply({"data": [{"id": "g1", "name": "Wissam", "looks_count": 2}]})
        if url.endswith("/looks") and p["ownership"] == "private":
            n = 2 if p.get("token") else 1
            return Reply({"data": [{"id": f"look{n}", "name": f"L{n}", "group_id": "g1", "avatar_type": "photo_avatar"}],
                          "has_more": n == 1, "next_token": "x" if n == 1 else None})
        if url.endswith("/voices") and p["type"] == "private":
            return Reply({"data": [{"voice_id": "v1", "name": "Wissam clean", "language": "ar", "mode": "instant"}]})
        return Reply({"data": []})
    monkeypatch.setattr(heygen_assets.requests.Session, "get", get)
    monkeypatch.setenv("HEYGEN_API_KEY", "secret-key")
    monkeypatch.chdir(tmp_path)
    heygen_assets.main()
    report = (tmp_path / "heygen_assets.md").read_text(encoding="utf-8")
    assert "`look1`" in report and "`look2`" in report and "`v1`" in report and "secret-key" not in report
    assert len(json.loads((tmp_path / "heygen_assets.json").read_text(encoding="utf-8"))["looks"]) == 2
