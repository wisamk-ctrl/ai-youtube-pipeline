"""Spend guards (founder 2026-12-09, after Claude's credit ran out on 1 and 5 December and HeyGen's API wallet on 7 to
9 December): loud failures, never paying twice for voice or faces, budget caps on Claude and HeyGen, HeyGen speech
sentence by sentence, and the smaller fixes (director cache, usage logs, a breaking story recorded before it is paid)."""
import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from pipeline import budget, usage
from pipeline.video import eleven_tts, faces, store, tts

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows"


class CreditError(Exception):
    """What the Anthropic SDK raises on an empty balance (anthropic.BadRequestError, HTTP 400)."""
    status_code = 400

    def __str__(self):
        return ("Error code: 400 - {'type': 'error', 'error': {'type': 'invalid_request_error', 'message': 'Your "
                "credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade or "
                "purchase credits.'}}")


def use(i=1000, o=100):
    return SimpleNamespace(input_tokens=i, output_tokens=o, cache_read_input_tokens=0, cache_creation_input_tokens=0)


@pytest.fixture(autouse=True)
def _fresh_meter():
    usage.reset()
    yield
    usage.reset()


# ── 1. Loud failures ─────────────────────────────────────────────────────────
def _steps(doc):
    for job in (doc.get("jobs") or {}).values():
        for st in job.get("steps") or []:
            yield st


def test_every_workflow_runs_its_steps_with_pipefail():
    """2026-12-09: `python scripts/breaking.py | tee breaking.log` without pipefail kept 56 news-watch runs green."""
    for f in sorted(WF.glob("*.yml")):
        doc = yaml.safe_load(f.read_text(encoding="utf-8"))
        assert (doc.get("defaults") or {}).get("run", {}).get("shell") == "bash", \
            f"{f.name}: add `defaults: run: shell: bash` (GitHub runs an explicit bash as `bash -eo pipefail`)"
        for st in _steps(doc):
            assert str(st.get("shell", "bash")).startswith("bash"), f"{f.name}: a step overrides the shell"
            run = str(st.get("run") or "")
            # grep -q stops reading at its first match; under pipefail the writer dies of SIGPIPE and the test fails
            assert not re.search(r"\|\s*grep\s+-\w*q", run), f"{f.name}: `| grep -q` under pipefail; use `>/dev/null`"


def test_news_watch_keeps_the_tried_stories_and_fails_on_a_late_spend_problem():
    doc = yaml.safe_load((WF / "news-watch.yml").read_text(encoding="utf-8"))
    steps = {s.get("name", ""): s for s in _steps(doc)}
    assert steps["Remember the stories already tried"]["if"].startswith("always()")
    assert "breaking_error.txt" in steps["Fail on a spend problem met after the draft"]["run"]
    assert "ANTHROPIC_APPROVED_USD" in json.dumps(doc)


@pytest.mark.parametrize("exc", [
    CreditError(),
    RuntimeError("HeyGen speech: HTTP 402: {\"error\": {\"code\": \"insufficient_credit\"}}"),
    RuntimeError("HeyGen face clip: HTTP 402: insufficient_credit"),
    budget.BudgetStop("over the cap"),
    eleven_tts.BudgetStop("ElevenLabs: too many"),
    faces.WalletShort("the wallet holds $0.02"),
])
def test_billing_errors_are_recognised(exc):
    assert budget.is_billing_error(exc)
    with pytest.raises(type(exc)):
        budget.reraise_billing(exc)


def test_other_errors_are_not_billing_errors():
    for exc in (RuntimeError("HTTP 500"), TimeoutError("read timed out"), ValueError("bad json")):
        assert not budget.is_billing_error(exc)
        budget.reraise_billing(exc)          # returns: the catch-all goes on as before
    wrapped = RuntimeError("the critic crashed")
    wrapped.__cause__ = CreditError()
    assert budget.is_billing_error(wrapped)  # the cause counts


class Raising:
    def __init__(self, exc):
        self.exc = exc
        self.messages = SimpleNamespace(parse=self._raise, create=self._raise, stream=self._raise)

    def _raise(self, **kw):
        raise self.exc


