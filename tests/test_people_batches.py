"""Daily batches of the people watch (founder 2026-12-06): ~150 accounts, one third read per day."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import yaml

from pipeline.ingestion import people_posts as pp

SETTINGS = Path(__file__).resolve().parents[1] / "config/settings.yaml"
SCRIPT = Path(__file__).resolve().parents[1] / "pipeline/ingestion/people_posts.py"


def _real() -> dict:
    return yaml.safe_load(SETTINGS.read_text(encoding="utf-8"))["ingestion"]["people"]


def _fake(n: int) -> list[dict]:
    return [{"name": f"P{i}", "platform": "x", "url": f"https://x.com/person{i}"} for i in range(n)]


def test_batch_is_stable_when_accounts_are_added_or_removed():
    base = _fake(60)
    before = {a["url"]: pp.batch_of(a, 3) for a in base}
    grown = base + [{"name": "New", "platform": "x", "url": "https://x.com/new"}]
    assert all(pp.batch_of(a, 3) == before[a["url"]] for a in grown[:60])
    assert all(pp.batch_of(a, 3) == before[a["url"]] for a in base[10:])
    assert pp.batch_of({"url": "HTTPS://X.com/Person1"}, 3) == pp.batch_of({"url": "https://x.com/person1"}, 3)


def test_every_account_lands_in_exactly_one_batch_over_consecutive_days():
    accounts = _real()["accounts"]
    for start in (date(2026, 12, 6), date(2026, 12, 7), date(2027, 1, 1)):
        seen = [a["url"] for d in range(3)
                for a in pp.todays_accounts(accounts, 3, date.fromordinal(start.toordinal() + d))]
        assert sorted(seen) == sorted(a["url"] for a in accounts)


def test_one_batch_or_fewer_means_everyone():
    accounts = _fake(7)
    assert pp.todays_accounts(accounts, 1, date(2026, 12, 6)) == accounts
    assert pp.todays_accounts(accounts, 0, date(2026, 12, 6)) == accounts


def test_batches_are_roughly_balanced():
    sizes = [0, 0, 0]
    for a in _fake(150):
        sizes[pp.batch_of(a, 3)] += 1
    assert min(sizes) >= 35 and max(sizes) <= 65, sizes


def test_quiet_threshold_outlasts_the_rotation():
    p = _real()
    assert p["batches"] == 3
    assert p["quiet_days"] > p["batches"]        # an account is read every `batches` days: quiet must outlast it
    assert p["quiet_days"] >= p["batches"] + 2   # ...with room for a missed Mac day or two
    assert pp.KEEP_POSTS >= 150 * 5 and pp.KEEP_DAYS >= p["quiet_days"]


def test_the_fallback_parser_matches_yaml_on_the_real_settings():
    real = _real()
    got = pp.people_settings_fallback(SETTINGS.read_text(encoding="utf-8"))
    assert got["enabled"] is real["enabled"]
    assert got["batches"] == real["batches"]
    assert got["accounts"] == real["accounts"]


def test_the_fallback_parser_handles_comments_quotes_and_booleans():
    text = ('ingestion:\n  people:\n    enabled: true\n    batches: 2\n    accounts:\n'
            '      - {name: "A, B", platform: x, handle: ab, url: "https://x.com/ab#top", region: "", quiet_ok: true}  # a, b\n'
            '  other:\n    accounts:\n      - {name: Nope, platform: x, url: "https://x.com/nope"}\n')
    got = pp.people_settings_fallback(text)
    assert got["batches"] == 2
    assert got["accounts"] == [{"name": "A, B", "platform": "x", "handle": "ab", "url": "https://x.com/ab#top",
                                "region": "", "quiet_ok": True}]


def test_today_cli_prints_the_days_accounts_as_json():
    real = _real()

    def run(day: str) -> list[dict]:
        r = subprocess.run([sys.executable, str(SCRIPT), "today", "--settings", str(SETTINGS), "--date", day],
                           capture_output=True, text=True, check=True)
        return json.loads(r.stdout)

    rows = run("2026-12-06")
    want = pp.todays_accounts(real["accounts"], real["batches"], date(2026, 12, 6))
    assert [r["url"] for r in rows] == [a["url"] for a in want]
    assert all({"name", "platform", "url", "region"} <= set(r) for r in rows)
    x = next(r for d in ("2026-12-06", "2026-12-07", "2026-12-08") for r in run(d) if r["platform"] == "x")
    assert x["handle"]
