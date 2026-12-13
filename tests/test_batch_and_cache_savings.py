"""Quality-neutral savings (founder 2026-12-11): Message Batches at half price for calls nobody waits on, and prompt
caching that is actually read. Same models, effort, prompts and samples; only how and when the calls are sent."""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
from pydantic import BaseModel

from pipeline import batching, budget, usage

ROOT = Path(__file__).resolve().parents[1]
PRICING = {"claude-opus-5-5": {"input": 4, "output": 20, "cache_read": 0.2, "cache_write": 5, "cache_write_1h": 8},
           "claude-haiku-5-5": {"input": 0.1, "output": 0.5, "cache_read": 0.01, "cache_write": 0.125,
                                "cache_write_1h": 0.2}}


class Out(BaseModel):
    n: int
    words: list[str]


def U(i=1000, o=100, read=0, write=0):
    return NS(input_tokens=i, output_tokens=o, cache_read_input_tokens=read, cache_creation_input_tokens=write,
              cache_creation=None)


def msg(text="", stop="end_turn", model="claude-opus-5-5", u=None):
    return NS(id="msg", model=model, content=[NS(type="text", text=text)], stop_reason=stop, stop_details=None,
              usage=u or U())


def result(cid, message=None, kind="succeeded"):
    return NS(custom_id=cid, result=NS(type=kind, message=message, error=None))


class FakeBatches:
    """A batch endpoint: `answers` {custom_id: message}; `ends_after` polls before it ends (None: never, until cancelled
    with `after_cancel` answers)."""

    def __init__(self, answers, ends_after=0, after_cancel=None):
        self.answers, self.ends_after, self.after_cancel = answers, ends_after, after_cancel
        self.created, self.polls, self.cancelled = [], 0, False

    def create(self, requests):
        self.created.append(requests)
        return NS(id="batch_1", processing_status="in_progress")

    def retrieve(self, batch_id):
        self.polls += 1
        ended = (self.ends_after is not None and self.polls > self.ends_after) or self.cancelled
        return NS(id=batch_id, processing_status="ended" if ended else "in_progress")

    def cancel(self, batch_id):
        self.cancelled = True
        if self.after_cancel is not None:
            self.answers = self.after_cancel

    def results(self, batch_id):
        for r in self.created[-1]:
            cid = r["custom_id"]
            if cid in self.answers:
                yield result(cid, self.answers[cid])
            else:
                yield result(cid, kind="canceled" if self.cancelled else "errored")


class FakeMessages:
    def __init__(self, batches=None, reply=None):
        self.calls, self._reply = [], reply or (lambda kw: msg('{"n": 1, "words": []}'))
        if batches is not None:
            self.batches = batches

    def parse(self, **kw):
        self.calls.append(kw)
        return self._reply(kw)

    create = parse


@pytest.fixture(autouse=True)
def _clock(monkeypatch):
    t = [0.0]
    monkeypatch.setattr(batching, "_now", lambda: t[0])
    monkeypatch.setattr(batching, "_sleep", lambda s: t.__setitem__(0, t[0] + max(s, 0.01)))
    # radar_extract is the runner tests' site; it is off in the settings and the defaults since 2026-12-11
    budget._STATE["cfg"] = {"pricing": PRICING, "budget": {"anthropic": {"max_usd_per_run": {"default": 5.0}}},
                            "batch": {"sites": {"radar_extract": {"enabled": True}}}}
    usage.reset()
    yield t
    usage.reset()


def kw(n=0, model="claude-opus-5-5"):
    return dict(model=model, max_tokens=16000, system="brief", output_format=Out, output_config={"effort": "medium"},
                messages=[{"role": "user", "content": f"item {n}"}])


# ── the guard ────────────────────────────────────────────────────────────────
def test_the_guarded_client_never_hands_out_the_bare_batches_object():
    raw = NS(messages=NS(batches=FakeBatches({}), parse=None), beta=NS(messages=NS(batches=FakeBatches({}))))
    g = budget.GuardedClient(raw)
    assert isinstance(g.messages.batches, budget._Batches)
    assert isinstance(g.beta.messages.batches, budget._Batches)


def test_no_code_creates_a_batch_outside_the_batch_runner():
    """Every batch goes through pipeline/batching.run, which only takes the guarded client's batches."""
    hits = []
    for f in list((ROOT / "pipeline").rglob("*.py")) + list((ROOT / "scripts").rglob("*.py")) + [ROOT / "run_pipeline.py"]:
        text = f.read_text(encoding="utf-8")
        if re.search(r"batches\.create\(", text) and f.name not in ("batching.py", "budget.py"):
            hits.append(str(f.relative_to(ROOT)))
    assert hits == []