def test_the_checks_that_may_not_run_still_fail_on_an_empty_balance(tmp_path):
    from pipeline.post import visual_check
    from pipeline.ranking import judge
    from pipeline.scripting import director, rules
    r = [rules.Rule(id="R1", title="t", text="x")] if hasattr(rules, "Rule") else []
    # an outage: each check reports that it did not run, as before
    assert not rules.check("s", r, "m", Raising(RuntimeError("HTTP 500")), "en").ran or not r
    assert judge.model_judge([], [], "m", Raising(RuntimeError("HTTP 500"))) == ({}, "")
    assert director.direct("كلام.", [], {"scripting": {"model": "m"}, "visuals": {}},
                           client=Raising(RuntimeError("HTTP 500"))) == director.auto_direct("كلام.")
    frame = tmp_path / "f.jpg"
    frame.write_bytes(b"\xff\xd8\xff")
    rec = [{"n": 1, "kind": "stock", "mode": "", "seconds": 2.0, "payload": "x", "line": "x", "notes": []}]
    assert visual_check.find(rec, {1: frame}, Raising(RuntimeError("HTTP 500")), "m", "en")[1] == [1]
    # no credit: every one of them fails the run
    if r:
        with pytest.raises(CreditError):
            rules.check("s", r, "m", Raising(CreditError()), "en")
    with pytest.raises(CreditError):
        judge.model_judge([], [], "m", Raising(CreditError()))
    with pytest.raises(CreditError):
        director.direct("كلام.", [], {"scripting": {"model": "m"}, "visuals": {}}, client=Raising(CreditError()))
    with pytest.raises(CreditError):
        visual_check.find(rec, {1: frame}, Raising(CreditError()), "m", "en")


def test_the_canary_stops_a_job_with_a_plain_message_on_an_empty_balance():
    with pytest.raises(SystemExit, match="no credit left.*console.anthropic.com"):
        budget.canary({}, client=Raising(CreditError()))
    budget.canary({}, client=Raising(RuntimeError("HTTP 529 overloaded")))   # an outage is only logged
    seen = []
    ok = SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: seen.append(kw) or SimpleNamespace(usage=use(8, 1))))
    budget.canary({}, client=ok)
    assert seen[0]["max_tokens"] == 1 and seen[0]["model"] == "claude-haiku-5-5"
    assert budget.canary_problem({}, client=Raising(CreditError())).startswith("Claude: the account has no credit left")
    assert budget.canary_problem({}, client=ok) is None


def test_the_canary_uses_the_smallest_model_in_settings():
    from pipeline.config import load_settings
    cfg = load_settings()
    assert budget.opts("anthropic", cfg)["canary_model"] == cfg["radar"]["extraction"]["model"] == "claude-haiku-5-5"


def test_health_floor_matches_the_lessons():
    from pipeline.config import load_settings
    cfg = load_settings()
    assert cfg["health"]["heygen_min_usd"] == 15 == cfg["budget"]["heygen"]["min_wallet_usd"]


# ── 3. Claude budget ─────────────────────────────────────────────────────────
class Msgs:
    def __init__(self, u=None):
        self.calls, self.u = [], u or use(100_000, 10_000)   # $0.40 in + $0.20 out at the priced rates

    def create(self, **kw):
        self.calls.append(kw)
        return SimpleNamespace(usage=self.u, model=kw["model"], content=[])

    parse = create

    def stream(self, **kw):
        outer = self

        class Mgr:
            def __enter__(self):
                outer.calls.append(kw)
                return SimpleNamespace(get_final_message=lambda: SimpleNamespace(usage=use(1000, 1000), model=kw["model"]))

            def __exit__(self, *a):
                return False
        return Mgr()


def guarded(msgs):
    return budget.GuardedClient(SimpleNamespace(messages=msgs, beta=SimpleNamespace(messages=msgs)))


def test_a_run_stops_before_the_call_that_would_pass_its_cap(monkeypatch):
    from pipeline.config import load_settings
    cfg = json.loads(json.dumps(load_settings()["budget"], default=str))
    cfg["anthropic"]["max_usd_per_run"]["news-watch"] = 0.50     # its own cap: raising the real one must not change this test
    budget.set_job("news-watch", cfg={"budget": cfg})
    c, m = Msgs(), None
    m = guarded(c := Msgs())
    m.messages.create(model="claude-opus-5-5", max_tokens=4000, messages=[{"role": "user", "content": "hi"}])
    assert budget.anthropic_spent() == pytest.approx(0.60)
    with pytest.raises(budget.BudgetStop, match=r"claude_ok=") as e:
        m.messages.parse(model="claude-opus-5-5", max_tokens=4000, messages=[{"role": "user", "content": "hi"}])
    assert len(c.calls) == 1 and "news-watch" in str(e.value) and "0.50" in str(e.value)
    monkeypatch.setenv("ANTHROPIC_APPROVED_USD", "2")      # the founder's claude_ok
    m.messages.parse(model="claude-opus-5-5", max_tokens=4000, messages=[{"role": "user", "content": "hi"}])
    assert len(c.calls) == 2


