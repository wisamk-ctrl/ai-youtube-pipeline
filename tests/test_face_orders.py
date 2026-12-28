"""Face clips on HeyGen plan credits (founder 2026-12-28): ordered by the render, made once by the Claude task, and the
prepaid wallet pays only for what the task did not deliver."""
import base64
import json
from datetime import datetime, timedelta, timezone

import pytest

from pipeline.config import load_settings
from pipeline.video import face_orders as fo, faces
from tests.test_faces_shared import CHUNKS, RAW, Release, _cfg, _week

IMG = "https://raw.githubusercontent.com/wisamk-ctrl/ai-youtube-pipeline/main/assets/p.png"
AUDIO = "https://github.com/wisamk-ctrl/ai-youtube-pipeline/releases/download/voice-2026-W53/a.wav"
VID = "0123456789abcdef0123456789abcdef"


class GitHub:
    """The contents API: a write must name the version it replaces."""
    def __init__(self):
        self.files, self.n = {}, 0

    def __call__(self, method, path, body=None):
        name = path.split("/contents/")[1].split("?")[0]
        if method == "GET" and name == "orders":
            return 200, [{"name": k.split("/")[1]} for k in self.files if k.startswith("orders/")]
        if method == "GET":
            return (200, {"content": base64.b64encode(self.files[name][0].encode()).decode(), "sha": self.files[name][1]}) \
                if name in self.files else (404, {})
        assert body["branch"] == "face-orders"
        if body.get("sha") != self.files.get(name, (None, None))[1]:
            return 409, {}
        self.n += 1
        self.files[name] = (base64.b64decode(body["content"]).decode(), f"v{self.n}")
        return 200, {}

    def get(self, name):
        return json.loads(self.files[name][0])


def _clip(key="k1", **over):
    return {"key": key, "chunk": "01-face", "image": IMG, "audio": AUDIO, "engine": "heygen-avatar-6", "size": "2k", "seconds": 8.0, **over}


def _order(gh, *clips, at=None, week="2026-W53"):
    fo.write("orders", week, {"week": week, "at": at or fo.stamp(), "open": True, "clips": list(clips)}, None, gh)


def test_a_clip_is_claimed_once():
    gh = GitHub()
    _order(gh, _clip())
    assert [c["key"] for c in fo.claim(IMG, gh)] == ["k1"]
    assert fo.claim(IMG, gh) == []


def test_two_tasks_at_the_same_moment_cannot_both_take_an_order():
    gh, other = GitHub(), []

    def racing(method, path, body=None):
        if method == "PUT" and not other:      # another task writes between this one's look and its claim
            other.append(1)
            assert fo.claim(IMG, gh)
        return gh(method, path, body)
    _order(gh, _clip())
    assert fo.claim(IMG, racing) == []


@pytest.mark.parametrize("bad", [{"image": "https://evil/x.png"}, {"audio": "https://evil/a.wav"}, {"size": "4k"},
                                 {"engine": "other"}, {"seconds": 0}, {"seconds": 61}])
def test_only_our_picture_our_audio_and_known_settings_are_paid_for(bad):
    gh = GitHub()
    _order(gh, _clip(**bad))
    assert fo.claim(IMG, gh) == [] and gh.get("delivered/2026-W53.json")["k1"]["failed"]


def test_an_old_closed_or_oversized_order_is_left_alone():
    gh, late = GitHub(), datetime.now(timezone.utc) - timedelta(minutes=80)
    _order(gh, _clip(), at=fo.stamp(late))
    _order(gh, *[_clip(f"k{n}", seconds=50) for n in range(4)], week="2026-W54")
    fo.write("orders", "2026-W55", {"week": "2026-W55", "at": fo.stamp(), "open": False, "clips": [_clip()]}, None, gh)
    assert fo.claim(IMG, gh) == []


def _fetch(gh, clips, on_sleep, link=lambda v, k: ("completed", f"https://signed/{v[:4]}"), wait=1.5):
    t, kept = [0.0], {}

    def sleep(s):
        t[0] += s
        on_sleep(t[0])
    got = fo.fetch("2026-W53", clips, "k", kept.__setitem__, wait, gh, link, sleep, lambda: t[0])
    return got, kept, t[0]


def test_the_render_waits_for_the_task_and_closes_the_order():
    gh = GitHub()

    def task(t):
        if t == 30:
            for c in fo.claim(IMG, gh):
                fo.report(c["week"], c["key"], {"video_id": VID}, gh)
    got, kept, _ = _fetch(gh, [_clip()], task)
    assert got == ["k1"] and kept == {"k1": "https://signed/0123"}
    assert gh.get("orders/2026-W53.json")["open"] is False


def test_nobody_comes_and_the_wait_ends():
    got, kept, t = _fetch(GitHub(), [_clip()], lambda t: None)
    assert got == [] and t == 90