def test_a_batch_is_checked_against_the_cap_before_it_is_sent():
    budget._STATE["cfg"]["budget"]["anthropic"]["max_usd_per_run"] = {"default": 0.0001}
    fb = FakeBatches({})
    g = budget.GuardedClient(NS(messages=NS(batches=fb)))
    with pytest.raises(budget.BudgetStop):
        g.messages.batches.create(requests=[{"custom_id": "a", "params": batching.to_params(kw())}])
    assert fb.created == []


def test_a_batch_is_held_against_the_cap_then_metered_at_half_price():
    fb = FakeBatches({"a": msg(u=U(1000, 100))})
    g = budget.GuardedClient(NS(messages=NS(batches=fb)))
    reqs = [{"custom_id": "a", "params": batching.to_params(kw())}]
    held = budget.batch_estimate(reqs)["a"]
    g.messages.batches.create(requests=reqs)
    assert budget.anthropic_held() == pytest.approx(held) and held == pytest.approx(budget.estimate(kw()) / 2)
    list(g.messages.batches.results("batch_1"))
    normal = (1000 * 4 + 100 * 20) / 1e6
    assert budget.anthropic_held() == 0 and budget.anthropic_spent() == pytest.approx(normal / 2)
    s = usage.summary(PRICING)
    assert s["cost_usd"] == pytest.approx(round(normal / 2, 2)) and s["calls"][0]["batch"] is True


def test_answers_never_read_stay_counted_in_the_ledger(tmp_path, monkeypatch):
    monkeypatch.setenv("SPEND_LEDGER_DIR", str(tmp_path))
    budget.set_job("radar-test", cfg=budget._STATE["cfg"])
    g = budget.GuardedClient(NS(messages=NS(batches=FakeBatches({}))))
    g.messages.batches.create(requests=[{"custom_id": "a", "params": batching.to_params(kw())}])
    budget.flush()
    usd = sum(json.loads(f.read_text())["usd"] for f in tmp_path.rglob("*.json"))
    assert usd == pytest.approx(round(budget.estimate(kw()) / 2, 4), abs=1e-4)


def test_the_batch_request_is_the_one_the_sdk_parse_would_send():
    """Structured outputs: a batch has no parse(), so the schema is sent as parse() sends it (checked against the SDK
    itself through a mock transport), and the answer is validated with the same Pydantic model."""
    anthropic = pytest.importorskip("anthropic")
    httpx2 = pytest.importorskip("httpx2")
    seen = {}

    def h(req):
        seen["body"] = json.loads(req.content)
        return httpx2.Response(200, json={"id": "m", "type": "message", "role": "assistant", "model": "m",
                                          "content": [{"type": "text", "text": '{"n": 2, "words": ["a"]}'}],
                                          "stop_reason": "end_turn", "stop_sequence": None,
                                          "usage": {"input_tokens": 1, "output_tokens": 1}})
    sdk = anthropic.Anthropic(api_key="k", http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(h)))
    sdk.messages.parse(**kw())
    params = batching.to_params(kw())
    assert "output_format" not in params and params["output_config"] == seen["body"]["output_config"]
    for k in ("model", "max_tokens", "system", "messages"):
        assert params[k] == seen["body"][k]
    r = batching.Reply(msg('{"n": 2, "words": ["a"]}'), Out)
    assert r.parsed_output == Out(n=2, words=["a"])
    assert batching.Reply(msg('{"n": "x"}'), Out).parsed_output is None
    assert batching.Reply(msg('{"n": 2', stop="max_tokens"), Out).parsed_output is None


# ── the runner ───────────────────────────────────────────────────────────────
def test_calls_go_as_one_batch_and_each_answer_through_the_sites_handler():
    fb = FakeBatches({"a": msg('{"n": 1, "words": []}'), "b": msg('{"n": 2, "words": []}')}, ends_after=2)
    client = budget.GuardedClient(NS(messages=FakeMessages(fb)))
    normal = []
    got = batching.run(client, {"a": kw(1), "b": kw(2)}, "radar_extract",
                       normal=lambda rest: normal.append(rest) or {}, handle=lambda k, r: r.parsed_output.n)
    assert got == {"a": 1, "b": 2} and normal == [] and fb.polls == 3
    reqs = fb.created[0]
    assert [r["custom_id"] for r in reqs] == ["a", "b"]
    assert reqs[0]["params"]["output_config"]["effort"] == "medium"
    assert reqs[0]["params"]["output_config"]["format"]["type"] == "json_schema"