def test_the_day_counts_every_run_in_the_ledger(monkeypatch):
    budget.set_job("script")
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    d = budget.ledger_dir() / "anthropic" / day
    d.mkdir(parents=True)
    (d / "news-watch-1.json").write_text(json.dumps({"usd": 14.95}))
    m = guarded(Msgs())
    with pytest.raises(budget.BudgetStop, match="daily limit"):
        m.messages.create(model="claude-opus-5-5", max_tokens=4000, messages=[{"role": "user", "content": "hi"}])
    monkeypatch.setenv("ANTHROPIC_APPROVED_USD", "1")
    m.messages.create(model="claude-opus-5-5", max_tokens=4000, messages=[{"role": "user", "content": "hi"}])


def test_each_run_leaves_one_ledger_line_that_the_day_adds_up():
    budget.set_job("render")
    budget.count_anthropic("claude-opus-5-5", use(100_000, 0))           # $0.40
    budget.heygen_spend(1.5, "faces")
    budget.flush()
    assert budget.today_spent("anthropic") == pytest.approx(0.40)
    assert budget.today_spent("heygen") == pytest.approx(1.5)
    files = list((budget.ledger_dir() / "anthropic").rglob("*.json"))
    assert len(files) == 1 and files[0].name.startswith("render-")
    old = budget.ledger_dir() / "anthropic" / "2020-01-01"
    old.mkdir()
    (old / "x.json").write_text("{}")
    budget.write_ledger("anthropic", 0.1)
    assert not old.exists()                                              # two weeks are kept


def test_a_stream_is_counted_and_the_callers_step_name_kept():
    budget.set_job("render")
    m = guarded(Msgs())
    with m.messages.stream(model="claude-sonnet-5-5", max_tokens=64000, messages=[{"role": "user", "content": "x"}]) as s:
        msg = s.get_final_message()
    usage.record("director", "claude-sonnet-5-5", msg.usage)                # the caller's own record names the call
    assert [c["step"] for c in usage._calls] == ["director"]
    assert budget.anthropic_spent() == pytest.approx((1000 * 2 + 1000 * 10) / 1e6)


def test_an_image_counts_as_an_image_not_as_its_bytes():
    budget.set_job("render")
    big = {"type": "image", "source": {"type": "base64", "data": "A" * 2_000_000}}
    est = budget.estimate({"model": "claude-sonnet-5-5", "max_tokens": 16000,
                           "messages": [{"role": "user", "content": [big] * 16}]})
    assert est < 0.2                                                     # 16 frames: ~25,600 tokens, not 10 million


def test_every_claude_client_the_pipeline_builds_is_guarded():
    hits = []
    for f in list((ROOT / "pipeline").rglob("*.py")) + list((ROOT / "scripts").glob("*.py")) + [ROOT / "run_pipeline.py"]:
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if "anthropic.Anthropic(" in line and f.name != "budget.py":
                hits.append(f"{f.relative_to(ROOT)}:{n}")
    assert not hits, f"build clients with budget.anthropic_client(): {hits}"


