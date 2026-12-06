"""People worth following (founder 2026-12-03): posts by named LinkedIn and X accounts, as leads for the news watch.

Neither platform lets a program read another member's posts for free, so the posts are read in the founder's own
Chrome by a daily task on his Mac. That task hands the raw posts to this file's `sync` command, which keeps one
small store (`people_posts.json`, an asset of the `people-watch` release); the weekly ingest and the news watch read
the store with `fetch_people_posts`.

A post is a LEAD, never a source: its figures carry no links, so each claim still has to be found in an article
before it reaches a script (publisher tier C by default; weight below 1).

The top of this file uses only the standard library, so the Mac task can run it on its own:
    python3 people_posts.py sync --repo <owner/name> --input raw.json
`raw.json` is a list of {"account", "platform": "linkedin"|"x", "id", "text"}. X rows also carry "handle";
LinkedIn rows may carry "kind" (activity, ugcPost or share: its page names a fresh post by its ugcPost id).
A post's time is computed here from its id, never taken from a page's "9h" or a model's reading of it.
"""

from __future__ import annotations

import json
import logging
import re
import subprocess
import sys
import zlib
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

TAG, ASSET = "people-watch", "people_posts.json"
TEXT_MAX, TITLE_MAX = 600, 140
KEEP_DAYS, KEEP_POSTS = 21, 2000   # ~150 accounts x 5 posts, read in 3 daily batches
X_EPOCH_MS = 1288834974657
LABEL = {"linkedin": "LinkedIn", "x": "X"}
LINKEDIN_KINDS = ("activity", "ugcPost", "share")
CARD_HEAD, HEAD_LINES = "Feed post", 8
CARD_TIME = re.compile(r"^(?:with .* • )?(?:now|\d+\s?(?:mo|yr|m|h|d|w|s))\s*•", re.I)   # "43m •", "9h • Edited •"


def post_time(platform: str, post_id: str) -> datetime:
    """Both platforms put the creation time in the id's high bits (milliseconds; X counts from its own epoch)."""
    ms = int(post_id) >> 22
    if platform == "x":
        ms += X_EPOCH_MS
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc)


def clean_text(platform: str, text: str) -> str:
    """A post's own words. Half a character left by the page's cut is dropped (it cannot be saved as UTF-8), and a
    LinkedIn card header (name, "• Following", job line, "43m •") is cut off. Empty when the header is there but its
    last line is not found: such a post would be headed "Feed post" like every other one."""
    lines = re.sub(r"[\ud800-\udfff\ufffd]", "", text).splitlines()
    if platform == "linkedin" and lines and lines[0].strip() == CARD_HEAD:
        end = next((i for i, ln in enumerate(lines[:HEAD_LINES]) if CARD_TIME.match(ln.strip())), None)
        if end is None:
            return ""
        lines = lines[end + 1:]
    return re.sub(r"[ \t]+", " ", "\n".join(lines)).strip()


def headline(text: str) -> str:
    return next((ln.strip() for ln in text.splitlines() if ln.strip()), "")[:TITLE_MAX]


def _repaired(post: dict[str, Any]) -> dict[str, Any]:
    """A post stored before 2026-12-04 may still carry the card header: clean it the way a new one is cleaned."""
    text = clean_text(str(post.get("platform") or ""), str(post.get("text") or ""))
    return {**post, "title": headline(text), "text": text} if text and text != post.get("text") else post