def test_a_batch_not_done_by_the_deadline_is_cancelled_and_the_rest_go_as_normal_calls(_clock):
    fb = FakeBatches({}, ends_after=None, after_cancel={"a": msg('{"n": 1, "words": []}')})
    client = budget.GuardedClient(NS(messages=FakeMessages(fb)))
    sent = {}
    got = batching.run(client, {"a": kw(1), "b": kw(2)}, "radar_extract",
                       normal=lambda rest: sent.update(rest) or {k: "normal" for k in rest},
                       handle=lambda k, r: "batch", deadline_s=600)
    assert fb.cancelled and got == {"a": "batch", "b": "normal"} and list(sent) == ["b"]
    assert 600 <= _clock[0] < 600 + 120          # waited the deadline, then the cancel grace at most
    assert budget.anthropic_held() == 0          # "b" came back cancelled: nothing more is held for it


def test_a_cancelled_batch_that_never_ends_falls_back_entirely_and_stays_held():
    fb = FakeBatches({}, ends_after=None)
    fb.cancel = lambda batch_id: None             # the cancel is accepted but the batch keeps running
    client = budget.GuardedClient(NS(messages=FakeMessages(fb)))
    got = batching.run(client, {"a": kw(1)}, "inbox", normal=lambda rest: {k: "normal" for k in rest},
                       handle=lambda k, r: "batch", deadline_s=60)
    assert got == {"a": "normal"} and budget.anthropic_held() > 0


def test_switches_turn_batching_off_for_all_or_one_site():
    for cfg in ({"batch": {"enabled": False}}, {"batch": {"sites": {"inbox": {"enabled": False}}}}):
        fb = FakeBatches({})
        client = budget.GuardedClient(NS(messages=FakeMessages(fb)))
        got = batching.run(client, {"a": kw()}, "inbox", normal=lambda rest: {k: "normal" for k in rest},
                           handle=lambda k, r: "batch", cfg=cfg)
        assert got == {"a": "normal"} and fb.created == []
    assert batching.site_opts("ranking_judge", {"batch": {"sites": {"inbox": {"enabled": False}}}}) is not None
    assert batching.site_opts("radar_extract", {}) is None      # off unless the settings turn it on


def test_the_settings_carry_the_switches():
    from pipeline.config import load_settings
    o = batching.opts(load_settings())
    assert o["enabled"] is True
    assert set(o["sites"]) >= {"radar_extract", "ranking_judge", "inbox", "explainer"}
    # every deadline fits its job: the weekly job has 90 min and ingest once took 56
    assert o["sites"]["radar_extract"]["deadline_minutes"] + o["sites"]["ranking_judge"]["deadline_minutes"] <= 30


# What starts each site's calls, as the workflows' `run:` lines name it. A job reaches a site when one of its steps
# runs one of these (checked by hand 2026-12-11: scripts/inbox.py daily → inbox.sort; rank_dry.py, explainer.py and
# run_pipeline.py → rank.build → the judge; run_pipeline.py ingest → radar extract; explainer_episode → write_series).
SITE_STARTS = {
    "inbox": ["scripts/inbox.py daily"],
    "ranking_judge": ["scripts/rank_dry.py", "scripts/explainer.py", "run_pipeline.py"],
    "radar_extract": ["run_pipeline.py"],
    "explainer": ["pipeline.explainer_episode"],
}
HEADROOM_MIN = 4      # the job's setup, and the normal calls that follow a batch that ran out of time


def _jobs_reaching(site):
    """{"file.yml:job": timeout-minutes} for every workflow job with a step that starts the site's calls."""
    import yaml
    out = {}
    for wf in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        for name, job in (yaml.safe_load(wf.read_text(encoding="utf-8")).get("jobs") or {}).items():
            runs = "\n".join(str(s.get("run", "")) for s in job.get("steps") or [])
            if any(start in runs for start in SITE_STARTS[site]):
                out[f"{wf.name}:{name}"] = job.get("timeout-minutes")
    return out