def test_the_default_limits_do_not_stop_a_normal_week():
    from pipeline.config import load_settings
    b = load_settings()["budget"]
    a, h = b["anthropic"], b["heygen"]
    costs = {}
    for f in (ROOT / "reviewed").glob("*-brk-*/usage.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        if d.get("cost_usd") is not None:
            kind = "ar" if f.parent.name.endswith("-ar") else "en"
            costs[kind] = max(costs.get(kind, 0), d["cost_usd"])
    assert a["max_usd_per_run"]["news-watch"] >= costs.get("en", 0) + costs.get("ar", 0)   # a Short and its twin
    assert a["max_usd_per_run"]["script"] > 8                     # the script run costs about $5 to $8
    assert a["daily_usd"] >= a["max_usd_per_run"]["script"] + a["max_usd_per_run"]["news-watch"] * 4
    faces_one_language = 54 * 0.10                                # ~54 s on Avatar 6 at $0.10/s
    assert h["max_usd_per_run"] >= faces_one_language + 0.5
    assert h["daily_usd"] >= 2 * (faces_one_language + 0.25)      # both editions on one day


# ── 3. HeyGen budget ─────────────────────────────────────────────────────────
def test_heygen_preflight_checks_wallet_run_cap_and_day(monkeypatch):
    cfg = {"video": {"heygen": {"face_usd_per_second": 0.10}}}
    budget.set_job("render", cfg=cfg)
    assert budget.heygen_preflight(15_000, 54, cfg, "k", balance_fn=lambda k: 50.0) == pytest.approx(0.225 + 5.4)
    with pytest.raises(budget.BudgetStop, match="wallet holds \\$1.00"):
        budget.heygen_preflight(15_000, 54, cfg, "k", balance_fn=lambda k: 1.0)
    with pytest.raises(budget.BudgetStop, match="heygen_ok=") as e:
        budget.heygen_preflight(15_000, 120, cfg, "k", balance_fn=lambda k: 50.0)        # $12.23 > $8
    assert "Nothing was spent" in str(e.value)
    monkeypatch.setenv("HEYGEN_APPROVED_USD", "13")
    budget.heygen_preflight(15_000, 120, cfg, "k", balance_fn=lambda k: 50.0)
    assert budget.heygen_preflight(0, 0, cfg, "k", balance_fn=lambda k: 0.0) == 0.0       # nothing to buy: no stop


def test_heygen_speech_stops_before_the_request_once_the_run_is_over_its_cap():
    budget.set_job("render", cfg={"budget": {"heygen": {"max_usd_per_run": 0.001}}})

    class NoHttp:
        def post(self, *a, **k):
            raise AssertionError("a request was sent")
    with pytest.raises(budget.BudgetStop):
        tts.speak("x" * 100, "v", "en", "k", http=NoHttp(), sleep=lambda s: None)    # 100 chars = $0.0015


def test_a_face_clip_is_counted_before_it_is_bought(tmp_path):
    budget.set_job("render", cfg={"budget": {"heygen": {"max_usd_per_run": 0.3}}})   # the clip: 10 s x $0.04
    p = tmp_path / "2026-W50" / "voice.yaml"
    p.parent.mkdir()
    p.write_text(yaml.safe_dump({"01-face": {"audio": "https://a/1.wav", "duration": 10.0, "text_sha": "s1"}}))
    made = []
    with pytest.raises(budget.BudgetStop):
        faces.face_week(p, [{"id": "01-face", "role": "face", "text": "Hi."}], FACES_CFG, "https://raw", key="k",
                        balance_fn=lambda k: 50.0, make_fn=lambda *a, **k: made.append(a) or "u")
    assert made == []


def test_assemble_prices_the_whole_heygen_bill_before_voicing(tmp_path, monkeypatch):
    import run_pipeline as rp
    out = tmp_path / "2026-W50-en"
    out.mkdir()
    cfg = {"language": "en", "scripting": {"words_per_minute_en": 150},
           "video": {"heygen": {"voice_id_en": "EN", "face_image": "assets/p.png", "face_usd_per_second": 0.10,
                                "auto_faces": True}}}
    budget.set_job("render", cfg=cfg)
    monkeypatch.setenv("HEYGEN_API_KEY", "k")
    monkeypatch.setattr(faces, "balance", lambda key, http=None: 100.0)
    face = " ".join(["word"] * 30) + "."                               # 12 s at 150 words a minute
    chunks = [{"id": "01-face", "role": "face", "text": face}, {"id": "02-voice", "role": "voice", "text": "One. Two."}]
    usd = rp._heygen_preflight(cfg, out, chunks, None, True, False, True)
    chars = len(face) + len("One.") + len("Two.")
    assert usd == pytest.approx(chars * 15 / 1e6 + 1.2)
    # every sentence already in the week's store and the face clip in the face store: nothing to buy
    st = {k: {"url": "u", "duration": 1.0} for p in tts.plan(chunks, cfg, out / "voice.yaml") for _, k in p["sentences"]}
    (out / "heygen_sentences.yaml").write_text(yaml.safe_dump(st))
    sha = tts.plan(chunks, cfg, out / "voice.yaml")[0]["sha"]
    image = "https://raw.githubusercontent.com/wisamk-ctrl/ai-youtube-pipeline/main/assets/p.png"
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    (out / "faces.yaml").write_text(yaml.safe_dump({faces.face_key({"text_sha": sha}, image, None): {"video": "v"}}))
    assert rp._heygen_preflight(cfg, out, chunks, None, True, False, True) == 0.0


# ── 2. Never pay twice: the stores and the faces ─────────────────────────────
def test_a_store_is_saved_to_the_release_and_merged_back(tmp_path):
    sent = []
    f = tmp_path / "w" / "heygen_sentences.yaml"
    store.save(f, {"a": {"url": "1"}}, "voice-w", upload_fn=lambda files, tag: sent.append((files[0].name, tag)))
    assert sent == [("heygen_sentences.yaml", "voice-w")]
    merged = store.load(f, "voice-w", remote_fn=lambda tag, name: {"a": {"url": "old"}, "b": {"url": "2"}})
    assert merged == {"a": {"url": "1"}, "b": {"url": "2"}}                  # the local copy is the newer
    store.save(f, {}, "voice-w", upload_fn=lambda files, tag: (_ for _ in ()).throw(RuntimeError("gh down")))  # logged


FACES_CFG = {"video": {"heygen": {"face_image": "assets/p.png", "face_usd_per_second": 0.04, "face_budget_margin": 1.25}}}
FACE_CHUNKS = [{"id": "01-face", "role": "face", "text": "Hi."}, {"id": "02-voice", "role": "voice", "text": "News."}]


def _voice(path, audio, sha, **extra):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump({"01-face": {"audio": audio, "duration": 10.0, "text_sha": sha, **extra},
                                    "02-voice": {"audio": "https://a/v.wav", "duration": 30.0, "text_sha": "v"}}))
    return path


