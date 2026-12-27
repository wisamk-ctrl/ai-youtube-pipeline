"""Firecrawl beyond single page reads (founder 2026-12-27): pages are not paid for twice, the keyword list carries
Google's monthly searches, and TikTok's public view counts are read daily."""
import csv
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

from pipeline import firecrawl
from pipeline.ingestion import articles
from pipeline.models import NewsItem
from pipeline.publish import keywords, search_volume

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 27, tzinfo=timezone.utc)
CFG = {"volume_days": 30, "volume_calls_per_month": 4}


def _views():
    spec = importlib.util.spec_from_file_location("tiktok_views", ROOT / "scripts" / "tiktok_views.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── pages already read ───────────────────────────────────────────────────────
class _Http:
    def __init__(self, fail=()):
        self.urls, self.fail = [], fail

    def post(self, url, headers=None, json=None, timeout=None):
        self.urls.append(json["url"])
        if json["url"] in self.fail:
            raise TimeoutError("slow")
        body = {"data": {"markdown": f"The whole article found at {json['url']}, in full sentences.\n" * 4}}
        return type("R", (), {"raise_for_status": lambda s: None, "json": lambda s: body})()


def _item(url):
    return NewsItem(source="WAM", source_type="rss", title="t", url=url, summary="headline", published=NOW)


@pytest.fixture
def pages(monkeypatch, tmp_path):
    monkeypatch.setattr(articles, "ARTICLE_CACHE", tmp_path / "c" / "firecrawl.json")
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc")
    monkeypatch.delenv("NO_SPEND", raising=False)

    def run(urls, http, **opts):
        monkeypatch.setattr(articles, "_FIRECRAWL_USED", [0])      # a new run
        items = [_item(u) for u in urls]
        n = articles.firecrawl_fetch(items, {"max_per_run": 2, "remember_days": 5, **opts}, 2500, http=http)
        return n, items
    return run


W = [f"https://www.wam.ae/en/article/{n}" for n in "abcd"]


def test_a_page_already_read_takes_no_slot_so_the_next_ones_are_read(pages):
    http = _Http()
    assert pages(W, http)[0] == 2 and http.urls == W[:2]
    n, items = pages(W, http)
    assert http.urls == W and n == 4 and all("whole article" in i.summary for i in items)


def test_a_failed_page_waits_and_a_damaged_memory_is_dropped(pages, monkeypatch):
    http = _Http(fail=W[:1])
    pages(W[:1], http)
    pages(W[:1], http)
    assert http.urls == W[:1]
    later = articles.time.time() + 7 * 3600
    monkeypatch.setattr(articles.time, "time", lambda: later)
    pages(W[:1], http)
    assert len(http.urls) == 2
    articles.ARTICLE_CACHE.write_text("not json")
    assert pages(W[1:2], http)[0] == 1


def test_article_text_never_reaches_the_public_repo():
    assert ".article-cache/" in (ROOT / ".gitignore").read_text().splitlines()


# ── Google searches a month ──────────────────────────────────────────────────
def _volumes(calls, status=20000):
    def call(provider, capability, options):
        calls.append(options)
        return {"tasks": [{"status_code": status, "result": [
            {"keyword": k, "search_volume": None if k == "rare" else 100 * len(k)} for k in options["keywords"]]}]}
    return call


def test_one_call_per_country_then_the_figures_are_reused(tmp_path):
    calls, store = [], tmp_path / "v.json"
    got = search_volume.lookup(["ChatGPT", "rare", "bad, term?"], ["AE", "SA"], CFG, NOW, store, _volumes(calls))
    assert [c["location_code"] for c in calls] == [2784, 2682] and calls[0]["keywords"] == ["chatgpt", "rare"]
    assert got == {"ChatGPT": {"AE": 700, "SA": 700}, "rare": {"AE": None, "SA": None}}
    assert search_volume.lookup(["ChatGPT"], ["AE", "SA"], CFG, NOW, store, _volumes(calls))["ChatGPT"]["AE"] == 700
    assert len(calls) == 2


def test_the_monthly_cap_holds_even_when_calls_fail(tmp_path):
    calls, store = [], tmp_path / "v.json"
    for n in range(5):
        assert search_volume.lookup([f"t{n}"], ["AE", "SA"], CFG, NOW, store, _volumes(calls, 40000)) == {}
    assert len(calls) == 4


def test_no_key_means_no_call_and_no_file(tmp_path, monkeypatch):
    monkeypatch.delenv("FIRECRAWL_API_KEY", raising=False)
    assert search_volume.lookup(["x"], ["AE"], CFG, NOW, tmp_path / "v.json") == {}
    assert not (tmp_path / "v.json").exists()


def test_the_report_shows_the_figures_and_flags_a_title_nobody_searches():
    vol = {"ai news": {"AE": 1000, "SA": 500}, "ChatGPT": {"AE": 9140000}}
    out = "\n".join(search_volume.lines(["ai news", "ChatGPT", "x"], vol, "AI news today", ["AE", "SA"]))
    assert "| ChatGPT | 9,140,000 | not checked |" in out and "| x |" not in out
    assert "«ai news» (1,000); «ChatGPT» draws 9,140,000" in out
    assert "Title demand" not in "\n".join(search_volume.lines(["ChatGPT"], vol, "", ["AE"]))      # --terms has no title
    assert "not checked this run" in "\n".join(search_volume.lines(["x"], {}, "x", ["AE"]))


def test_an_edition_asks_only_for_its_own_language(tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(search_volume, "lookup", lambda terms, regions, cfg: asked.extend(terms) or {})
    monkeypatch.setattr(keywords.time, "sleep", lambda s: None)
    (tmp_path / "plan.json").write_text(json.dumps({"episode_title_en": "AI news", "tags": ["OpenAI", "أنثروبيك"]}))
    keywords.run(tmp_path, {"keywords": CFG}, fetch=lambda t, lang, g: [t])
    assert "OpenAI" in asked and not any(keywords.language(t) == "ar" for t in asked)


# ── TikTok ───────────────────────────────────────────────────────────────────
def _page(ids, more, cursor="9"):
    return {"has_more": more, "max_cursor": cursor, "aweme_list": [
        {"aweme_id": i, "desc": f"post {i}", "statistics": {"play_count": int(i) * 10, "digg_count": 1}} for i in ids]}


def test_tiktok_pages_are_followed_and_a_failed_page_keeps_what_was_read():
    asked, answers = [], [_page(["1", "2"], 1), _page(["3"], 1), None]
    got = _views().read("me", 5, call=lambda p, c, o: asked.append(o) or answers[len(asked) - 1])
    assert [p["id"] for p in got] == ["1", "2", "3"] and got[2]["views"] == 30
    assert "max_cursor" not in asked[0] and asked[1]["max_cursor"] == "9" and len(asked) == 3
    assert _views().read("me", 3, call=lambda *a: None) == []


def test_tiktok_rows_are_refreshed_and_everything_else_is_kept():
    tv = _views()
    row = {"read_at": "2026-12-14", "metric": "views", "date": "2026-12-01", "url": "", "title": "Kept title"}
    store = {"latest": [{**row, "platform": "TikTok", "id": "1", "value": 5}, {**row, "platform": "TikTok", "id": "8", "value": 7},
                        {**row, "platform": "Facebook", "id": "1", "value": 3}], "history": [{"read_at": "2026-12-14", "totals": []}]}
    out = tv.merge(store, tv.read("me", 1, call=lambda *a: _page(["1", "2"], 0)), [], "2026-12-27", "me")
    by = {(r["platform"], r["id"]): r for r in out["latest"]}
    assert by["TikTok", "1"]["value"] == 10 and by["TikTok", "1"]["title"] == "Kept title"
    assert by["TikTok", "1"]["date"] == "2026-12-01" and by["TikTok", "8"]["value"] == 7
    assert by["Facebook", "1"]["value"] == 3 and by["TikTok", "2"]["value"] == 20 and out["history"] == store["history"]


def test_the_daily_file_has_one_row_a_post_a_day(tmp_path):
    tv, path = _views(), tmp_path / "d.csv"
    posts = tv.read("me", 1, call=lambda *a: _page(["1", "2"], 0))
    for day in ("2026-12-27", "2026-12-28", "2026-12-28"):
        tv.append_day(path, posts, day)
    assert [r["read_at"] for r in csv.DictReader(path.open())] == ["2026-12-27"] * 2 + ["2026-12-28"] * 2


# ── the call itself, and the wiring ──────────────────────────────────────────
def test_a_refused_call_gives_nothing_and_never_logs_the_key(monkeypatch, caplog):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-secret")
    monkeypatch.delenv("NO_SPEND", raising=False)

    def answer(body):
        return type("H", (), {"post": staticmethod(lambda *a, **k: type("R", (), {
            "raise_for_status": lambda s: None, "json": lambda s: body})())})
    assert firecrawl.tool("p", "c", {}, http=answer({"data": {"alexandria": [{"data": {"a": 1}}]}})) == {"a": 1}
    assert firecrawl.tool("p", "c", {}, http=answer({"data": {"alexandria": [{"error": "no credits"}]}})) is None
    assert "fc-secret" not in caplog.text


def test_workflows_only_save_from_main_and_carry_the_key():
    wf = {n: yaml.safe_load((ROOT / ".github/workflows" / f"{n}.yml").read_text()) for n in ("channel", "keywords", "weekly")}
    steps = [s for w in wf.values() for j in w["jobs"].values() for s in j.get("steps", [])]
    saves = [s for s in steps if s.get("name") in ("Keep the search figures", "Keep the numbers", "Keep the subscriber list (private repo)")]
    assert len(saves) == 5 and all("refs/heads/main" in s["if"] for s in saves)
    users = [s for s in steps if "scripts/keywords.py" in s.get("run", "") or "tiktok_views.py" in s.get("run", "")]
    assert len(users) == 4 and all("FIRECRAWL_API_KEY" in s["env"] for s in users)