def test_every_batch_deadline_fits_the_shortest_job_that_waits_on_it():
    """2026-12-11, seen only with the branches merged: inbox waited up to 45 min in a job with 10, the judge 10 min
    (plus the grace and the normal calls) in jobs with 10 and 15. A job cut off while it waits leaves the batch
    running and billed, and the spend unrecorded."""
    from pipeline.config import load_settings
    o = batching.opts(load_settings())
    assert set(SITE_STARTS) == set(o["sites"])           # a new site names what starts it, above
    for site in SITE_STARTS:
        jobs = _jobs_reaching(site)
        assert jobs and all(isinstance(t, int) for t in jobs.values()), (site, jobs)
        s = batching.site_opts(site, load_settings())
        if s is None:
            continue
        wait = float(s.get("total_minutes") or s["deadline_minutes"]) + s["cancel_grace_seconds"] / 60
        short = min(jobs, key=jobs.get)
        assert wait + HEADROOM_MIN <= jobs[short], f"{site}: waits {wait:.1f} min, {short} has {jobs[short]}"
    assert _jobs_reaching("inbox") == {"inbox.yml:daily": 10}
    assert {"rank-dry.yml:dry", "explainer.yml:draft", "weekly.yml:script"} <= set(_jobs_reaching("ranking_judge"))


def test_the_built_in_defaults_are_the_settings():
    from pipeline.config import load_settings
    got = (load_settings().get("batch") or {})
    assert got["sites"] == batching.DEFAULTS["sites"]
    assert batching.site_opts("radar_extract", load_settings()) is None     # 2.5 cents a week, up to 15 min of the script job


def test_no_credit_when_the_batch_is_sent_fails_the_run():
    class Broke(FakeBatches):
        def create(self, requests):
            raise RuntimeError("Your credit balance is too low to access the Anthropic API")
    client = budget.GuardedClient(NS(messages=FakeMessages(Broke({}))))
    with pytest.raises(RuntimeError, match="credit balance"):
        batching.run(client, {"a": kw()}, "inbox", normal=lambda rest: {}, handle=lambda k, r: None)


def test_calls_with_refusal_fallbacks_are_never_batched():
    """The writer/reviewer and the director use fallbacks="default", which a batch cannot carry."""
    for f in ("pipeline/scripting/script_engine.py", "pipeline/scripting/director.py"):
        text = (ROOT / f).read_text(encoding="utf-8")
        assert "batching" not in text, f


# ── staggered starts (the cache is readable once the first response streams) ──
class StreamingMessages:
    def __init__(self, log, reply=lambda kw: msg('{"n": 1, "words": []}')):
        self.log, self.reply, self.kws = log, reply, []

    def parse(self, **kw):           # a single call (the tie-break) goes the plain way
        self.kws.append(kw)
        self.log.append(f"parse {len(self.kws) - 1}")
        return self.reply(kw)

    def stream(self, **kw):
        self.kws.append(kw)
        n = len(self.kws) - 1
        log, reply = self.log, self.reply

        class S:
            def __enter__(s):
                log.append(f"open {n}")
                return s

            def __exit__(s, *a):
                return False

            def __iter__(s):
                time.sleep(0.05)
                log.append(f"first event {n}")
                yield NS(type="message_start")

            def get_final_message(s):
                time.sleep(0.05)
                return reply(kw)
        return S()


def test_the_other_calls_start_only_once_the_first_has_begun_streaming():
    log: list[str] = []
    m = StreamingMessages(log)
    got = batching.staggered(NS(messages=m), {"a": kw(), "b": kw(), "c": kw()})
    assert list(got) == ["a", "b", "c"] and all(not isinstance(v, Exception) for v in got.values())
    assert log.index("first event 0") < log.index("open 1") and log.index("first event 0") < log.index("open 2")


def test_a_failed_call_is_returned_not_raised():
    class M(StreamingMessages):
        def stream(self, **kw):
            if len(self.kws) == 1:
                self.kws.append(kw)
                raise RuntimeError("overloaded")
            return super().stream(**kw)
    got = batching.staggered(NS(messages=M([])), {"a": kw(), "b": kw()})
    assert isinstance(got["b"], RuntimeError) and not isinstance(got["a"], Exception)


# ── the critic ───────────────────────────────────────────────────────────────
def _critique_json(hook=9):
    from pipeline.scripting import critic
    c = critic.Critique(**{a: 9 for a in critic.AXES} | {"hook": hook}, defects=[],
                        worst_three=[critic.Fix(where="w", problem="p", fix="f")], verdict="v")
    return c.model_dump_json()


