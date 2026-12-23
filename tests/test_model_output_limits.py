"""Room to finish an answer (audit 2026-12-23): thinking counts against max_tokens, so small limits cut answers off."""
import re
from pathlib import Path
from types import SimpleNamespace as NS

from pipeline.scripting import council

ROOT = Path(__file__).resolve().parents[1]


def _client(stop, seen):
    def create(**kw):
        seen.append(kw)
        return NS(content=[NS(type="text", text="## Where the Council Agrees\nx")], stop_reason=stop, usage=None)
    return NS(messages=NS(create=create))


def test_the_council_has_room_and_says_when_it_was_cut_off():
    seen = []
    assert council._ask(_client("end_turn", seen), "m", "high", None, "p").endswith("x")
    assert seen[0]["max_tokens"] >= 16000
    assert "cut off" in council._ask(_client("max_tokens", seen), "m", "high", None, "p")


def test_no_model_call_has_a_limit_too_small_to_think_in():
    small = []
    for f in (ROOT / "pipeline").rglob("*.py"):
        for n in re.findall(r'max_tokens"?\s*[=:]\s*(\d+)', f.read_text(encoding="utf-8")):
            if 1 < int(n) < 8000:          # 1 is the billing canary
                small.append((f.name, n))
    assert small == []


def test_the_thumbnail_look_needs_no_image_library(tmp_path, monkeypatch):
    import base64
    import sys

    from pipeline.publish import packaging_check as pc
    monkeypatch.setitem(sys.modules, "PIL", None)          # as on the workflows' machines
    for raw, kind in ((b"\xff\xd8\xff\xe0jpg", "image/jpeg"), (b"\x89PNG\r\n\x1a\npng", "image/png")):
        f = tmp_path / "thumbnail.jpg"
        f.write_bytes(raw)
        src = pc._image_block(f)["source"]
        assert src["media_type"] == kind and base64.b64decode(src["data"]) == raw