def entry(raw: dict[str, Any], now: datetime | None = None) -> dict[str, Any] | None:
    """One stored post from a raw row, or None when the row cannot be trusted (bad id, no words, unknown
    platform, an X row with no handle, a time in the future)."""
    platform, pid = str(raw.get("platform") or "").lower(), str(raw.get("id") or "").strip()
    text = clean_text(platform, str(raw.get("text") or ""))
    account = str(raw.get("account") or "").strip()
    if platform not in LABEL or not pid.isdigit() or not text or not account:
        return None
    try:
        when = post_time(platform, pid)
    except (ValueError, OverflowError, OSError):
        return None
    now = now or datetime.now(timezone.utc)
    if when > now + timedelta(hours=1) or when.year < 2015:
        return None
    if platform == "x":
        handle = str(raw.get("handle") or "").strip().lstrip("@")
        if not re.fullmatch(r"[A-Za-z0-9_]{1,15}", handle):
            return None
        url = f"https://x.com/{handle}/status/{pid}"
    else:
        kind = str(raw.get("kind") or "activity")
        if kind not in LINKEDIN_KINDS:
            return None
        url = f"https://www.linkedin.com/feed/update/urn:li:{kind}:{pid}/"
    return {"account": account, "platform": platform, "url": url, "posted": when.isoformat(), "title": headline(text),
            "text": text[:TEXT_MAX]}


def merge(store: dict[str, Any], raw_rows: list[dict[str, Any]], now: datetime) -> tuple[dict[str, Any], int, int]:
    """(the new store, posts added, rows refused). One copy per link, newest first, old posts dropped."""
    posts = {p["url"]: _repaired(p) for p in store.get("posts") or [] if p.get("url")}
    said = {(p.get("account"), p.get("title")) for p in posts.values()}   # LinkedIn names one post by two ids over time
    added = refused = 0
    for raw in raw_rows:
        e = entry(raw, now)
        if e is None:
            refused += 1
        elif e["url"] not in posts and (e["account"], e["title"]) not in said:
            said.add((e["account"], e["title"]))
            posts[e["url"]] = e
            added += 1
    floor = (now - timedelta(days=KEEP_DAYS)).isoformat()
    kept = sorted((p for p in posts.values() if p.get("posted", "") >= floor), key=lambda p: p["posted"], reverse=True)
    return {"fetched_at": now.isoformat(), "posts": kept[:KEEP_POSTS]}, added, refused


def stale_problems(store: dict[str, Any], now: datetime, max_age_days: float) -> list[str]:
    """The store is only as fresh as the Mac task's last SUCCESSFUL run: say when that was too long ago."""
    at = store.get("fetched_at")
    if not at:
        return ["People posts: the store has never been filled (the Mac task has not run)"]
    age = now - datetime.fromisoformat(at)
    if age > timedelta(days=max_age_days):
        return [f"People posts: last read {age.days} days ago (the Mac task reads LinkedIn and X daily; is the Mac on "
                f"and Chrome signed in?)"]
    return []


def quiet_problems(store: dict[str, Any], accounts: list[dict[str, Any]], now: datetime, quiet_days: float) -> list[str]:
    """Each followed account with no post in the store for `quiet_days` (founder 2026-12-06: three LinkedIn accounts
    yielded nothing for a day and only the run report showed it). An account that rarely posts opts out with
    `quiet_ok: true`. Said only while the store itself is fresh: a stale store is stale_problems' message, not 25."""
    if not store.get("fetched_at") or quiet_days <= 0:
        return []
    latest: dict[str, datetime] = {}
    for post in store.get("posts") or []:
        try:
            when = datetime.fromisoformat(post["posted"])
        except (KeyError, TypeError, ValueError):
            continue
        name = str(post.get("account") or "")
        if name not in latest or when > latest[name]:
            latest[name] = when
    floor = now - timedelta(days=quiet_days)
    out = []
    for a in accounts:
        name = str(a.get("name") or "")
        if not name or a.get("quiet_ok"):
            continue
        last = latest.get(name)
        if last is None or last < floor:
            since = f"last post {(now - last).days} days ago" if last else "no post in the store"
            out.append(f"People posts: {name} ({LABEL.get(str(a.get('platform')), a.get('platform'))}) has "
                       f"{since}; the Mac task may be skipping it (check the run report), or set quiet_ok: true")
    return out


