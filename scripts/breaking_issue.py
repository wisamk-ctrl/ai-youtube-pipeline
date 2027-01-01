"""Tell the founder about a breaking Short on the "Breaking Shorts" issue (GitHub notifies him).

  drafted <week>  : the script, with its sources, while the video renders
  ready <week>    : the link to watch it, and how to approve
  posted <week> <text> : where it went
  queued <week>   : an Arabic twin approved and waiting for its time (an hour after its English Short)
  failed <week> <text> : it was NOT posted, or not everywhere (also opens an issue of its own, labelled run-failed)"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))   # `python scripts/breaking_issue.py` must find the scripts package
TITLE = "Breaking Shorts"


def comment(body: str) -> None:
    repo = os.environ["GITHUB_REPOSITORY"]
    num = subprocess.run(["gh", "issue", "list", "--repo", repo, "--state", "open", "--search", f'"{TITLE}" in:title',
                          "--json", "number,title", "--jq", f'[.[] | select(.title == "{TITLE}")][0].number'],
                         capture_output=True, text=True).stdout.strip()
    if num and num != "null":
        subprocess.run(["gh", "issue", "comment", num, "--repo", repo, "--body", body], check=True)
    else:
        subprocess.run(["gh", "issue", "create", "--repo", repo, "--title", TITLE, "--body", body], check=True)


ALERT = "Short not posted"


def _alerts(repo: str, week: str) -> list[str]:
    """Numbers of the open "Short not posted" issues for this Short."""
    out = subprocess.run(["gh", "issue", "list", "--repo", repo, "--state", "open", "--label", "run-failed", "--json",
                          "number,title", "--jq", f'[.[] | select(.title == "{ALERT}: {week}")][].number'],
                         capture_output=True, text=True).stdout
    return [n for n in out.split() if n.isdigit()]


def alert(repo: str, week: str, body: str) -> None:
    """An issue of its own for a Short that did not go out: its title is the alert (founder 2026-12-03: two Shorts
    sat unposted for ten and four hours under a comment that read "Posted"). Never sinks the report."""
    try:
        open_ = _alerts(repo, week)
        if open_:
            subprocess.run(["gh", "issue", "comment", open_[0], "--repo", repo, "--body", body], check=True)
        else:
            subprocess.run(["gh", "issue", "create", "--repo", repo, "--title", f"{ALERT}: {week}", "--label", "run-failed",
                            "--body", body], check=True)
    except Exception as exc:  # noqa: BLE001
        print(f"alert issue not written: {exc}")


def clear_alert(repo: str, week: str) -> None:
    for n in _alerts(repo, week):
        subprocess.run(["gh", "issue", "close", n, "--repo", repo, "--comment", "Posted since."], check=False)


def queued_line(week: str, queue: Path = ROOT / "data" / "social_queue.json") -> str:
    """When an approved Arabic twin goes out: its own time, and never before its English Short."""
    import json
    q = json.loads(queue.read_text(encoding="utf-8")) if queue.exists() else []
    e = next((x for x in q if x.get("week") == week), None)
    if not e:
        return "Not in the posting queue."
    first = (f" It waits for `{e['after']}` to be approved and goes out {e.get('after_minutes', 60)} minutes after it."
             if e.get("after") else "")
    return f"Goes out with the hourly posting run from {e['due'][:16].replace('T', ' ')} UTC.{first}"


def short_url(repo: str, week: str) -> str:
    """The Short's watchable copy: an asset of the `preview-media` release since 2026-12-11 (scripts/preview_media.py),
    no longer a file on the previews branch."""
    from scripts.preview_media import url
    return url(f"{week}-files/short_01.mp4", repo)


def main(kind: str, week: str, extra: str = "") -> None:
    repo = os.environ.get("GITHUB_REPOSITORY", "wisamk-ctrl/ai-youtube-pipeline")
    folder = ROOT / "reviewed" / week
    if kind == "drafted":
        src = (folder / "sources_ok.txt").read_text(encoding="utf-8") if (folder / "sources_ok.txt").exists() else ""
        what = "explainer Short (from the approved ranking)" if "-exp-" in week else "breaking Short"
        if week.endswith("-ar"):
            what = "Arabic twin of the breaking Short"
        body = (f"**New {what} drafted: `{week}`**\n\nRendering now (about 5 minutes). The script, line by line "
                f"with the article each line rests on:\n\n{src}\n\nI'll post the video link here when it's ready.")
    elif kind == "ready":
        url = short_url(repo, week)
        from pipeline.config import load_settings
        from pipeline.publish.social import channels_line
        where = channels_line(load_settings())
        if (ROOT / "output" / week / "shorts" / "tiktok_01.mp4").is_file():   # TikTok's own cut (founder 2026-12-31)
            from scripts.preview_media import url as media_url
            extra = f"TikTok, Instagram and YouTube get the full-screen cut: ▶️ {media_url(f'{week}-files/tiktok_01.mp4', repo)}\n\n{extra}"
        body = (f"**Ready to check: `{week}`**\n\n▶️ {url}\n\nTo publish to {where}, reply here with:\n\n"
                f"```\npost {week}\n```\n\nNo reply, no post." + (f"\n\n{extra}" if extra else ""))
        if week.endswith("-ar"):   # founder rule 2026-11-30: a voice is heard before it goes out
            body = (f"**Arabic twin ready to listen to: `{week}`** (of `{week[:-3]}-en`)\n\n▶️ {url}\n\n"
                    "Listen to the Arabic voice first: it never posts on its own. Captions and cards are in MSA, the "
                    f"voice is Ammani. To publish it to {where}, an hour after the English Short, reply here with:"
                    f"\n\n```\npost {week}\n```\n\nNo reply, no post." + (f"\n\n{extra}" if extra else ""))
    elif kind == "failed":
        run = os.environ.get("RUN_URL", "")
        owner = repo.split("/")[0]
        body = (f"**⚠️ NOT posted, or not everywhere: `{week}`** (@{owner})\n\nThe posting step failed"
                + (f": {run}" if run else "") + ". What did go out is listed here; nothing listed means nothing was sent.\n\n"
                f"{extra}\n\nOnce the cause is fixed, reply on the Breaking Shorts issue with `post {week}` to send it.")
        alert(repo, week, body)
    elif kind == "queued":
        body = f"**Approved, waiting for its time: `{week}`**\n\n{queued_line(week)}" + (f"\n\n{extra}" if extra else "")
    else:
        body = f"**Posted: `{week}`**\n\n{extra}"
        clear_alert(repo, week)
    comment(body)
    from scripts.notify import whatsapp
    issue = f"https://github.com/{repo}/issues?q=is%3Aopen+%22Breaking+Shorts%22+in%3Atitle"
    whatsapp({"drafted": f"AI This Week: breaking Short script ready, video rendering (~10 min).\n{week}\nScript and sources: {issue}",
              "ready": f"AI This Week: breaking Short ready to check.\n▶️ {short_url(repo, week)}\n"
                       f"To publish, reply on the Breaking Shorts issue: post {week}\n{issue}"}.get(
        kind, f"AI This Week: NOT POSTED {week}. The posting step failed.\n{issue}" if kind == "failed"
        else f"AI This Week: {week} approved. {queued_line(week)}" if kind == "queued"
        else f"AI This Week: posted {week}.\n{extra}"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], " ".join(sys.argv[3:]))