def test_a_revoiced_line_with_the_same_words_keeps_its_face_clip(tmp_path):
    """Founder 2026-12-09: faces were keyed on the audio link, so any re-voice bought a new face."""
    up = {}
    upload = lambda files, tag: {f.name: up.setdefault(f.name, f"https://release/{tag}/{f.name}") for f in files}  # noqa: E731
    keep = lambda url, dest, tag: f"https://release/{tag}/{dest.name}"   # noqa: E731
    made = []
    make = lambda img, audio, key, **kw: made.append(audio) or "https://signed/1.mp4?Expires=1"   # noqa: E731
    p = _voice(tmp_path / "2026-W50" / "voice.yaml", "https://a/1.wav", "s1")
    faces.face_week(p, FACE_CHUNKS, FACES_CFG, "https://raw", key="k", balance_fn=lambda k: 5.0, make_fn=make,
                    keep_fn=keep, upload_fn=upload)
    first = yaml.safe_load(p.read_text())["01-face"]["video"]
    assert made == ["https://a/1.wav"] and first.startswith("https://release/voice-2026-W50/face-")
    assert "faces.yaml" in up
    # re-voiced with the same words (a new audio link), on a fresh runner: the store comes back from the release
    store_copy = yaml.safe_load((p.parent / "faces.yaml").read_text())
    shutil.rmtree(p.parent)
    p = _voice(p, "https://a/NEW.wav", "s1")
    faces.face_week(p, FACE_CHUNKS, FACES_CFG, "https://raw", key="k", balance_fn=lambda k: 0.0, make_fn=make,
                    keep_fn=keep, upload_fn=upload, store_fn=lambda f, tag: dict(store_copy))
    assert made == ["https://a/1.wav"] and yaml.safe_load(p.read_text())["01-face"]["video"] == first
    # changed words: a new clip
    p = _voice(p, "https://a/2.wav", "s2")
    faces.face_week(p, FACE_CHUNKS, FACES_CFG, "https://raw", key="k", balance_fn=lambda k: 5.0, make_fn=make,
                    keep_fn=keep, upload_fn=upload)
    assert made == ["https://a/1.wav", "https://a/2.wav"]


def test_a_fresh_clip_from_before_the_store_is_copied_never_bought(tmp_path):
    now = datetime(2026, 12, 9, tzinfo=timezone.utc)
    p = _voice(tmp_path / "w" / "voice.yaml", "https://a/1.wav", "s1", video="https://signed/x.mp4",
               video_at="2026-12-08T00:00:00Z")
    made = []
    faces.face_week(p, FACE_CHUNKS, FACES_CFG, "https://raw", key="k", balance_fn=lambda k: 5.0,
                    make_fn=lambda *a, **k: made.append(a), now=now, keep_fn=lambda url, dest, tag: "https://release/x.mp4")
    assert made == [] and yaml.safe_load(p.read_text())["01-face"]["video"] == "https://release/x.mp4"
    assert list(yaml.safe_load((p.parent / "faces.yaml").read_text()).values())[0]["video"] == "https://release/x.mp4"