def people_problems(store: dict[str, Any], p: dict[str, Any], now: datetime) -> list[str]:
    """The store's staleness, or, when it is fresh, the followed accounts that went quiet."""
    return stale_problems(store, now, float(p.get("max_age_days", 3))) or \
        quiet_problems(store, p.get("accounts") or [], now, float(p.get("quiet_days", 7)))


def fetch_people_posts(cfg: dict[str, Any], http=None, now: datetime | None = None) -> list[Any]:
    """The stored posts of the accounts still listed in settings, inside the lookback window, as NewsItems."""
    p = (cfg.get("ingestion") or {}).get("people") or {}
    if not p.get("enabled") or not p.get("store_url"):
        return []
    from pipeline.ingestion.ai_filter import is_ai_relevant  # lazy: the Mac task runs this file without the package
    from pipeline.models import NewsItem
    if http is None:
        import requests as http
    now = now or datetime.now(timezone.utc)
    try:
        r = http.get(p["store_url"], timeout=cfg["ingestion"].get("request_timeout_s", 20))
        if r.status_code != 200:
            log.warning("People posts: store answered HTTP %s", r.status_code)
            return []
        store = r.json()
    except Exception as exc:  # noqa: BLE001 — a lead source must never stop the ingest
        log.warning("People posts not read: %s", exc)
        return []
    for msg in people_problems(store, p, now):
        log.warning(msg)
    listed = {str(a.get("name")): a for a in p.get("accounts") or []}
    since = now - timedelta(days=cfg["ingestion"]["lookback_days"])
    items, off_topic = [], 0
    for post in store.get("posts") or []:
        acct = listed.get(post.get("account"))
        try:
            when = datetime.fromisoformat(post["posted"])
        except (KeyError, ValueError):
            continue
        if not acct or when < since or post.get("platform") not in LABEL:
            continue
        # Big names (Bezos, Pichai, Nadella) also post about housing or rockets: only AI posts are leads.
        if not is_ai_relevant(post.get("title", ""), post.get("text", "")):
            off_topic += 1
            continue
        items.append(NewsItem(source=f"{LABEL[post['platform']]} · {post['account']}", source_type=post["platform"],
                              title=post.get("title", ""), summary=post.get("text", ""), url=post["url"], published=when,
                              author=post["account"], source_weight=float(p.get("weight", 0.6)),
                              region=str(acct.get("region") or "")))
    log.info("People posts: %d leads from %d accounts (%d off-topic left out)", len(items),
             len({i.author for i in items}), off_topic)
    return items


# ── The Mac task's side ──────────────────────────────────────────────────────
# ---- daily batches (founder 2026-12-06): ~150 accounts are read a third at a time ----------------------------------

def batch_of(account: dict[str, Any], batches: int) -> int:
    """Stable batch number: from the account's url alone, so adding or removing others never moves it."""
    if batches <= 1:
        return 0
    return zlib.crc32(str(account.get("url") or "").strip().lower().encode("utf-8")) % batches


def todays_accounts(accounts: list[dict[str, Any]], batches: int, day: date) -> list[dict[str, Any]]:
    """The accounts whose batch is today's; `batches` <= 1 means everyone, every day."""
    if batches <= 1:
        return list(accounts)
    today = day.toordinal() % batches
    return [a for a in accounts if batch_of(a, batches) == today]


def _strip_comment(line: str) -> str:
    quote = ""
    for i, ch in enumerate(line):
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        elif ch == "#" and (i == 0 or line[i - 1].isspace()):
            return line[:i]
    return line


def _scalar(text: str) -> Any:
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    low = text.lower()
    if low in ("true", "false"):
        return low == "true"
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if re.fullmatch(r"-?\d*\.\d+", text):
        return float(text)
    return text


def _flow_mapping(text: str) -> dict[str, Any]:
    """`{a: 1, b: "x, y"}` -> dict. Only what the account lines use: scalars, quoted strings."""
    inner = text.strip()[1:-1]
    parts, buf, quote = [], "", ""
    for ch in inner:
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        elif ch == ",":
            parts.append(buf)
            buf = ""
            continue
        buf += ch
    parts.append(buf)
    out: dict[str, Any] = {}
    for part in parts:
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip()] = _scalar(v)
    return out


