"""Followers off YouTube and YouTube thumbnail impressions (pipeline/publish/growth.py, founder 2026-12-08).
Fake HTTP only: nothing here proves what the live APIs answer."""
import csv

from pipeline.publish import dashboard as db
from pipeline.publish import growth, packaging


class R:
    def __init__(self, code=200, data=None, text="", url=""):
        self.status_code, self._d, self.text, self.url = code, data if data is not None else {}, text, url
    def json(self): return self._d


class Http:
    """Answers by the first matching piece of the address; records every call."""
    def __init__(self, routes): self.routes, self.calls = routes, []
    def _answer(self, verb, url, **kw):
        self.calls.append((verb, url, kw))
        for part, r in self.routes:
            if part in url:
                return r(kw) if callable(r) else r
        return R(404, {"error": {"message": "unknown"}})
    def get(self, url, params=None, headers=None, timeout=None): return self._answer("GET", url, params=params)
    def post(self, url, json=None, data=None, headers=None, timeout=None): return self._answer("POST", url, json=json, data=data)


class Via:
    def __init__(self, answers): self.answers, self.calls = answers, []
    def _run(self, slug, **kw):
        self.calls.append((slug, kw))
        a = self.answers[slug]
        a = a(kw) if callable(a) else a
        if isinstance(a, Exception):
            raise a
        return a


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ── Followers ────────────────────────────────────────────────────────────────
def test_instagram_and_facebook_with_their_own_tokens():
    h = Http([("graph.instagram.com", R(data={"followers_count": 412, "id": "1"})),
              ("graph.facebook.com", R(data={"fan_count": 88, "id": "P"}))])
    got = growth.followers({"INSTAGRAM_TOKEN": "i", "FACEBOOK_PAGE_TOKEN": "f", "FACEBOOK_PAGE_ID": "P"}, http=h,
                           say=lambda s: None)
    assert got == {"instagram": 412, "facebook": 88, "tiktok": None, "linkedin": None}
    assert h.calls[0][2]["params"]["fields"] == "followers_count"
    assert h.calls[1][1].endswith("/P") and h.calls[1][2]["params"]["fields"] == "followers_count,fan_count"
    assert len(h.calls) == 2                                   # TikTok is not asked without its secrets


def test_through_composio_when_there_is_no_token():
    via = Via({"INSTAGRAM_GET_USER_INFO": {"data": {"followers_count": "1,204"}},
               "FACEBOOK_LIST_MANAGED_PAGES": {"data": [{"id": "1", "followers_count": 5},
                                                         {"id": "2", "followers_count": 61, "fan_count": 60}]}})
    got = growth.followers({"FACEBOOK_PAGE_ID": "2"}, http=Http([]), via=via, say=lambda s: None)
    assert got["instagram"] == 1204 and got["facebook"] == 61
    assert growth.facebook_composio(via, "") is None           # two Pages and none named: no guess


def test_composio_instagram_falls_back_to_the_bare_call():
    via = Via({"INSTAGRAM_GET_USER_INFO": lambda kw: RuntimeError("unknown argument") if kw else {"followers_count": 9}})
    assert growth.instagram_composio(via) == 9 and len(via.calls) == 2


def test_a_refusal_leaves_the_cell_empty_and_is_logged():
    h = Http([("graph.instagram.com", R(400, {"error": {"message": "(#10) no permission", "code": 10}})),
              ("graph.facebook.com", R(data={"id": "P"}))])   # answered, but without the field
    via = Via({"INSTAGRAM_GET_USER_INFO": RuntimeError("Composio: not successful"),
               "FACEBOOK_LIST_MANAGED_PAGES": {"data": []}})
    said = []
    got = growth.followers({"INSTAGRAM_TOKEN": "i", "FACEBOOK_PAGE_TOKEN": "f", "FACEBOOK_PAGE_ID": "P"}, http=h,
                           via=via, say=said.append)
    assert got == {"instagram": None, "facebook": None, "tiktok": None, "linkedin": None}
    assert any("no permission" in s for s in said) and any("no count in the answer" in s for s in said)


