"""Facebook Stories and picture posts (pipeline/publish/facebook_posts.py, founder 2026-12-25).

    python scripts/facebook.py due                 what an hourly run has to do (story= and post=, for the workflow)
    python scripts/facebook.py run                 send the next due Story and the next due approved post
    python scripts/facebook.py story <queue id>    send one posted Short as a Story now, switch on or off (once)
    python scripts/facebook.py draft [week]        write the week's slides if missing, render them, open the issue
    python scripts/facebook.py approve             act on the founder's reply (env TITLE and REPLY)
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from pipeline.publish import facebook_posts as fp  # noqa: E402

LEDGER = ROOT / "data" / "facebook.json"
QUEUE = ROOT / "data" / "social_queue.json"
RELEASES = ROOT / "data" / "releases.json"


def settings() -> dict:
    import yaml
    return yaml.safe_load((ROOT / "config" / "settings.yaml").read_text(encoding="utf-8"))


def _json(path: Path) -> list:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def seconds(url: str) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", url],
                       capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise RuntimeError(f"length not read: {r.stderr.strip()[-200:]}")
    return float(r.stdout.strip())


def todo(cfg: dict, ledger: dict, now: datetime) -> tuple[list[dict], list[str]]:
    s = cfg.get("social", {})
    return (fp.due_stories(_json(QUEUE), ledger, now) if s.get("facebook_stories") else [],
            fp.due_posts(ledger, now) if s.get("facebook_posts") else [])


def claim(key: str, r: dict) -> None:
    """Write "sending" to main before anything is published: a runner that dies afterwards leaves its mark there."""
    fp.put(LEDGER, key, r)
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    for k, v in (("user.name", "weekly-roundup[bot]"), ("user.email", "bot@users.noreply.github.com")):
        subprocess.run(["git", "config", k, v], cwd=ROOT, check=True)       # in the repo: push_main.sh's rebase needs it too
    subprocess.run(["git", "add", str(LEDGER)], cwd=ROOT, check=True)
    subprocess.run(["git", "commit", "-q", "-m", f"facebook: sending {key}"], cwd=ROOT, check=True)
    if subprocess.run(["bash", "scripts/push_main.sh"], cwd=ROOT).returncode:
        subprocess.run(["git", "reset", "-q", "--hard", "HEAD~1"], cwd=ROOT, check=True)
        raise RuntimeError("could not push data/facebook.json to main")


def send_story(e: dict, ledger: dict, fb, now: datetime) -> str:
    key = f"story:{e['id']}"
    length = seconds(e["url"])
    if not 3 <= length <= fp.MAX_STORY_S:
        ledger[key] = {"status": "skipped", "note": f"{length:.0f} s: a Story takes 3 to {fp.MAX_STORY_S} s"}
        return f"⏭️ {key}: {ledger[key]['note']}"
    return fp.send(key, ledger, fb, lambda: fb.post_story(e["url"]), lambda k: claim(k, ledger[k]), now)


def words_id(edition: str) -> str:
    return hashlib.sha256((ROOT / "reviewed" / edition / "carousel.json").read_bytes()).hexdigest()[:16]


def week_data(edition: str) -> dict:
    """The edition's slides; refused before its episode is public or when a figure on them is not in its script."""
    from pipeline.publish import carousel
    from pipeline.script_format import spoken_text
    if not link(edition):
        raise ValueError(f"{edition}: its episode is not public yet")
    d = ROOT / "reviewed" / edition
    data = json.loads((d / "carousel.json").read_text(encoding="utf-8"))
    script = spoken_text((d / "script.md").read_text(encoding="utf-8")) + "\n" + carousel.twin_script(d)
    bad = carousel.unsupported(data, script)
    if bad:
        raise ValueError(f"{edition}: figures not in the script: {', '.join(bad)}")
    return data


def link(edition: str) -> str:
    vid = next((e.get("video_id") for e in _json(RELEASES)
                if e.get("week") == edition and e.get("status") == "public"), "")
    return f"https://youtu.be/{vid}" if vid else ""


def pictures(edition: str, kind: str, data: dict, dest: Path) -> list[Path]:
    from pipeline.language import week_language
    from pipeline.publish import carousel
    lang = week_language(edition)
    if kind == "slides":
        return carousel.render_images(data, lang, dest, f"{edition}-facebook-slides", link(edition))
    return carousel.shoot(fp.picture_html(data, lang), dest, f"{edition}-facebook-picture")