def test_critic_samples_share_one_cache_the_brief_for_an_hour_and_lint_notes_after_the_script():
    from pipeline.scripting import critic
    seq = iter([9, 6, 8])
    log: list[str] = []
    m = StreamingMessages(log, reply=lambda kw: NS(stop_reason="end_turn", usage=None, model="m", content=[],
                                                   parsed_output=critic.Critique.model_validate_json(_critique_json(next(seq)))))
    final, samples, stable = critic.consensus("[Section: a]\nنص", "guide", "RUBRIC", {"samples": 2, "max_disagreement": 1},
                                              "m", NS(messages=m), notes="LINT NOTE")
    assert [s["hook"] for s in samples] == [9, 6, 8] and final.hook == 8      # the tie-break, as before
    assert len(m.kws) == 3 and all(k == m.kws[0] for k in m.kws)              # one call: same model, effort, brief
    kw0 = m.kws[0]
    assert kw0["system"][0]["cache_control"] == {"type": "ephemeral", "ttl": "1h"}
    assert "LINT NOTE" not in kw0["system"][0]["text"] and "RUBRIC" in kw0["system"][0]["text"]
    user = kw0["messages"][0]["content"][0]
    assert user["cache_control"] == {"type": "ephemeral"} and user["text"].index("</script>") < user["text"].index("LINT NOTE")
    assert log.index("first event 0") < log.index("open 1")


def test_the_critic_brief_is_identical_from_round_to_round():
    from pipeline.scripting import critic
    a = critic.critique_request("script one", "guide", "m", "rubric", notes="note one")
    b = critic.critique_request("script two is longer", "guide", "m", "rubric", notes="")
    assert a["system"] == b["system"] and a["messages"] != b["messages"]


def test_the_engine_sends_its_lint_notes_to_the_critic_outside_the_rubric(monkeypatch):
    from pipeline.config import load_settings
    from pipeline.scripting import critic, script_engine
    seen = {}

    def fake(script, guide, rubric, ccfg, model, client, notes=""):
        seen.update(rubric=rubric, notes=notes)
        c = critic.Critique.model_validate_json(_critique_json())
        return c, [c.scores], True
    monkeypatch.setattr(critic, "consensus", fake)
    eng = script_engine.ScriptEngine(load_settings(), NS(messages=NS(), beta=NS(messages=NS())))
    eng.critique("[Section: x]\n" + "كلمة " * 30 + "\n")
    assert seen["rubric"] == eng.rubric and seen["notes"] and seen["notes"] not in seen["rubric"]


def test_the_english_critic_marks_nothing_for_the_cache():
    """One sample: a cache write there is never read."""
    from pipeline.config import load_settings
    from pipeline.scripting import translate
    kw_ = translate.critique_en_request("[Section: x]\nHello there.", load_settings())
    assert "cache_control" not in kw_["system"][0] and "cache_control" not in kw_["messages"][0]["content"][0]


def test_the_reviewer_brief_is_kept_for_an_hour():
    from pipeline.config import load_settings
    from pipeline.scripting import script_engine
    sent = []

    class S:
        def __init__(self, kw): sent.append(kw)
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def get_final_message(self):
            return NS(stop_reason="end_turn", model="m", usage=None, content=[NS(type="text", text="نص")])
    eng = script_engine.ScriptEngine(load_settings(), NS(messages=NS(), beta=NS(messages=NS(stream=lambda **kw: S(kw)))))
    eng.review("[Section: x]\nنص", [])
    eng.review("[Section: x]\nنص ثاني", [])
    assert sent[0]["system"] == sent[1]["system"]
    assert sent[0]["system"][0]["cache_control"] == {"type": "ephemeral", "ttl": "1h"}
    assert sent[0]["fallbacks"] == "default" and sent[0]["output_config"] == sent[1]["output_config"]


# ── the judge ────────────────────────────────────────────────────────────────
STORY = {"id": "s1", "title": "x", "items": [], "outlet_count": 1, "tiers": [], "published": "2026-11-20", "repeat": False}


def _judgement_json():
    from pipeline.ranking import judge as jd
    crit = jd.Criterion(score=2, reason="r")
    j = jd.StoryJudgement(story_id="s1", same_event_as="", kind="global", decision_impact=crit,
                          regional_consequence=crit, evidence=crit, tension=crit, regional_actor="",
                          new_development=True, depth=True, kill="none", decision_frame="none", short=None, summary="s")
    return jd.Judgement(stories=[j], thesis="t").model_dump_json()