def test_keep_clip_downloads_once_and_publishes(tmp_path, monkeypatch):
    class R:
        content = b"mp4"

        def raise_for_status(self):
            pass
    monkeypatch.setattr(faces.requests, "get", lambda url, timeout: R())
    monkeypatch.setattr(store, "upload", lambda files, tag: {f.name: f"https://release/{tag}/{f.name}" for f in files})
    assert faces.keep_clip("https://signed", tmp_path / "face-a.mp4", "voice-w") == "https://release/voice-w/face-a.mp4"
    monkeypatch.setattr(faces.requests, "get", lambda url, timeout: (_ for _ in ()).throw(OSError("expired")))
    assert faces.keep_clip("https://signed", tmp_path / "face-b.mp4", "voice-w") is None


def test_an_elevenlabs_run_that_dies_half_way_hands_its_sentences_to_the_next(tmp_path, monkeypatch):
    monkeypatch.setattr(eleven_tts, "join_mp3", lambda parts, dest: (dest.write_bytes(b"x"), 3.0)[1])
    monkeypatch.setattr(eleven_tts, "_fetch", lambda url, d: (d.write_bytes(b"old"), d)[1])
    released = {}

    def publish(files, tag):
        for f in files:
            released[f.name] = f.read_text(encoding="utf-8") if f.suffix == ".yaml" else "audio"
        return {f.name: f"https://r/{f.name}" for f in files}
    voiced = []

    def speak(text, voice, key, settings, previous_text="", next_text=""):
        if text.startswith("تالت") and len(voiced) < 5:
            raise RuntimeError("ElevenLabs speech: HTTP 401: quota_exceeded")
        voiced.append(text)
        return b"mp3", 1.0, [{"word": "w", "start": 0.0, "end": 0.5}]
    chunks = [{"id": "01-voice", "text": "أول جملة. تاني جملة."}, {"id": "02-voice", "text": "تالت جملة."}]
    dest = tmp_path / "2026-W50" / "voice.yaml"
    dest.parent.mkdir()
    with pytest.raises(RuntimeError, match="quota"):
        eleven_tts.voice_week(chunks, {"video": {"elevenlabs": {}}}, dest, "2026-W50", key="k", speak_fn=speak,
                              publish_fn=publish, style={"eleven_voice_id": "v"})
    assert voiced == ["أول جملة.", "تاني جملة."] and "eleven_sentences.yaml" in released
    # the next run starts on a fresh runner (no artifact from the failed run): it reads the release copy
    shutil.rmtree(dest.parent)
    dest.parent.mkdir()
    monkeypatch.setattr(store, "remote", lambda tag, name: yaml.safe_load(released[name]))
    voiced.clear()
    voiced.extend(["x"] * 5)                                  # the quota is back
    eleven_tts.voice_week(chunks, {"video": {"elevenlabs": {}}}, dest, "2026-W50", key="k", speak_fn=speak,
                          publish_fn=publish, style={"eleven_voice_id": "v"})
    assert voiced[5:] == ["تالت جملة."]


# ── 4. HeyGen speech sentence by sentence ───────────────────────────────────
class Speaker:
    def __init__(self, fail_on=None):
        self.said, self.fail_on = [], fail_on

    def __call__(self, text, voice, lang, key, model, **kw):
        if self.fail_on and self.fail_on in text:
            raise RuntimeError("HeyGen speech: HTTP 402: insufficient_credit")
        self.said.append(text)
        return f"https://heygen/{len(self.said)}.wav", 1.0


def _voice_heygen(dest, chunks, speak, style=None, **kw):
    published = kw.pop("published", {})

    def publish(files, tag):
        for f in files:
            published[f.name] = f.read_text(encoding="utf-8") if f.suffix == ".yaml" else "audio"
        return {f.name: f"https://release/{tag}/{f.name}" for f in files}
    cfg = {"language": "en", "video": {"heygen": {"voice_id_en": "EN"}}}
    return tts.voice_week(chunks, cfg, dest, key="k", speak_fn=speak, style=style, publish_fn=publish,
                          fetch_fn=lambda url, d: (d.write_bytes(b"a"), d)[1],
                          join_fn=lambda parts, d: (d.write_bytes(b"j"), 2.12)[1], **kw)


def test_heygen_voices_a_chunk_sentence_by_sentence_and_a_fix_buys_one_sentence(tmp_path):
    dest = tmp_path / "2026-W50-en" / "voice.yaml"
    sp = Speaker()
    chunks = [{"id": "01-voice", "role": "voice", "text": "One. Two. Three."}]
    _voice_heygen(dest, chunks, sp)
    assert sp.said == ["One.", "Two.", "Three."]
    e = yaml.safe_load(dest.read_text())["01-voice"]
    assert e["audio"].startswith("https://release/voice-2026-W50-en/2026-W50-en-01-voice-") and e["duration"] == 2.12
    sp.said.clear()
    _voice_heygen(dest, [{"id": "01-voice", "role": "voice", "text": "One. Two, fixed. Three."}], sp)
    assert sp.said == ["Two, fixed."]