def test_tiktok_count_and_its_missing_scope():
    ok = Http([("/v2/oauth/token/", R(data={"access_token": "A", "refresh_token": "R"})),
               ("/v2/user/info/", R(data={"data": {"user": {"follower_count": 2310}}, "error": {"code": "ok"}}))])
    env = {"TIKTOK_CLIENT_KEY": "k", "TIKTOK_CLIENT_SECRET": "s", "TIKTOK_REFRESH_TOKEN": "R"}
    assert growth.followers(env, http=ok, say=lambda s: None)["tiktok"] == 2310
    refused = Http([("/v2/oauth/token/", R(data={"access_token": "A", "refresh_token": "R"})),
                    ("/v2/user/info/", R(401, {"error": {"code": "scope_not_authorized", "message": "user.info.stats"}}))])
    said = []
    assert growth.followers(env, http=refused, say=said.append)["tiktok"] is None
    assert "user.info.stats" in said[0]
    soft = Http([("/v2/user/info/", R(data={"data": {}, "error": {"code": "scope_not_authorized", "message": "no"}}))])
    try:
        growth.tiktok_followers("A", http=soft)
        raise AssertionError("an error inside an HTTP 200 must not read as a count")
    except RuntimeError as exc:
        assert "scope_not_authorized" in str(exc)


def test_only_whole_numbers_count():
    assert [growth._count(x) for x in (12, "12", "1,200", None, "", True, "n/a", -1)] == \
        [12, 12, 1200, None, None, None, None, None]


def test_follower_history_one_row_a_day_and_platforms_file(tmp_path):
    f = tmp_path / "followers.csv"
    db.append_followers(f, "2026-12-08", {"youtube": "59", "instagram": 40, "tiktok": None})
    db.append_followers(f, "2026-12-08", {"youtube": "60", "instagram": None})     # refused later the same day
    db.append_followers(f, "2026-12-09", {"youtube": "61", "instagram": 44})
    assert [(r["date"], r["platform"], r["followers"]) for r in read(f)] == [
        ("2026-12-08", "instagram", "40"), ("2026-12-08", "youtube", "60"),
        ("2026-12-09", "instagram", "44"), ("2026-12-09", "youtube", "61")]
    db.write_files(tmp_path / "d", as_of="2026-12-08", channel={"subscriberCount": "59"}, analytics=None,
                   videos=[("Episode", "Ep", 5, 1, 0, 0, "abc")], retention=[], queue=[], runs=[],
                   followers={"instagram": 40, "facebook": None, "tiktok": None, "linkedin": None},
                   video_reach={"abc": {"impressions": 900, "ctr_pct": 4.25}})
    p = {r["platform"]: r for r in read(tmp_path / "d" / "platforms.csv")}
    assert (p["YouTube"]["followers"], p["Instagram"]["followers"], p["Facebook"]["followers"]) == ("59", "40", "")
    assert p["LinkedIn"]["followers"] == "" and "read by hand" in p["LinkedIn"]["note"].lower()
    assert p["WhatsApp"]["followers"] == ""
    assert {(r["platform"], r["followers"]) for r in read(tmp_path / "d" / "followers.csv")} == \
        {("youtube", "59"), ("instagram", "40")}
    v = read(tmp_path / "d" / "youtube_videos.csv")[0]
    assert (v["impressions"], v["ctr_pct"]) == ("900", "4.25")


# ── Impressions and click-through ────────────────────────────────────────────
CSV1 = ("date,channel_id,video_id,video_thumbnail_impressions,video_thumbnail_impressions_ctr\n"
        "20261201,UC1,abc,100,0.05\n20261201,UC1,def,40,0.1\n20261201,UC1,,7,0.1\n20261201,UC1,bad,n/a,0.1\n")
CSV2 = ("video_thumbnail_impressions_ctr,video_id,date,video_thumbnail_impressions\n0.02,abc,20261202,300\n")


def test_report_file_is_read_by_its_header():
    rows = growth.parse_reach(CSV1, "2026-12-03T08:00:00Z")
    assert [(r["date"], r["video_id"], r["impressions"], r["ctr"]) for r in rows] == \
        [("2026-12-01", "abc", 100, 0.05), ("2026-12-01", "def", 40, 0.1)]
    assert growth.parse_reach(CSV2)[0]["impressions"] == 300
    assert growth.parse_reach("date,video_id\n20261201,abc\n") == []       # no impressions column: nothing claimed


def test_rate_is_clicks_over_impressions_and_a_reissued_day_replaces_the_old():
    rows = growth.parse_reach(CSV1, "t1") + growth.parse_reach(CSV2, "t1")
    got = growth.video_reach(rows)
    assert got["abc"] == {"impressions": 400, "ctr_pct": 2.75} and got["def"] == {"impressions": 40, "ctr_pct": 10.0}
    again = growth.merge_reach(rows, [{"date": "2026-12-01", "video_id": "abc", "impressions": 120, "ctr": 0.05,
                                      "report_created": "t2"}])
    assert [(r["date"], r["video_id"]) for r in again] == [("2026-12-01", "abc"), ("2026-12-02", "abc")]
    per_cent = [{"video_id": "x", "impressions": 200, "ctr": 4.5}, {"video_id": "x", "impressions": 200, "ctr": 0.5}]
    assert growth.video_reach(per_cent)["x"]["ctr_pct"] == 2.5
    assert growth.video_reach([{"video_id": "y", "impressions": 10, "ctr": ""}])["y"] == {"impressions": 10, "ctr_pct": None}