def people_settings_fallback(text: str) -> dict[str, Any]:
    """The `people:` block of settings.yaml without pyyaml: enabled, batches, and one-line flow-mapping accounts."""
    out: dict[str, Any] = {"accounts": []}
    in_block = False
    for raw in text.splitlines():
        line = _strip_comment(raw).rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip())
        if not in_block:
            in_block = line.strip() == "people:" and indent == 2
            continue
        if indent <= 2:
            break
        s = line.strip()
        if s.startswith("- {") and s.endswith("}"):
            out["accounts"].append(_flow_mapping(s[2:]))
        elif indent == 4 and s.split(":", 1)[0] in ("enabled", "batches") and ":" in s:
            k, v = s.split(":", 1)
            out[k] = _scalar(v)
    return out


def load_people_settings(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    try:
        import yaml
    except ImportError:
        return people_settings_fallback(text)
    return ((yaml.safe_load(text) or {}).get("ingestion") or {}).get("people") or {}


def today_json(settings: Path, day: date) -> str:
    p = load_people_settings(settings)
    if not p.get("enabled", True):
        return "[]"
    rows = todays_accounts(p.get("accounts") or [], int(p.get("batches") or 1), day)
    keep = ("name", "platform", "url", "handle", "region")
    return json.dumps([{k: a.get(k, "") for k in keep if k in a or k != "handle"} for a in rows],
                      ensure_ascii=False, indent=2)


def _gh(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["gh", *args], capture_output=True, text=True)


def sync(repo: str, raw_file: Path, work: Path) -> str:
    """Download the store, merge the raw rows, upload it again. Returns one line saying what happened."""
    work.mkdir(parents=True, exist_ok=True)
    dest = work / ASSET
    dest.unlink(missing_ok=True)
    if _gh("release", "view", TAG, "--repo", repo).returncode != 0:
        made = _gh("release", "create", TAG, "--repo", repo, "--title", "People watch", "--prerelease", "--notes",
                   "Posts by the accounts in ingestion.people (settings.yaml), read on the founder's Mac. Leads only.")
        if made.returncode != 0:
            raise RuntimeError(f"release not created: {made.stderr.strip()[-300:]}")
    got = _gh("release", "download", TAG, "--repo", repo, "--pattern", ASSET, "--dir", str(work), "--clobber")
    store = json.loads(dest.read_text(encoding="utf-8")) if got.returncode == 0 and dest.exists() else {}
    rows = json.loads(raw_file.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        raise RuntimeError("the input must be a JSON list of posts")
    new, added, refused = merge(store, rows, datetime.now(timezone.utc))
    dest.write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
    up = _gh("release", "upload", TAG, str(dest), "--repo", repo, "--clobber")
    if up.returncode != 0:
        raise RuntimeError(f"store not uploaded: {up.stderr.strip()[-300:]}")
    return f"people posts: {len(rows)} read, {added} new, {refused} refused, {len(new['posts'])} kept"


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["sync", "today"])
    ap.add_argument("--repo")
    ap.add_argument("--input", type=Path)
    ap.add_argument("--settings", type=Path)
    ap.add_argument("--date", help="YYYY-MM-DD (default: today)")
    ap.add_argument("--work", type=Path, default=Path.home() / ".cache" / "people-watch")
    a = ap.parse_args()
    if a.command == "today":
        if not a.settings:
            ap.error("today needs --settings")
        print(today_json(a.settings, date.fromisoformat(a.date) if a.date else date.today()))
        sys.exit(0)
    if not (a.repo and a.input):
        ap.error("sync needs --repo and --input")
    try:
        print(sync(a.repo, a.input, a.work))
    except Exception as exc:  # noqa: BLE001
        print(f"FAILED: {exc}")
        sys.exit(1)
