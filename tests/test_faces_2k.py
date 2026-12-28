"""Full episodes buy their new face clips in 2K, Shorts stay at 1080p, and nothing already paid for is bought again
(founder 2026-12-28)."""
import pytest
import yaml

from pipeline.config import load_settings
from pipeline.video import faces
from tests.test_faces import Http, R
from tests.test_faces_shared import CHUNKS, RAW, Release, _cfg, _week


def _run(p, cfg, rel, made, wallet=50.0):
    def make(img, audio, key, **k):
        made.append(k.get("size", "1080p"))
        return f"https://signed/{len(made)}.mp4?Expires=1"
    return faces.face_week(p, CHUNKS, cfg, RAW, key="k", balance_fn=lambda k: wallet, make_fn=make, keep_fn=rel.keep,
                           store_fn=rel.load, shared_fn=rel.load, upload_fn=rel.upload)


def test_only_full_episodes_ask_for_2k_and_at_the_2k_price():
    cfg = load_settings()
    for week in ("2026-W53-en", "2026-s2e07-agents"):
        assert faces.resolution(cfg, week) == "2k" and faces.cost(10, cfg, week) == pytest.approx(1.3)
    for week in ("2026-12-28-brk-megaspeed-en", "2026-12-28-tamm-short-warm-en", None):
        assert faces.resolution(cfg, week) == "1080p" and faces.cost(10, cfg, week) == pytest.approx(1.0)
    assert cfg["video"]["heygen"]["face_usd_per_second_2k"] >= 0.128, "measured 2026-12-28: the wallet guard must not undercount"


def test_the_request_names_the_size_and_is_a_clip_of_its_own():
    keys = []
    for kw in ({}, {"size": "2k"}):
        http = Http(posts=[R(200, {"data": {"video_id": "v"}})], gets=[R(200, {"data": {"status": "completed", "video_url": "u"}})])
        faces.make_face("i", "a", "k", http=http, sleep=lambda s: None, **kw)
        assert http.calls[0][2]["json"]["resolution"] == kw.get("size", "1080p")
        keys.append(http.calls[0][2]["headers"]["Idempotency-Key"])
    assert keys[0] != keys[1]


def test_a_1080p_clip_bought_before_is_reused_not_bought_again_in_2k(tmp_path, monkeypatch):
    cfg, rel, made = _cfg(tmp_path, monkeypatch), Release(), []
    w1 = _week(tmp_path, "2026-W52", "https://release/voice-2026-W52/a.mp3")
    _run(w1, cfg, rel, made)
    cfg["video"]["heygen"]["face_resolution"] = "2k"
    assert _run(w1, cfg, rel, made) == []                                        # the same week, rendered again
    w2 = _week(tmp_path, "2026-W53", "https://release/voice-2026-W53/b.mp3")      # the next week says the same line
    entries = yaml.safe_load(w2.read_text())
    assert faces.pending_seconds(entries, CHUNKS, cfg, RAW, w2, store_fn=rel.load, shared_fn=rel.load) == 0.0
    assert _run(w2, cfg, rel, made) == [] and made == ["1080p"]


def test_a_new_2k_clip_is_shared_and_reused(tmp_path, monkeypatch):
    cfg, rel, made = _cfg(tmp_path, monkeypatch, face_resolution="2k", face_usd_per_second_2k=0.13), Release(), []
    assert _run(_week(tmp_path, "2026-W53", "https://release/voice-2026-W53/a.mp3"), cfg, rel, made) == ["03-face"]
    assert _run(_week(tmp_path, "2026-W54", "https://release/voice-2026-W54/b.mp3"), cfg, rel, made) == []
    assert made == ["2k"]


def test_the_wallet_must_cover_the_2k_price(tmp_path, monkeypatch):
    cfg, made = _cfg(tmp_path, monkeypatch, face_resolution="2k", face_usd_per_second_2k=0.13), []
    with pytest.raises(faces.WalletShort):      # 9 s: $1.17, with the margin $1.46 (at 1080p $1.13 would do)
        _run(_week(tmp_path, "2026-W53", "https://release/voice-2026-W53/a.mp3"), cfg, Release(), made, wallet=1.30)
    assert made == []