def upload(files: list[Path]) -> list[str]:
    import preview_media as pm
    pm.release_id()
    pm._gh(["release", "upload", pm.TAG, "--repo", pm.repo(), "--clobber", *map(str, files)])
    return [pm.url(f.name) for f in files]


def send_post(key: str, ledger: dict, fb, cfg: dict, now: datetime) -> str:
    from pipeline.language import week_language
    from pipeline.publish.social import scrub
    edition, kind = key.split("/")
    r = ledger[key]
    try:
        if words_id(edition) != r.get("words"):
            r.update(status="skipped", note="the slides changed after the approval")
            return f"❌ {key}: not sent, its slides changed after you approved them; reply again on the issue to approve"
        data = week_data(edition)
        words = fp.text(data, cfg, week_language(edition), link(edition), kind)
        with tempfile.TemporaryDirectory() as tmp:
            urls = upload(pictures(edition, kind, data, Path(tmp)))
        alts = fp.alt_texts(data, kind, len(urls))
    except Exception as exc:  # noqa: BLE001 — counted like a refusal, so a broken post cannot fail every hour for ever
        r.update(status="failed", attempts=int(r.get("attempts", 0)) + 1, error=scrub(repr(exc))[:500])
        return f"❌ {key}: {r['error']}"
    return fp.send(key, ledger, fb, lambda: fb.post_photos(urls, words, alts), lambda k: claim(k, ledger[k]), now)