def test_a_clip_being_made_at_the_limit_is_waited_for_not_paid_twice():
    gh = GitHub()

    def task(t):
        if t == 60:
            fo.claim(IMG, gh)
        if t == 240:
            fo.report("2026-W53", "k1", {"video_id": VID}, gh)
    assert _fetch(gh, [_clip()], task)[0] == ["k1"]


def test_a_failed_clip_does_not_hold_the_others():
    gh = GitHub()

    def task(t):
        if t == 30:
            fo.claim(IMG, gh)
            fo.report("2026-W53", "k1", {"failed": "no credits"}, gh)
            fo.report("2026-W53", "k2", {"video_id": VID}, gh)
    got, _, t = _fetch(gh, [_clip(), _clip("k2")], task)
    assert got == ["k2"] and t == 30


def test_github_down_never_breaks_the_render():
    def down(*a, **k):
        raise RuntimeError("down")
    assert _fetch(down, [_clip()], lambda t: None)[0] == []


def _plan(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GH_TOKEN", "t")
    return _cfg(tmp_path, monkeypatch, face_pay="plan", face_engine="heygen-avatar-6", face_resolution="2k")


def _run(p, cfg, order, made, wallet=0.0, rel=None):
    rel = rel or Release()
    return faces.face_week(p, CHUNKS, cfg, RAW, key="k", balance_fn=lambda k: wallet, keep_fn=rel.keep, store_fn=rel.load,
                           shared_fn=rel.load, upload_fn=rel.upload, order_fn=order,
                           make_fn=lambda img, audio, key, **k: made.append(audio) or "https://signed/w.mp4")


def test_a_delivered_clip_needs_no_wallet_and_is_kept_like_a_bought_one(tmp_path, monkeypatch):
    cfg, made, rel = _plan(tmp_path, monkeypatch), [], Release()

    def order(week, clips, key, keep, wait_min):
        assert week == "2026-W53" and clips[0]["size"] == "2k" and wait_min == 75
        keep(clips[0]["key"], "https://signed/plan.mp4")
    w = _week(tmp_path, "2026-W53", AUDIO)
    assert _run(w, cfg, order, made, rel=rel) == ["03-face"] and made == []
    assert _run(w, cfg, lambda *a, **k: pytest.fail("ordered twice"), made, rel=rel) == []


def test_the_wallet_pays_what_the_plan_did_not_deliver(tmp_path, monkeypatch):
    cfg, made = _plan(tmp_path, monkeypatch), []
    assert _run(_week(tmp_path, "2026-W53", AUDIO), cfg, lambda *a, **k: None, made, wallet=50) == ["03-face"] and made == [AUDIO]
    with pytest.raises(faces.WalletShort):
        _run(_week(tmp_path, "2026-W54", AUDIO), cfg, lambda *a, **k: None, made, wallet=1)


def test_the_session_side_writes_with_git_and_refuses_a_stale_version(tmp_path):
    import subprocess
    from functools import partial

    def git(*a, cwd):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True, capture_output=True)
    hub, seed = tmp_path / "hub.git", tmp_path / "seed"
    git("init", "-q", "--bare", str(hub), cwd=tmp_path)
    git("init", "-q", "-b", "face-orders", str(seed), cwd=tmp_path)
    (seed / "README.md").write_text("x")
    git("add", "-A", cwd=seed)
    git("commit", "-qm", "start", cwd=seed)
    git("push", "-q", str(hub), "face-orders", cwd=seed)
    apis = []
    for n in "ab":
        git("clone", "-q", "-b", "face-orders", str(hub), str(tmp_path / n), cwd=tmp_path)
        apis.append(partial(fo.git_api, cwd=tmp_path / n))
    a, b = apis
    assert fo.weeks(a) == [] and fo.read("orders", "2026-W53", a) == ({}, None)
    _order(a, _clip())
    assert fo.weeks(b) == ["2026-W53"]
    _, old = fo.read("delivered", "2026-W53", b)
    assert [c["key"] for c in fo.claim(IMG, a)] == ["k1"] and fo.claim(IMG, b) == []
    with pytest.raises(fo.Refused):
        fo.write("delivered", "2026-W53", {}, old, b)
    fo.report("2026-W53", "k1", {"video_id": VID}, b)
    assert fo.read("delivered", "2026-W53", a)[0]["k1"]["video_id"] == VID
    assert (tmp_path / "a" / "README.md").read_text() == "x"


def test_shorts_and_local_renders_never_order(monkeypatch):
    cfg = load_settings()
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GH_TOKEN", "t")
    assert fo.enabled(cfg, "2026-W53-en")
    assert not fo.enabled(cfg, "2026-12-28-brk-x-en") and not fo.enabled(cfg, "2026-12-28-tamm-short-en")
    monkeypatch.delenv("GITHUB_ACTIONS")
    assert not fo.enabled(cfg, "2026-W53-en")