def test_a_tone_tag_reaches_every_sentence_voiced_alone(tmp_path):
    sp = Speaker()
    _voice_heygen(tmp_path / "w" / "voice.yaml", [{"id": "01-voice", "role": "voice", "text": "One. Two."}], sp,
                  style={"tag": "excited"})
    assert sp.said == ["[excited] One.", "[excited] Two."]
    assert tts.tagged_sentences("[excited] News one. [serious] My view. Still my view.") == \
        ["[excited] News one.", "[serious] My view.", "[serious] Still my view."]


def test_a_heygen_run_that_dies_half_way_keeps_what_it_bought(tmp_path, monkeypatch):
    dest = tmp_path / "2026-W50-en" / "voice.yaml"
    chunks = [{"id": "01-voice", "role": "voice", "text": "One. Two."}, {"id": "02-voice", "role": "voice", "text": "Three."}]
    released = {}
    with pytest.raises(RuntimeError, match="402"):
        _voice_heygen(dest, chunks, Speaker(fail_on="Three"), published=released)
    assert len(yaml.safe_load(released["heygen_sentences.yaml"])) == 2
    shutil.rmtree(dest.parent)
    monkeypatch.setattr(store, "remote", lambda tag, name: yaml.safe_load(released[name]) if name in released else None)
    sp = Speaker()
    _voice_heygen(dest, chunks, sp)
    assert sp.said == ["Three."]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_join_audio_joins_parts_of_different_rates_with_short_gaps(tmp_path):
    parts = []
    for n, rate in enumerate((24000, 44100)):
        f = tmp_path / f"p{n}.wav"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"sine=frequency=440:duration=0.5",
                        "-ar", str(rate), str(f)], check=True)
        parts.append(f)
    secs = tts.join_audio(parts, tmp_path / "joined.wav")
    assert secs == pytest.approx(1.0 + tts.GAP, abs=0.03)


# ── 5. Smaller ──────────────────────────────────────────────────────────────
def test_the_director_is_asked_once_per_undirected_script(tmp_path, monkeypatch):
    import run_pipeline as rp
    from pipeline import script_format
    from pipeline.scripting import director
    out = tmp_path / "2026-W50"
    out.mkdir()
    asked = []
    monkeypatch.setattr(rp, "_items", lambda o: [])
    monkeypatch.setattr(rp, "_charts", lambda o: ({}, ""))
    monkeypatch.setattr(script_format, "is_directed", lambda s: s.startswith("DIRECTED"))
    monkeypatch.setattr(director, "auto_direct", lambda s: "AUTO " + s)
    monkeypatch.setattr(director, "direct", lambda s, items, cfg, charts=None: asked.append(s) or f"DIRECTED {s}")
    cfg = {"scripting": {"model": "m"}, "visuals": {}, "language": "en"}
    assert rp._directed(cfg, out, "words") == "DIRECTED words"
    assert rp._directed(cfg, out, "words") == "DIRECTED words" and asked == ["words"]
    rp._directed(cfg, out, "words", fresh=True)                       # phase direct asks again
    assert asked == ["words", "words"]
    rp._directed(cfg, out, "other words")
    assert asked[-1] == "other words"
    monkeypatch.setattr(director, "direct", lambda s, items, cfg, charts=None: asked.append(s) or f"AUTO {s}")
    rp._directed(cfg, out, "fallback")
    rp._directed(cfg, out, "fallback")                                # the rule-based fallback is never kept
    assert asked[-2:] == ["fallback", "fallback"]


def test_a_breaking_story_is_marked_as_tried_before_it_is_paid_for(tmp_path, monkeypatch):
    from tests.test_breaking import LIB, NOW, state
    from pipeline import breaking
    monkeypatch.setattr(breaking, "LIBRARY", tmp_path / "lib.yaml")
    (tmp_path / "lib.yaml").write_text(yaml.safe_dump({"clips": {k: "https://v.mp4" for k in LIB}}))
    checked = []
    with pytest.raises(RuntimeError, match="crashed"):
        breaking.run({"scripting": {}}, state(), Raising(RuntimeError("crashed")), NOW, tmp_path / "done.json", tmp_path,
                     canary=lambda: checked.append(1))
    done = json.loads((tmp_path / "done.json").read_text())["stories"]
    assert checked == [1] and any(v.get("tried") for v in done.values())
    # the next run does not pay for the same story again
    assert breaking.run({"scripting": {}}, state(), Raising(AssertionError("asked again")), NOW,
                        tmp_path / "done.json", tmp_path, canary=lambda: checked.append(2)) is None
    assert checked == [1]                                             # nothing to draft: no canary either


