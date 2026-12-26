"""scripts/ear_check.py: how a word was pronounced, heard without being told the wanted sound."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import ear_check  # noqa: E402


def test_the_listener_is_not_told_the_wanted_sound(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    sent = {}

    def post(url, **kw):
        sent.update(kw["json"])
        body = {"candidates": [{"content": {"parts": [{"text": '{"heard": "majma\'", "dialect": "msa"}'}]}}]}
        return SimpleNamespace(status_code=200, json=lambda: body)
    got = ear_check.hear(b"mp3", "مجمّع", "m", post=post)
    assert got["heard"] == "majma'"
    asked = sent["contents"][0]["parts"][0]["text"]
    assert "مجمّع" in asked and "mujamma" not in asked


def test_a_bad_reply_is_reported_not_raised(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    bad = ear_check.hear(b"x", "w", "m", post=lambda *a, **k: SimpleNamespace(status_code=429, text="quota"))
    assert "429" in bad["error"]
    assert ear_check.parse("not json")["error"]