def test_reach_type_comes_from_youtubes_own_list():
    assert growth.reach_type([{"id": "channel_basic_a3"}, {"id": "channel_reach_basic_a1"}]) == "channel_reach_basic_a1"
    assert growth.reach_type([{"id": "channel_basic_a3"}]) == ""
    assert growth.reach_type([{"id": "channel_reach_basic_a1", "deprecateTime": "2027-01-01T00:00:00Z"}]) == ""


def test_first_run_makes_the_job_and_later_runs_read_only_new_files(tmp_path):
    f = tmp_path / "youtube_reach_daily.csv"
    first = Http([("/reportTypes", R(data={"reportTypes": [{"id": "channel_reach_basic_a1"}]})),
                  ("/jobs", lambda kw: R(data={"id": "J1"}) if kw.get("json") else R(data={}))])
    assert "created" in growth.update_reach(f, "tok", http=first, say=lambda s: None)
    assert [c for c in first.calls if c[0] == "POST"][0][2]["json"]["reportTypeId"] == "channel_reach_basic_a1"
    assert not f.exists()
    later = Http([("/jobs/J1/reports", R(data={"reports": [
                      {"id": "r2", "createTime": "2026-12-04T08:00:00Z", "downloadUrl": "https://dl/two"},
                      {"id": "r1", "createTime": "2026-12-03T08:00:00Z", "downloadUrl": "https://dl/one"}]})),
                  ("/jobs", R(data={"jobs": [{"id": "J0", "reportTypeId": "channel_basic_a3"},
                                             {"id": "J1", "reportTypeId": "channel_reach_basic_a1"}]})),
                  ("dl/one", R(text=CSV1)), ("dl/two", R(text=CSV2))])
    assert growth.update_reach(f, "tok", http=later, say=lambda s: None) == "2 new report files, 3 daily rows added"
    assert not [c for c in later.calls if c[0] == "POST"]                  # the job is never made twice
    assert growth.video_reach(growth.read_reach(f))["abc"] == {"impressions": 400, "ctr_pct": 2.75}
    later.calls.clear()
    growth.update_reach(f, "tok", http=later, say=lambda s: None)
    asked = [c for c in later.calls if "/reports" in c[1]][0]
    assert asked[2]["params"]["createdAfter"] == "2026-12-04T08:00:00Z"
    assert not [c for c in later.calls if "dl/" in c[1]]                   # files already held are not fetched again


def test_a_refused_reporting_api_is_recorded_not_raised(tmp_path):
    f = tmp_path / "x.csv"
    no = Http([("/jobs", R(403, text="Insufficient Permission"))])
    assert growth.update_reach(f, "tok", http=no, say=lambda s: None).startswith("not available: HTTP 403")
    none = Http([("/reportTypes", R(data={"reportTypes": [{"id": "channel_basic_a3"}]})), ("/jobs", R(data={}))])
    assert growth.update_reach(f, "tok", http=none, say=lambda s: None).startswith("not available")
    assert not f.exists() and growth.video_reach(growth.read_reach(f)) == {}


# ── Packaging feedback ───────────────────────────────────────────────────────
def test_click_through_section_needs_eight_videos_with_data():
    vid = lambda i, shown, ctr: {"type": "Short", "title": f"Story {i}", "views": "10", "views_first_2_days": "10",   # noqa: E731
                                 "impressions": str(shown), "ctr_pct": str(ctr)}
    seven = [vid(i, 200, 2 + i) for i in range(7)] + [vid(7, 10, 50), vid(8, 300, "")]
    assert "Click-through" not in packaging.feedback(seven, [])           # few impressions or no rate: not data
    text = packaging.feedback([*seven[:7], vid(9, 500, 0.4)], [])
    part = text.split("## Click-through")[1]
    assert "8 videos" in part
    assert part.split("Clicked most:")[1].strip().splitlines()[0] == "- Story 6 (8.0% of 200 impressions)"
    assert part.split("Clicked least:")[1].strip().splitlines()[-1] == "- Story 9 (0.4% of 500 impressions)"