def test_a_story_stopped_by_no_credit_or_the_budget_is_tried_again(tmp_path, monkeypatch):
    """Not a crash of the draft: once topped up (or run with claude_ok) the next run must draft it."""
    from tests.test_breaking import LIB, NOW, state
    from pipeline import breaking
    monkeypatch.setattr(breaking, "LIBRARY", tmp_path / "lib.yaml")
    (tmp_path / "lib.yaml").write_text(yaml.safe_dump({"clips": {k: "https://v.mp4" for k in LIB}}))
    with pytest.raises(budget.BudgetStop):
        breaking.run({"scripting": {}}, state(), Raising(budget.BudgetStop("over")), NOW, tmp_path / "done.json", tmp_path)
    assert json.loads((tmp_path / "done.json").read_text())["stories"] == {}


def test_an_arabic_twin_out_of_budget_keeps_the_english_short(tmp_path, monkeypatch):
    from tests.test_breaking import LIB, NOW, FakeClient, good_draft, state
    from pipeline import breaking, breaking_ar
    st = state()
    items = breaking._articles(breaking.candidates(st, NOW, set())[0])
    monkeypatch.setattr(breaking, "LIBRARY", tmp_path / "lib.yaml")
    (tmp_path / "lib.yaml").write_text(yaml.safe_dump({"clips": {k: "https://v.mp4" for k in LIB}}))
    monkeypatch.setattr(breaking_ar, "run", lambda *a, **k: (_ for _ in ()).throw(budget.BudgetStop("over the cap")))
    monkeypatch.setattr(breaking, "SPEND_ERRORS", [])
    week = breaking.run({"scripting": {}}, st, FakeClient([good_draft([i.id for i in items]), breaking.Verdict(unsupported=[])]),
                        NOW, tmp_path / "done.json", tmp_path)
    assert week and "over the cap" in breaking.SPEND_ERRORS[0]


def test_the_unlogged_claude_calls_are_logged():
    from pipeline import explainer_episode
    from pipeline.publish import inbox

    class Stream:
        def __enter__(self):
            return SimpleNamespace(get_final_message=lambda: SimpleNamespace(
                usage=use(), stop_reason="end_turn", content=[SimpleNamespace(type="text", text="script")]))

        def __exit__(self, *a):
            return False
    client = SimpleNamespace(messages=SimpleNamespace(stream=lambda **kw: Stream()))
    assert explainer_episode._write(client, "claude-opus-5-5", "s", "u") == "script"
    parsed = SimpleNamespace(usage=use(), stop_reason="end_turn", parsed_output=SimpleNamespace(comments=[]))
    inbox.sort_comments([{"n": 1, "platform": "youtube", "author": "a", "text": "hi"}], "claude-opus-5-5",
                        SimpleNamespace(messages=SimpleNamespace(parse=lambda **kw: parsed)))
    assert [c["step"] for c in usage._calls] == ["explainer_write", "inbox"]


def test_a_failed_run_still_writes_its_usage(tmp_path, monkeypatch):
    import run_pipeline as rp
    monkeypatch.setattr(rp, "_RUN", {"out": tmp_path, "pricing": {}})
    usage.record("plan", "m", use())
    monkeypatch.setattr(rp, "main", lambda: (_ for _ in ()).throw(RuntimeError("late crash")))
    with pytest.raises(RuntimeError):
        rp._entry()
    assert json.loads((tmp_path / "usage.json").read_text())["models"]["m"]["calls"] == 1


def test_the_weekly_run_keeps_the_stories_each_episode_used():
    """2026-12-13: data/covered.json was written in the runner and never committed, so W48-W50 were forgotten and
    the W51 ranking brought W50's stories back."""
    assert "git add data/covered.json" in (WF / "weekly.yml").read_text(encoding="utf-8")


def test_the_publish_run_keeps_when_each_episode_used_its_clips():
    """2026-12-15: stock clips come back after 4 weeks, read from data/stock_used.dates.json."""
    assert "git add data/stock_used.dates.json" in (WF / "weekly.yml").read_text(encoding="utf-8")
