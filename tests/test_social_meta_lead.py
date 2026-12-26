"""Founder 2026-12-26: on Facebook and Instagram the Arabic version leads and the English one is kept, a day later.
An English breaking Short waits at most lead_wait_hours for its Arabic twin, then goes alone."""
from datetime import datetime, timezone

import yaml

from pipeline.publish import social

META = {"lead_lang": "ar", "lead_wait_hours": 12, "own_spacing": True, "min_gap_hours": 10}
CFG = {"publish": {}, "social": {"min_gap_hours": 20, "twin_gap_hours": 24,
                                 "per_platform": {"instagram": META, "facebook": META}}}
ALL = ("youtube", "instagram", "facebook")


def _e(id_, due, at=None, **kw):
    posts = {p: ({"status": "posted", "at": at[p]} if (at or {}).get(p) else {"status": "queued"}) for p in ALL}
    return {"id": id_, "week": id_.split("#")[0], "lang": "ar" if "-ar#" in id_ else "en", "due": due,
            "approved": True, "title": id_, "posts": posts, "captions": {p: "x" for p in ALL}, **kw}


def _run(queue, *t, cfg=CFG):
    sent = []
    posters = {p: (lambda p: lambda e, local: sent.append((e["id"], p)) or {})(p) for p in ALL}
    social.post_due(queue, cfg, lambda e: None, posters, now=datetime(2026, 12, *t, tzinfo=timezone.utc))
    return sent


def test_arabic_goes_first_on_meta_and_english_a_day_later():
    en = _e("2026-12-27-brk-a-en#1", "2026-12-27T05:00:00Z")
    ar = _e("2026-12-27-brk-a-ar#1", "2026-12-27T05:00:00Z", after="2026-12-27-brk-a-en#1", after_minutes=0)
    queue = [en, ar]
    sent = _run(queue, 27, 5, 30)
    assert ("2026-12-27-brk-a-en#1", "youtube") in sent                 # YouTube keeps English first
    assert ("2026-12-27-brk-a-ar#1", "instagram") in sent and ("2026-12-27-brk-a-ar#1", "facebook") in sent
    assert ("2026-12-27-brk-a-ar#1", "youtube") not in sent              # the shared twin gap still holds it there
    assert not [s for s in sent if s[0] == en["id"] and s[1] != "youtube"]
    for p in ("instagram", "facebook"):
        ar["posts"][p].update(status="posted", at="2026-12-27T05:30:00Z")
    en["posts"]["youtube"].update(status="posted", at="2026-12-27T05:30:00Z")
    assert _run(queue, 28, 5, 0) == []                                  # 24 h after the Arabic not yet passed
    assert set(_run(queue, 28, 5, 31)) >= {(en["id"], "instagram"), (en["id"], "facebook")}


def test_english_waits_for_an_unapproved_arabic_twin_then_goes_alone():
    queue = [_e("2026-12-27-brk-a-en#1", "2026-12-27T05:00:00Z")]       # the Arabic twin is not in the queue yet
    assert _run(queue, 27, 16, 59) == [("2026-12-27-brk-a-en#1", "youtube")]
    assert "leads with ar" in queue[0]["posts"]["instagram"]["note"]
    assert set(_run(queue, 27, 17, 1)) == {("2026-12-27-brk-a-en#1", "instagram"),
                                           ("2026-12-27-brk-a-en#1", "facebook")}


def test_english_keeps_waiting_for_an_approved_arabic_version_that_is_due_and_only_queued():
    # 2026-12-26: the TAMM Shorts had been due for two days, so the 12 h had run out and English would have gone first
    # on both while the approved Arabic one waited for its turn.
    en = _e("2026-12-11-gitex-wrap-en#3", "2026-12-24T15:00:00Z")
    ar = _e("2026-12-11-gitex-wrap#3", "2026-12-25T15:00:00Z", lang="ar")
    sent = _run([en, ar], 26, 19, 25)
    assert sent == [(en["id"], "youtube"), (ar["id"], "instagram"), (ar["id"], "facebook")]
    busy = _e("2026-12-26-brk-b-ar#1", "2026-12-26T05:00:00Z", at={p: "2026-12-26T12:00:00Z" for p in ALL})
    en, ar = _e(en["id"], en["due"]), _e(ar["id"], ar["due"], lang="ar")
    assert _run([busy, en, ar], 26, 19, 25) == []                       # Arabic waits for the 10 h gap; English does not overtake
    ar["approved"] = False                                              # not approved: English still goes alone after 12 h
    assert (en["id"], "instagram") in _run([en, ar], 26, 19, 25)


def test_a_clip_without_an_arabic_twin_is_not_held():
    queue = [_e("2026-S2E5-explainer-en#1", "2026-12-27T05:00:00Z")]
    assert len(_run(queue, 27, 5, 30)) == 3


def test_meta_keeps_ten_hours_between_its_own_reels():
    queue = [_e("2026-12-26-brk-b-en#1", "2026-12-26T05:00:00Z", at={"instagram": "2026-12-27T01:00:00Z"}),
             _e("2026-12-27-brk-c-ar#1", "2026-12-27T05:00:00Z")]
    sent = _run(queue, 27, 5, 30)
    assert ("2026-12-27-brk-c-ar#1", "instagram") not in sent and ("2026-12-27-brk-c-ar#1", "facebook") in sent
    assert ("2026-12-27-brk-c-ar#1", "instagram") in _run(queue, 27, 11, 1)


def test_settings_lead_with_arabic_on_facebook_and_instagram():
    pp = yaml.safe_load(open("config/settings.yaml", encoding="utf-8"))["social"]["per_platform"]
    for p in ("instagram", "facebook"):
        assert (pp[p]["lead_lang"], pp[p]["own_spacing"], pp[p]["min_gap_hours"]) == ("ar", True, 10)