def test_the_judges_runs_go_as_one_batch_with_the_shared_prompt_cached():
    from pipeline.ranking import judge as jd
    fb = FakeBatches({f"run-{k}": msg(_judgement_json()) for k in range(3)})
    client = budget.GuardedClient(NS(messages=FakeMessages(fb)))
    got, thesis, by = jd.judge([STORY], [], "claude-opus-5-5", client=client, runs=3)
    assert by == "claude-opus-5-5" and got["s1"]["judge_runs"] == 3 and thesis == "t"
    reqs = fb.created[0]
    assert len(reqs) == 3 and all(r["params"] == reqs[0]["params"] for r in reqs)
    assert reqs[0]["params"]["messages"][0]["content"][0]["cache_control"] == {"type": "ephemeral"}


def test_without_batches_the_judges_runs_read_the_cache_the_first_one_writes():
    from pipeline.ranking import judge as jd
    log: list[str] = []
    m = StreamingMessages(log, reply=lambda kw: NS(stop_reason="end_turn", usage=None, model="m", content=[],
                                                   parsed_output=jd.Judgement.model_validate_json(_judgement_json())))
    got, _, _ = jd.judge([STORY], [], "m", client=NS(messages=m), runs=3, )
    assert got["s1"]["judge_runs"] == 3 and len(m.kws) == 3
    assert all(k["messages"][0]["content"][0]["cache_control"] == {"type": "ephemeral"} for k in m.kws)
    assert all(k == m.kws[0] for k in m.kws) and log.index("first event 0") < log.index("open 1")
    assert isinstance(jd.request([STORY], [], "m")["messages"][0]["content"], str)   # one run: nothing to share


# ── the radar, the inbox ─────────────────────────────────────────────────────
def _item(n):
    from datetime import datetime, timezone

    from pipeline.models import NewsItem
    return NewsItem(source="cnbc.com", source_type="rss", title=f"Story {n}", summary="text", url=f"https://x/{n}",
                    published=datetime(2026, 11, 20, tzinfo=timezone.utc))


def test_radar_chunks_go_as_one_batch_and_late_ones_as_normal_calls(monkeypatch):
    from pipeline.radar import extract as ex
    items = [_item(n) for n in range(25)]
    chunks = [items[:10], items[10:20], items[20:]]

    def tags(chunk):
        return ex.Batch(items=[ex.ItemTags(item_id=i.id, event="other", region="us", mentions=[]) for i in chunk])
    fb = FakeBatches({"chunk-0": msg(tags(chunks[0]).model_dump_json(), model="claude-haiku-5-5"),
                      "chunk-2": msg(tags(chunks[2]).model_dump_json(), model="claude-haiku-5-5")})
    normal = []
    monkeypatch.setattr(ex, "_anthropic_batch", lambda c, o, cl: normal.append(c) or tags(c))
    client = budget.GuardedClient(NS(messages=FakeMessages(fb)))
    got = ex.extract(items, client=client, opts={"batch": 10})
    assert len(got) == 25 and len(fb.created[0]) == 3 and normal == [chunks[1]]      # chunk-1 errored in the batch
    p = fb.created[0][0]["params"]
    assert p["model"] == "claude-haiku-5-5" and p["system"] == ex.SYSTEM and "output_format" not in p


def test_the_inbox_sort_goes_as_a_batch():
    from pipeline.publish import inbox
    rows = [{"n": 1, "platform": "youtube", "author": "a", "text": "great show"}]
    answer = inbox.Batch(comments=[inbox.Sorted(n=1, kind="praise", important=False, theme="none", note="", draft="")])
    fb = FakeBatches({"sort": msg(answer.model_dump_json())})
    client = budget.GuardedClient(NS(messages=FakeMessages(fb, reply=lambda kw: pytest.fail("no normal call"))))
    got = inbox.sort_comments(rows, "claude-opus-5-5", client)
    assert got[1].kind == "praise" and len(fb.created) == 1
    assert fb.created[0][0]["params"]["system"] == inbox.SYSTEM and fb.created[0][0]["params"]["model"] == "claude-opus-5-5"


