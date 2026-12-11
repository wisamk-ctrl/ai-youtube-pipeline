"""What Claude costs per step (pipeline/usage.py), prompt caching on the critic, and the English script's effort."""
from pathlib import Path
from types import SimpleNamespace as NS

import yaml

from pipeline import usage
from pipeline.scripting import critic, translate

ROOT = Path(__file__).resolve().parents[1]
PRICES = {"claude-opus-5-5": {"input": 4, "output": 20, "cache_read": 0.2, "cache_write": 5, "cache_write_1h": 8}}


def test_cost_prices_cached_tokens_at_their_own_rates_and_reports_each_step():
    usage.reset()
    usage.record("critic", "claude-opus-5-5", NS(input_tokens=1000, output_tokens=2000, cache_read_input_tokens=0,
                                                 cache_creation_input_tokens=10000))
    usage.record("critic", "claude-opus-5-5", NS(input_tokens=1000, output_tokens=2000,
                                                 cache_read_input_tokens=10000, cache_creation_input_tokens=0))
    usage.record("plan", "claude-opus-5-5", NS(input_tokens=5000, output_tokens=1000))
    s = usage.summary(PRICES)
    m = s["models"]["claude-opus-5-5"]
    assert (m["calls"], m["input"], m["output"]) == (3, 27000, 5000)          # input stays the total sent
    assert (m["cache_read"], m["cache_write"]) == (10000, 10000)
    critic_cost = (2000 * 4 + 10000 * 5 + 10000 * 0.2 + 4000 * 20) / 1e6
    plan_cost = (5000 * 4 + 1000 * 20) / 1e6
    assert s["steps"]["critic"] == {"calls": 2, "input": 22000, "output": 4000, "cache_read": 10000,
                                    "cache_write": 10000, "cost_usd": round(critic_cost, 4)}
    assert s["steps"]["plan"]["cost_usd"] == round(plan_cost, 4)
    assert s["cost_usd"] == round(critic_cost + plan_cost, 2)
    usage.reset()


def test_one_hour_cache_writes_are_priced_apart_from_five_minute_ones():
    usage.reset()
    usage.record("critic", "claude-opus-5-5", NS(
        input_tokens=0, output_tokens=0, cache_creation_input_tokens=3000,
        cache_creation=NS(ephemeral_5m_input_tokens=1000, ephemeral_1h_input_tokens=2000)))
    assert usage.summary(PRICES)["steps"]["critic"]["cost_usd"] == round((1000 * 5 + 2000 * 8) / 1e6, 4)
    usage.reset()


def test_a_cache_write_with_no_price_gives_no_cost_rather_than_a_wrong_one():
    usage.reset()
    usage.record("critic", "claude-opus-5-5", NS(input_tokens=10, output_tokens=10, cache_creation_input_tokens=500))
    s = usage.summary({"claude-opus-5-5": {"input": 4, "output": 20}})
    assert s["cost_usd"] is None and s["steps"]["critic"]["cost_usd"] is None
    usage.reset()


def test_every_model_in_the_settings_has_all_five_prices():
    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    used = {cfg["scripting"]["model"], cfg["scripting"]["aux_model"], cfg["ranking"]["model"]}
    for model in used:
        p = cfg["pricing"][model]
        assert all(p.get(k) is not None for k in ("input", "output", "cache_read", "cache_write", "cache_write_1h")), model
        assert p["cache_read"] < p["input"] < p["cache_write"] < p["cache_write_1h"] < p["output"], model


class FakeMessages:
    def __init__(self, reply):
        self.reply, self.calls = reply, []

    def parse(self, **kw):
        self.calls.append(kw)
        return self.reply

    def stream(self, **kw):
        self.calls.append(kw)
        reply = self.reply

        class Ctx:
            def __enter__(self):
                return NS(get_final_message=lambda: reply)

            def __exit__(self, *a):
                return False
        return Ctx()


def test_the_critic_marks_its_brief_and_the_script_for_caching():
    """Each round scores the same script two or three times in a row: the second read comes from the cache. The brief
    is the same in every round and a reviewer pass sits between rounds, so it is kept for an hour (2026-12-11)."""
    parsed = critic.Critique(scores={a: 9 for a in critic.AXES}, defects=[], top_fixes=[], verdict="ok") \
        if "scores" in critic.Critique.model_fields else None
    reply = NS(stop_reason="end_turn", parsed_output=parsed, usage=None)
    msgs = FakeMessages(reply)
    try:
        critic.critique("نص", "guide", "claude-opus-5-5", NS(messages=msgs), rubric="rubric")
    except Exception:  # noqa: BLE001  the fake's reply shape is not under test, the request is
        pass
    kw = msgs.calls[0]
    assert isinstance(kw["system"], list) and kw["system"][-1]["cache_control"] == {"type": "ephemeral", "ttl": "1h"}
    assert "guide" in kw["system"][0]["text"] and "rubric" in kw["system"][0]["text"]
    block = kw["messages"][0]["content"][-1]
    assert block["cache_control"] == {"type": "ephemeral"} and "نص" in block["text"]


def test_the_english_script_is_written_at_the_same_effort_as_the_arabic_one():
    reply = NS(stop_reason="end_turn", content=[NS(text="Hello")], usage=None)
    msgs = FakeMessages(reply)
    translate._ask(NS(messages=msgs), "claude-opus-5-5", "sys", [{"role": "user", "content": "x"}], effort="high")
    assert msgs.calls[0]["output_config"] == {"effort": "high"}
    cfg = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))
    assert translate._effort(cfg) == cfg["scripting"]["effort"]


def test_each_short_keeps_what_its_own_script_cost(tmp_path):
    """Shorts are most of the week's model calls and recorded nothing: each one's folder now holds usage.json."""
    import json
    from pipeline import breaking

    usage.reset()
    usage.record("breaking_draft", "claude-opus-5-5", NS(input_tokens=6000, output_tokens=1500))
    usage.record("breaking_check", "claude-sonnet-5-5", NS(input_tokens=5000, output_tokens=300))
    folder = tmp_path / "reviewed" / "x"
    breaking.keep_usage(folder, PRICES | {"claude-sonnet-5-5": {"input": 2, "output": 10}})
    got = json.loads((folder / "usage.json").read_text(encoding="utf-8"))
    assert got["cost_usd"] == round((6000 * 4 + 1500 * 20 + 5000 * 2 + 300 * 10) / 1e6, 2)
    assert set(got["steps"]) == {"breaking_draft", "breaking_check"}
    assert usage.summary()["calls"] == []            # the next Short starts from zero
