"""People worth following (founder 2026-12-03): posts by named LinkedIn / X accounts, read on the founder's Mac
and handed to the news watch as leads. Dates come from the post id, never from a model's reading of "9h"."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from pipeline.ingestion import people_posts as pp

NOW = datetime(2026, 12, 3, 18, 0, tzinfo=timezone.utc)


def _li_id(when: datetime) -> str:
    return str(int(when.timestamp() * 1000) << 22)


def _x_id(when: datetime) -> str:
    return str((int(when.timestamp() * 1000) - 1288834974657) << 22)


def test_a_posts_time_is_read_from_its_id():
    t = datetime(2026, 12, 3, 9, 0, tzinfo=timezone.utc)
    assert abs(pp.post_time("linkedin", _li_id(t)) - t) < timedelta(seconds=1)
    assert abs(pp.post_time("x", _x_id(t)) - t) < timedelta(seconds=1)


def test_an_entry_has_a_link_a_headline_and_a_short_text():
    raw = {"account": "Giorgio Torre", "platform": "linkedin", "id": _li_id(NOW),
           "text": "\n😱 THIS IS CRAZY - UAE is building a 5GW AI data center\n\nStargate UAE is near completion. " + "x" * 900}
    e = pp.entry(raw)
    assert e["url"] == f"https://www.linkedin.com/feed/update/urn:li:activity:{raw['id']}/"
    assert e["title"] == "😱 THIS IS CRAZY - UAE is building a 5GW AI data center"
    assert len(e["text"]) <= pp.TEXT_MAX and e["account"] == "Giorgio Torre"
    x = pp.entry({"account": "Matthew Martin", "platform": "x", "handle": "@MattMartin128", "id": _x_id(NOW), "text": "PIF news"})
    assert x["url"] == f"https://x.com/MattMartin128/status/{_x_id(NOW)}"


def test_a_bad_row_is_refused_not_guessed():
    for raw in ({"account": "A", "platform": "linkedin", "id": "abc", "text": "t"},
                {"account": "A", "platform": "linkedin", "id": _li_id(NOW), "text": "  "},
                {"account": "A", "platform": "myspace", "id": "1", "text": "t"},
                {"account": "A", "platform": "x", "id": _x_id(NOW), "text": "t"},                 # X needs the handle
                {"account": "A", "platform": "linkedin", "id": _li_id(NOW + timedelta(days=9)), "text": "t"}):
        assert pp.entry(raw, now=NOW) is None


def test_merging_keeps_one_copy_and_drops_old_posts():
    old = pp.entry({"account": "A", "platform": "linkedin", "id": _li_id(NOW - timedelta(days=40)), "text": "old"})
    kept = pp.entry({"account": "A", "platform": "linkedin", "id": _li_id(NOW - timedelta(days=2)), "text": "kept"})
    store = {"posts": [old, kept]}
    new = [{"account": "A", "platform": "linkedin", "id": _li_id(NOW - timedelta(days=2)), "text": "kept"},
           {"account": "A", "platform": "linkedin", "id": _li_id(NOW - timedelta(hours=3)), "text": "fresh"},
           {"account": "A", "platform": "linkedin", "id": "nope", "text": "bad"}]
    out, added, refused = pp.merge(store, new, NOW)
    assert [p["title"] for p in out["posts"]] == ["fresh", "kept"] and (added, refused) == (1, 1)
    assert out["fetched_at"] == NOW.isoformat()


CFG = {"ingestion": {"lookback_days": 7, "request_timeout_s": 5, "people": {
    "enabled": True, "store_url": "https://example.test/people_posts.json", "max_age_days": 3,
    "accounts": [{"name": "Giorgio Torre", "platform": "linkedin", "url": "https://www.linkedin.com/in/giorgiotorre1234/",
                  "region": "gulf"}]}}}


class _Http:
    def __init__(self, data=None, status=200):
        self.data, self.status = data, status

    def get(self, url, **kw):
        http = self

        class R:
            status_code = http.status

            def json(self):
                return http.data
        return R()


def _store(fetched=NOW, days=(1, 10)):
    posts = [pp.entry({"account": "Giorgio Torre", "platform": "linkedin", "id": _li_id(NOW - timedelta(days=d)),
                       "text": f"HUMAIN invests in MOZN, day {d}"}) for d in days]
    return {"fetched_at": fetched.isoformat(), "posts": posts}


def test_posts_reach_the_watch_as_leads_with_their_region():
    items = pp.fetch_people_posts(CFG, http=_Http(_store()), now=NOW)
    assert len(items) == 1                                   # the 10-day-old post is outside the week
    i = items[0]
    assert i.source == "LinkedIn · Giorgio Torre" and i.source_type == "linkedin" and i.region == "gulf"
    assert i.author == "Giorgio Torre" and i.url.startswith("https://www.linkedin.com/feed/update/")
    assert i.source_weight < 1                               # a post is a lead to verify, not a source


def test_a_missing_or_switched_off_store_costs_nothing():
    assert pp.fetch_people_posts(CFG, http=_Http(status=404), now=NOW) == []
    off = json.loads(json.dumps(CFG))
    off["ingestion"]["people"]["enabled"] = False
    assert pp.fetch_people_posts(off, http=_Http(_store()), now=NOW) == []
    assert pp.fetch_people_posts({"ingestion": {"lookback_days": 7}}, http=_Http(_store()), now=NOW) == []


def test_a_post_from_an_account_no_longer_listed_is_left_out():
    store = _store()
    store["posts"][0]["account"] = "Someone Removed"
    assert pp.fetch_people_posts(CFG, http=_Http(store), now=NOW) == []


def test_an_off_topic_post_never_becomes_a_lead():
    """Founder 2026-12-05: big names (Bezos, Pichai, Nadella) also post about other things; only AI posts are leads."""
    store = _store(days=(1, 2, 3))
    texts = ["Spain's housing crisis is a supply problem. Build more homes, faster.",
             "Gemini 3 is rolling out to every Workspace customer today: the AI model now plans whole projects.",
             "الذكاء الاصطناعي في السعودية: هيوماين تطلق مركز بيانات جديد"]
    for post, text in zip(store["posts"], texts):
        post.update(text=text, title=pp.headline(text))
    titles = [i.title for i in pp.fetch_people_posts(CFG, http=_Http(store), now=NOW)]
    assert titles == [pp.headline(texts[1]), pp.headline(texts[2])]


def test_a_store_that_stopped_updating_says_so():
    """The Mac was off, Chrome signed out, or LinkedIn changed its page: silence must not look like a quiet week."""
    assert pp.stale_problems(_store(fetched=NOW - timedelta(hours=20)), NOW, 3) == []
    msg = pp.stale_problems(_store(fetched=NOW - timedelta(days=5)), NOW, 3)
    assert msg and "5 days" in msg[0]
    assert pp.stale_problems({}, NOW, 3)



def test_a_followed_account_that_went_quiet_is_named():
    """2026-12-05: three LinkedIn accounts yielded nothing and only the run report showed it."""
    accounts = [{"name": "Giorgio Torre", "platform": "linkedin"}, {"name": "Carrington Malin", "platform": "linkedin"}]
    msg = pp.quiet_problems(_store(days=(1,)), accounts, NOW, 7)
    assert len(msg) == 1 and "Carrington Malin" in msg[0] and "no post" in msg[0]
    msg = pp.quiet_problems(_store(days=(9,)), accounts[:1], NOW, 7)
    assert len(msg) == 1 and "Giorgio Torre" in msg[0] and "9 days" in msg[0]
    assert pp.quiet_problems(_store(days=(6,)), accounts[:1], NOW, 7) == []


def test_an_account_that_rarely_posts_can_opt_out():
    accounts = [{"name": "Omar Sultan AlOlama", "platform": "x", "quiet_ok": True}]
    assert pp.quiet_problems(_store(), accounts, NOW, 7) == []


def test_a_stale_store_is_one_message_not_one_per_account():
    p = {"max_age_days": 3, "quiet_days": 7, "accounts": [{"name": "Carrington Malin", "platform": "linkedin"},
                                                           {"name": "Philip Bahoshy", "platform": "linkedin"}]}
    msg = pp.people_problems(_store(fetched=NOW - timedelta(days=5)), p, NOW)
    assert len(msg) == 1 and "5 days" in msg[0]
    assert len(pp.people_problems(_store(), p, NOW)) == 2
    assert pp.people_problems(_store(), {**p, "quiet_days": 0}, NOW) == []


def test_the_settings_set_the_quiet_check_and_opt_out_the_rare_poster():
    import yaml
    from pathlib import Path
    p = yaml.safe_load((Path(__file__).resolve().parents[1] / "config/settings.yaml").read_text(encoding="utf-8"))["ingestion"]["people"]
    assert p["quiet_days"] == 7
    assert [a["name"] for a in p["accounts"] if a.get("quiet_ok")] == ["Omar Sultan AlOlama"]


REGIONS = {"gulf", "levant", "egypt", "north_africa", "africa", "turkey", "pakistan", ""}


def test_the_settings_list_is_usable_by_the_mac_task():
    import yaml
    from pathlib import Path
    p = yaml.safe_load((Path(__file__).resolve().parents[1] / "config/settings.yaml").read_text(encoding="utf-8"))["ingestion"]["people"]
    assert p["enabled"] and p["store_url"].endswith(f"/{pp.TAG}/{pp.ASSET}") and p["weight"] < 1
    for a in p["accounts"]:
        assert a["name"] and a["platform"] in pp.LABEL and a["url"].startswith("https://")
        assert a.get("region", None) in REGIONS, f"{a['name']}: region must be a scoring region, or \"\" for global"
        assert a["platform"] != "x" or (a.get("handle") and a["url"] == f"https://x.com/{a['handle']}")
    names = [a["name"] for a in p["accounts"]]
    assert len(names) == len(set(names)), "an account is listed twice"
    assert len(names) >= 25          # founder 2026-12-04 ten accounts; 2026-12-05 fourteen industry leaders
    assert not [a["name"] for a in p["accounts"] if a["platform"] == "linkedin"], \
        "LinkedIn was dropped (founder 2026-12-29): the Mac task no longer reads it, so the account would only look quiet"


def test_the_file_runs_alone_on_the_mac():
    """The Mac task downloads this one file and runs it with the system python: no package imports at the top."""
    import ast
    from pathlib import Path
    tree = ast.parse(Path(pp.__file__).read_text(encoding="utf-8"))
    top = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
    names = {(n.module if isinstance(n, ast.ImportFrom) else n.names[0].name).split(".")[0] for n in top}
    assert names <= {"__future__", "json", "logging", "re", "subprocess", "sys", "datetime", "pathlib", "typing", "zlib"}


def test_linkedin_names_a_fresh_post_by_another_id_and_it_is_still_one_post():
    first = {"account": "A", "platform": "linkedin", "kind": "ugcPost", "id": _li_id(NOW - timedelta(hours=9)), "text": "Stargate UAE"}
    later = {"account": "A", "platform": "linkedin", "id": _li_id(NOW - timedelta(hours=9) + timedelta(seconds=2)), "text": "Stargate UAE"}
    assert "urn:li:ugcPost:" in pp.entry(first)["url"]
    store, added, _ = pp.merge({}, [first], NOW)
    store, again, _ = pp.merge(store, [later], NOW)
    assert (added, again) == (1, 0) and len(store["posts"]) == 1
    assert pp.entry({**first, "kind": "company"}) is None


HEADER = "Feed post\nA Person\n• Following\nBuilding things | Somewhere\n"


def test_a_minutes_old_linkedin_post_loses_its_card_header():
    """2026-12-04: the page cut the header at "9h •" but not at "43m •", so a fresh post was stored with the
    headline "Feed post". The helper cuts it too, whatever the page sent."""
    for stamp in ("43m •", "now •", "2h • Edited •", "with Someone Else • 5m •", "3mo •"):
        e = pp.entry({"account": "A", "platform": "linkedin", "id": _li_id(NOW), "text": HEADER + stamp + "\nThe first photograph\nMore"}, now=NOW)
        assert e["title"] == "The first photograph" and "Following" not in e["text"], stamp
    body = pp.entry({"account": "A", "platform": "linkedin", "id": _li_id(NOW), "text": "Opening line\n5m • is not a header here"}, now=NOW)
    assert body["text"].endswith("5m • is not a header here")


def test_a_card_header_that_cannot_be_cut_is_refused():
    """Every such post would be headed "Feed post", and one headline per account is kept: the rest would vanish."""
    assert pp.entry({"account": "A", "platform": "linkedin", "id": _li_id(NOW), "text": HEADER + "A new layout\nwords"}, now=NOW) is None


def test_half_a_character_at_the_cut_is_dropped():
    """The page cut the text by UTF-16 units, which can halve an emoji; a lone half cannot be saved as UTF-8."""
    for tail in ("\ud83c", "�"):
        e = pp.entry({"account": "A", "platform": "linkedin", "id": _li_id(NOW), "text": "The UAE was founded " + tail}, now=NOW)
        assert e["text"] == "The UAE was founded"
        json.dumps(e, ensure_ascii=False).encode("utf-8")


def test_a_stored_post_with_the_header_is_repaired_on_the_next_merge():
    when = NOW - timedelta(hours=1)
    bad = {"account": "A", "platform": "linkedin", "url": "https://www.linkedin.com/feed/update/urn:li:activity:1/",
           "posted": when.isoformat(), "title": "Feed post", "text": HEADER + "43m •\nThe first photograph\nMore"}
    store, added, _ = pp.merge({"posts": [bad]}, [], NOW)
    assert added == 0 and store["posts"][0]["title"] == "The first photograph"
    assert store["posts"][0]["text"] == "The first photograph\nMore"
