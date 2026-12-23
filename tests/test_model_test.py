"""The blind script test between models (scripts/model_test.py): one shared plan, one draft an arm, nothing saved."""
import base64
import gzip
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from pipeline import budget
from pipeline.scripting import critic, script_engine

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("model_test_script", ROOT / "scripts" / "model_test.py")
mt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mt)
USE = NS(input_tokens=1000, output_tokens=2000, cache_read_input_tokens=0, cache_creation_input_tokens=0)


class _Client:
    calls: list = []

    def __init__(self):
        self.messages = NS(parse=self.parse)
        self.beta = NS(messages=NS(stream=self.stream))

    def parse(self, **kw):
        _Client.calls.append(("parse", kw["model"]))
        if kw["output_format"] is script_engine.EditorialPlan:
            ids = [json.loads((ROOT / "data/ranking/2026-W51.json").read_text())["stories"][0]["items"][0]]
            from pipeline.models import NewsItem
            seg = dict(track="models", item_ids=[NewsItem.from_dict(ids[0]).id], headline_en="h", angle="a",
                       enterprise_impact="e", broll_ideas=[], approx_seconds=60)
            out = script_engine.EditorialPlan(episode_title_ar="ع", cold_open_hook_en="h", segments=[seg],
                                              quick_fire_item_ids=[], thumbnail_text_ar="ن")
        else:
            out = critic.Critique(**{a: 9 for a in critic.AXES}, worst_three=[dict(where="w", problem="p", fix="f")],
                                  verdict="v", defects=[])
        return NS(parsed_output=out, stop_reason="end_turn", usage=USE)

    def stream(self, **kw):
        _Client.calls.append(("write", kw["model"], kw["output_config"]["effort"]))
        msg = NS(content=[NS(type="text", text="[Section: س]\nمرحبا فيكم")], stop_reason="end_turn", usage=USE, model=kw["model"])

        class M:
            def __enter__(self):
                return NS(get_final_message=lambda: msg)

            def __exit__(self, *a):
                return False
        return M()


def test_each_arm_writes_once_from_one_shared_plan(monkeypatch, capsys):
    _Client.calls = []
    monkeypatch.setattr(budget, "anthropic_client", lambda **k: _Client())
    monkeypatch.setattr(budget, "set_job", lambda *a, **k: None)
    monkeypatch.setattr("sys.argv", ["x", "2026-W51", "--arms", "claude-opus-5-5:high,claude-opus-5-6:medium"])
    assert mt.main() == 0
    writes = [c[1:] for c in _Client.calls if c[0] == "write"]
    assert sorted(writes) == [("claude-opus-5-5", "high"), ("claude-opus-5-6", "medium")]
    assert [c for c in _Client.calls if c[0] == "parse"] == [("parse", "claude-opus-5-5")] * 3     # the plan, two scores
    rows = [json.loads(gzip.decompress(base64.b64decode(x.split()[1])))
            for x in capsys.readouterr().out.splitlines() if x.startswith("@@RESULT")]
    assert [r["model"] for r in rows] == ["claude-opus-5-5", "claude-opus-5-6"]
    assert all(r["script"] and r["usd"] > 0 and r["critic_min"] == 9 for r in rows)


def test_a_model_without_a_price_is_refused(monkeypatch):
    monkeypatch.setattr("sys.argv", ["x", "2026-W51", "--arms", "claude-new:high"])
    with pytest.raises(SystemExit, match="no price"):
        mt.main()