def run(only_story: str = "") -> int:
    from pipeline.publish.social import FacebookPage, scrub
    page_id, token = os.environ.get("FACEBOOK_PAGE_ID"), os.environ.get("FACEBOOK_PAGE_TOKEN")
    if not page_id or not token:       # before the record is touched: a missing secret must not use up the attempts
        print("❌ FACEBOOK_PAGE_ID or FACEBOOK_PAGE_TOKEN is missing: nothing sent, everything still queued")
        return 1
    cfg, now, ledger = settings(), datetime.now(timezone.utc), fp.load(LEDGER)
    fb = FacebookPage(page_id, token, cfg.get("social", {}).get("facebook_api_version", "v23.0"))
    settled = fp.settle(ledger)
    lines = list(settled.values())
    for key in settled:
        fp.put(LEDGER, key, ledger[key])
    if only_story:
        e = next((x for x in _json(QUEUE) if x["id"] == only_story), None)
        if not e or ((e.get("posts") or {}).get("facebook") or {}).get("status") != "posted":
            print(f"{only_story}: not a Short that is out on the Page")
            return 1
        if not fp._open(ledger.get(f"story:{only_story}")):
            print(f"{only_story}: already handled: {ledger[f'story:{only_story}']}")
            return 1
        stories, posts = [e], []
    else:
        stories, posts = todo(cfg, ledger, now)
        # Due only since the workflow's check: its tools (ffprobe, the browser) are not installed, so next hour.
        stories = stories if os.environ.get("STORY_READY", "true") == "true" else []
        posts = posts if os.environ.get("POST_READY", "true") == "true" else []
    jobs = [(f"story:{e['id']}", lambda e=e: send_story(e, ledger, fb, now)) for e in stories[:1]]
    jobs += [(k, lambda k=k: send_post(k, ledger, fb, cfg, now)) for k in posts[:1]]
    for key, job in jobs:
        try:
            lines.append(job())
        except (RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:      # a clip's length not read: next run
            lines.append(f"❌ {key}: {exc}")
        if ledger.get(key):
            fp.put(LEDGER, key, ledger[key])
    print("\n".join(scrub(x) for x in lines) or "nothing due")
    return 1 if any(x.startswith(("❌", "⚠️")) for x in lines) else 0


def draft(week: str) -> int:
    from pipeline import budget, usage
    from pipeline.publish import carousel
    cfg, ledger = settings(), fp.load(LEDGER)
    week = week or fp.latest_week(_json(RELEASES))
    if not week or fp.issue_week(fp.issue_title(week)) != week:
        print(f"no public weekly episode to draft ({week or 'none'})")
        return 1
    if any(k.split("/")[0] in (week, f"{week}-en") for k in ledger if not k.startswith("story:")):
        print(f"{week}: already approved, nothing to draft")
        return 0
    if os.environ.get("SCHEDULED") == "true":
        seen = subprocess.run(["gh", "issue", "list", "--repo", os.environ["GITHUB_REPOSITORY"], "--state", "all", "--limit", "200",
                               "--search", f'"{fp.issue_title(week)}" in:title', "--json", "title"],
                              capture_output=True, text=True, check=True).stdout
        if any(x["title"] == fp.issue_title(week) for x in json.loads(seen)):
            print(f"{week}: its issue is open or was handled already")
            return 0
    parts = [f"Slides and one picture from {week}, in English and Arabic. Nothing is posted until you reply here with one of:",
             "- `facebook slides`: the slides, English first and Arabic a day later\n"
             "- `facebook picture`: the single picture, the same way\n"
             "- add `en` or `ar` for one language only, e.g. `facebook slides ar`",
             f"To change a line first, edit `reviewed/{week}-en/carousel.json` or `reviewed/{week}/carousel.json`; "
             "the posts are made from those files."]
    drafted = 0
    for lang in fp.LANGS:
        ed = fp.edition(week, lang)
        d = ROOT / "reviewed" / ed
        if not (d / "script.md").exists() or not link(ed):
            continue
        parts.append(f"## {'English' if lang == 'en' else 'Arabic'}")
        try:
            if not (d / "carousel.json").exists():
                budget.set_job("carousel", cfg=cfg)
                usage.reset()
                carousel.write(d, cfg, lang)
                usage.write(d, cfg.get("pricing"))
            data = week_data(ed)
        except ValueError as exc:      # one language's draft must not cost the other its own
            parts.append(f"❌ Not usable until corrected. {exc}")
            continue
        for kind in fp.KINDS:
            with tempfile.TemporaryDirectory() as tmp:
                urls = upload(pictures(ed, kind, data, Path(tmp)))
            parts.append(f"### {kind.capitalize()}\n" + " ".join(f'<img src="{u}" width="260">' for u in urls))
            parts.append("\n".join("> " + x for x in fp.text(data, cfg, lang, link(ed), kind).splitlines()))
            drafted += 1
    if not drafted:
        print(f"{week}: nothing usable to show")
        return 1
    subprocess.run(["gh", "issue", "create", "--repo", os.environ["GITHUB_REPOSITORY"], "--title", fp.issue_title(week),
                    "--body", "\n\n".join(parts)], check=True)
    return 0


def approve() -> int:
    """Prints the answer the workflow posts on the issue once the record is saved."""
    week, reply = fp.issue_week(os.environ.get("TITLE", "")), fp.parse_reply(os.environ.get("REPLY", ""))
    if not week or not reply:
        print("Nothing approved. Reply `facebook slides` or `facebook picture`, with `en` or `ar` for one language.")
        return 0
    ledger, (kind, langs) = fp.load(LEDGER), reply
    digests = {}
    for lang in langs:
        ed = fp.edition(week, lang)
        try:
            week_data(ed)
            digests[lang] = words_id(ed)
        except (OSError, ValueError) as exc:
            print(f"- {lang}: not approved, {exc if isinstance(exc, ValueError) else 'no slides are drafted for it'}")
    new = fp.approve(ledger, week, kind, list(digests), datetime.now(timezone.utc), digests)
    for key in new:
        fp.put(LEDGER, key, ledger[key])
    for lang in digests:
        key = f"{fp.edition(week, lang)}/{kind}"
        r = ledger[key]
        print(f"- {key}: " + (f"approved, goes out from {r['due']}" if key in new else f"already {r['status']}, unchanged"))
    if new and not settings().get("social", {}).get("facebook_posts"):
        print("\nPosting is switched off (`social.facebook_posts`): these wait until it is on.")
    return 0


def main() -> int:
    action, arg = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "")
    if action == "due":
        ledger = fp.load(LEDGER)
        stories, posts = todo(settings(), ledger, datetime.now(timezone.utc))
        stuck = any(r.get("status") == "sending" for r in ledger.values())
        print(f"story={'true' if stories else 'false'}\npost={'true' if posts else 'false'}\n"
              f"run={'true' if stories or posts or stuck else 'false'}")
        return 0
    if action == "run":
        return run()
    if action == "story" and arg:
        return run(arg)
    if action == "draft":
        return draft(arg)
    if action == "approve":
        return approve()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