# ── the explainer series, in lockstep ────────────────────────────────────────
def test_an_explainer_series_is_written_stage_by_stage_in_batches(tmp_path, monkeypatch):
    from pipeline import explainer_episode as xe
    from pipeline.scripting import source_map
    from pipeline.scripting.translate import CritiqueEn
    for slug in ("e1", "e2"):
        (tmp_path / slug).mkdir()
        (tmp_path / slug / "items.json").write_text(json.dumps([{"id": "a", "title": "T", "source": "S",
                                                                 "url": "https://s/1", "published": "2025-01-01",
                                                                 "summary": "Fact."}]))
        (tmp_path / slug / "research.md").write_text(f"Outline of {slug}.")
    draft = "[Section: Opening]\nShort hook.\n" + "Fact. " * 40
    crit = CritiqueEn.model_validate({**{a: 9 for a in ("hook", "clarity", "pacing", "flow", "arabic", "value")},
                                      "defects": [], "worst_three": [{"where": "w", "problem": "p", "fix": "f"}],
                                      "verdict": "v"})

    class Batches(FakeBatches):
        def create(self, requests):
            self.answers = {r["custom_id"]: msg(crit.model_dump_json() if "output_config" in r["params"] else draft,
                                                u=U(100, 10)) for r in requests}
            return super().create(requests)
    fb = Batches({})
    monkeypatch.setattr(source_map, "build", lambda s, items, model, client, lang="en": ([], None))
    monkeypatch.setattr(source_map, "stats", lambda m: {"unsourced": 0, "claims": 3})
    monkeypatch.setattr(source_map, "render_md", lambda s, m, i: "# map")
    client = budget.GuardedClient(NS(messages=FakeMessages(fb)))
    cfg = {"scripting": {"model": "claude-opus-5-5", "critic": {"model": "claude-opus-5-5"}}, "pricing": PRICING,
           "batch": {"sites": {"explainer": {"deadline_minutes": 20, "total_minutes": 45}}}}
    out = xe.write_series([(s, tmp_path / s, "Series", "Next", 50) for s in ("e1", "e2")], cfg, client)
    assert set(out) == {"e1", "e2"} and all(not isinstance(v, Exception) for v in out.values())
    # stages: drafts, critiques, then revisions + critiques while problems remain (the fake draft lacks a bottom line)
    kinds = [["output_config" in r["params"] for r in reqs] for reqs in fb.created]
    assert kinds == [[False, False], [True, True]] * 2   # one revision round: the critic then scores 9 (>= 7)
    assert fb.created[0][0]["params"]["max_tokens"] == 64000 and "stream" not in fb.created[0][0]["params"]
    assert all("cache_control" not in r["params"]["system"][0] for r in fb.created[1])
    assert (tmp_path / "e1" / "script.md").exists() and (tmp_path / "e2" / "checks.md").exists()
    one = usage.summary(PRICING, tag="e1")
    assert one["calls"] and all(c["tag"] == "e1" and c.get("batch") for c in one["calls"])
    assert len(one["calls"]) == len(usage.summary(PRICING, tag="e2")["calls"]) == 4


def test_one_episode_that_cannot_be_saved_does_not_cost_the_others_their_scripts(tmp_path, monkeypatch):
    """2026-12-11: every script is paid for before the first is saved; a source map that raised on episode 1 threw
    away episodes 2 and 3 as well. Each save stands alone now, and a billing error still stops the run at once."""
    from pipeline import explainer_episode as xe
    from pipeline.scripting import source_map
    from pipeline.scripting.translate import CritiqueEn
    slugs = ("e1", "e2", "e3")
    for slug in slugs:
        (tmp_path / slug).mkdir()
        (tmp_path / slug / "items.json").write_text(json.dumps([{"id": "a", "title": "T", "source": "S",
                                                                 "url": "https://s/1", "published": "2025-01-01",
                                                                 "summary": "Fact."}]))
        (tmp_path / slug / "research.md").write_text(f"Outline of {slug}.")
    crit = CritiqueEn.model_validate({**{a: 9 for a in ("hook", "clarity", "pacing", "flow", "arabic", "value")},
                                      "defects": [], "worst_three": [{"where": "w", "problem": "p", "fix": "f"}],
                                      "verdict": "v"})

    class Batches(FakeBatches):
        def create(self, requests):
            self.answers = {r["custom_id"]: msg(crit.model_dump_json() if "output_config" in r["params"]
                                                else f"[Section: Opening]\nHook of {r['custom_id']}.\n" + "Fact. " * 40,
                                                u=U(100, 10)) for r in requests}
            return super().create(requests)
    boom: list[BaseException] = [RuntimeError("source map: no answer")]

    def build(script, items, model, client, lang="en"):
        if "Hook of e1." in script:
            raise boom[0]
        return [], None
    monkeypatch.setattr(source_map, "build", build)
    monkeypatch.setattr(source_map, "stats", lambda m: {"unsourced": 0, "claims": 3})
    monkeypatch.setattr(source_map, "render_md", lambda s, m, i: "# map")
    cfg = {"scripting": {"model": "m", "critic": {"model": "m"}}, "pricing": PRICING,
           "batch": {"sites": {"explainer": {"deadline_minutes": 20, "total_minutes": 45}}}}
    jobs = [(s, tmp_path / s, "Series", "Next", 50) for s in slugs]
    out = xe.write_series(jobs, cfg, budget.GuardedClient(NS(messages=FakeMessages(Batches({})))))
    assert out["e1"] is boom[0] and not (tmp_path / "e1" / "script.md").exists()
    for slug in ("e2", "e3"):
        assert out[slug]["claims"] == 3 and f"Hook of {slug}." in (tmp_path / slug / "script.md").read_text()
    # the run still fails at the end, naming the episode
    monkeypatch.setattr(xe, "write_series", lambda jobs, cfg: out)
    with pytest.raises(RuntimeError, match="episode.s. not written: e1: source map: no answer"):
        xe._main_lockstep(tmp_path, {"title": "Series", "episodes": [{"slug": s, "title": s} for s in slugs]},
                          list(slugs), list(slugs), {s: s for s in slugs}, cfg)


