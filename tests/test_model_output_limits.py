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


def test_the_thumbnail_look_has_its_image_library():
    yml = (ROOT / ".github" / "workflows" / "weekly.yml").read_text(encoding="utf-8")
    for step in re.findall(r"run: \|\n((?:          .*\n)+)", yml):
        if "--look" in step:
            assert "pip install -q pillow" in step
    assert yml.count("--look ") >= 2
