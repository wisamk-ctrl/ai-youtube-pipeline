"""Reach on the platforms whose APIs refuse view counts (pipeline/publish/reach.py): the weekly browser read
of the founder's own TikTok, Instagram, Facebook and LinkedIn pages, turned into dashboard files."""
import csv

import pytest

from pipeline.publish import reach

QUEUE = [
    {"title": "Air Force Cloud Hack Reported", "due": "2026-11-28T11:26:22Z", "posts": {
        "tiktok": {"status": "posted", "url": "https://tiktok.com/@aithisweek/video/7713182412078927122"},
        "instagram": {"status": "posted", "url": "https://www.instagram.com/reel/DgSJQSXRlUc/"},
        "facebook": {"status": "posted", "video_id": "1931959254853739"},
        "linkedin": {"status": "posted", "url": "https://www.linkedin.com/feed/update/urn:li:ugcPost:1"}}},
    {"title": "Air Force Cloud", "due": "2026-11-27T09:00:00Z", "posts": {}},
    {"title": "Microsoft Shares Fall 13%", "due": "2026-11-28T08:00:00Z", "posts": {
        "tiktok": {"status": "posted", "url": "https://tiktok.com/@aithisweek/video/7712663994108103957"}}},
]
READ = {
    "tiktok": [{"id": "7713182412078927122", "value": "19"}, {"id": "7712663994108103957", "value": "1.2K"},
               {"id": "999", "value": "40", "title": "An old one"}],
    "instagram": [{"id": "DgSJQSXRlUc", "value": "22"}],
    "facebook": [{"id": "1931959254853739", "value": "1"}],
    "linkedin": [{"value": "1,017", "context": "#GCC … more Air Force Cloud Hack Reported 1"}],
}


def test_numbers_as_the_pages_print_them():
    assert [reach.number(s) for s in ("19", " 1,017 ", "1.2K", "3M", "2.5k")] == [19, 1017, 1200, 3000000, 2500]
    assert reach.number("") is None and reach.number(None) is None and reach.number("views") is None


def test_rows_match_each_reading_to_its_short():
    rows = reach.rows(READ, QUEUE, "2026-11-28")
    by = {(r["platform"], r["id"]): r for r in rows}
    tt = by[("TikTok", "7713182412078927122")]
    assert (tt["value"], tt["metric"], tt["title"], tt["date"]) == (19, "views", "Air Force Cloud Hack Reported",
                                                                    "2026-11-28")
    assert by[("TikTok", "7712663994108103957")]["value"] == 1200
    assert by[("TikTok", "999")]["title"] == "An old one"          # not in the queue: the page's own title
    assert by[("Instagram", "DgSJQSXRlUc")]["metric"] == "plays"
    assert by[("Facebook", "1931959254853739")]["title"] == "Air Force Cloud Hack Reported"
    li = [r for r in rows if r["platform"] == "LinkedIn"][0]
    assert (li["value"], li["metric"]) == (1017, "impressions")
    assert li["title"] == "Air Force Cloud Hack Reported"           # the longest title in the text wins
    assert all(r["read_at"] == "2026-11-28" for r in rows)


def test_totals_are_computed_per_platform():
    t = {r["platform"]: r for r in reach.totals(reach.rows(READ, QUEUE, "2026-11-28"))}
    assert t["TikTok"] == {"platform": "TikTok", "metric": "views", "posts": 3, "total": 1259, "median": 40,
                           "best": 1200, "at_100_plus": 1}
    assert t["LinkedIn"]["total"] == 1017 and t["Instagram"]["posts"] == 1


def test_a_platform_that_gave_nothing_keeps_its_last_numbers_and_is_named():
    store = reach.record({}, READ, QUEUE, "2026-11-21")
    assert reach.missing(READ) == []
    later = dict(READ, tiktok=[], linkedin=[{"value": "", "context": "x"}])
    assert reach.missing(later) == ["tiktok", "linkedin"]
    store = reach.record(store, later, QUEUE, "2026-11-28")
    latest = store["latest"]
    assert {r["read_at"] for r in latest if r["platform"] == "TikTok"} == {"2026-11-21"}     # kept, not wiped
    assert {r["read_at"] for r in latest if r["platform"] == "Instagram"} == {"2026-11-28"}
    assert [h["read_at"] for h in store["history"]] == ["2026-11-21", "2026-11-28"]
    assert "TikTok" not in {t["platform"] for t in store["history"][-1]["totals"]}           # no invented week


def test_reading_twice_on_one_day_replaces_that_day():
    store = reach.record({}, READ, QUEUE, "2026-11-28")
    store = reach.record(store, READ, QUEUE, "2026-11-28")
    assert len(store["history"]) == 1


def test_writes_the_dashboard_files(tmp_path):
    store = reach.record({}, READ, QUEUE, "2026-11-28")
    reach.write_files(tmp_path, store)
    with open(tmp_path / "reach.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert list(rows[0]) == ["read_at", "platform", "metric", "value", "title", "date", "url", "id"]
    assert len(rows) == 6
    with open(tmp_path / "reach_history.csv", newline="", encoding="utf-8") as f:
        hist = list(csv.DictReader(f))
    assert list(hist[0]) == ["read_at", "platform", "metric", "posts", "total", "median", "best", "at_100_plus"]
    assert {h["platform"] for h in hist} == {"TikTok", "Instagram", "Facebook", "LinkedIn"}


def test_an_unknown_platform_is_refused():
    with pytest.raises(ValueError):
        reach.rows({"snapchat": [{"id": "1", "value": "2"}]}, QUEUE, "2026-11-28")