def test_a_billing_error_while_saving_an_episode_stops_the_series(tmp_path, monkeypatch):
    from pipeline import explainer_episode as xe
    (tmp_path / "e1").mkdir()
    (tmp_path / "e1" / "items.json").write_text("[]")
    (tmp_path / "e1" / "research.md").write_text("Outline.")
    stop = budget.BudgetStop("spend stopped")
    monkeypatch.setattr(xe._Lockstep, "stage", lambda self, calls, normal, handle: {
        k: {"minimum": 9} if "output_config" in kw or "output_format" in kw else "[Section: Opening]\nHook."
        for k, kw in calls.items()})
    monkeypatch.setattr(xe, "_save", lambda *a, **k: (_ for _ in ()).throw(stop))
    cfg = {"scripting": {"model": "m", "critic": {"model": "m"}},
           "explainers": {"max_revisions": 0}}
    with pytest.raises(budget.BudgetStop):
        xe.write_series([("e1", tmp_path / "e1", "Series", "Next", 50)], cfg, NS())


def test_with_batching_off_the_explainer_runs_episode_by_episode(monkeypatch, tmp_path):
    import yaml

    from pipeline import config
    from pipeline import explainer_episode as xe
    (tmp_path / "series.yaml").write_text(yaml.safe_dump({"title": "S", "episodes": [{"slug": "e1", "title": "One"}]}))
    (tmp_path / "e1").mkdir()
    seen = []
    monkeypatch.setattr(budget, "canary", lambda cfg: None)
    monkeypatch.setattr(xe, "write_episode", lambda *a, **k: seen.append("one by one") or
                        {"words": 1, "target": 1, "unsourced": 0, "claims": 0, "critic_min": 7, "open_problems": []})
    monkeypatch.setattr(xe, "_main_lockstep", lambda *a, **k: seen.append("lockstep") or 0)
    for on, want in ((False, "one by one"), (True, "lockstep")):
        base = config.load_settings()
        monkeypatch.setattr(config, "load_settings", lambda base=base, on=on: {**base, "batch": {"enabled": on}})
        seen.clear()
        assert xe.main(str(tmp_path), ["e1"]) == 0 and seen == [want]


# ── second look, visual check ────────────────────────────────────────────────
def test_second_look_marks_the_sources_only_when_several_calls_share_them():
    from pipeline.scripting import second_look as sl
    from tests.test_second_look import A1, CLAIMS, ITEMS, C, Client
    c = Client([[C(1, "supported", "will launch for government services in March 2027")],
                [C(2, "supported", "covering half of all services")], [C(3, "supported", "x", item_id=A1)],
                [C(4, "supported", "covering half of all services")]])
    sl.look(CLAIMS, ITEMS, "opus", c, batch=1)
    assert all(k["messages"][0]["content"][0]["cache_control"] == {"type": "ephemeral"} for k in c.calls)


def test_the_visual_finder_sends_its_first_group_alone(tmp_path):
    from pipeline.post import visual_check as vc
    from tests.test_visual_check import frames, recs
    order, lock, live = [], threading.Lock(), [0]

    class Cl:
        def __init__(self):
            self.messages = NS(parse=self.parse)

        def parse(self, **kw):
            with lock:
                live[0] += 1
                order.append(("start", live[0]))
            time.sleep(0.03)
            with lock:
                live[0] -= 1
                order.append(("end", live[0]))
            return NS(stop_reason="end_turn", usage=None, parsed_output=vc.Findings(shots=[]))
    vc.find(recs(), frames(tmp_path), Cl(), "sonnet", "en", batch=1, workers=4)
    assert order[0] == ("start", 1) and order[1] == ("end", 0)       # the first group finished before any other began
