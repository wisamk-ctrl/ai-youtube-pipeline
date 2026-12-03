"""Tell the founder about a breaking Short on the "Breaking Shorts" issue (GitHub notifies him).

  drafted <week>  : the script, with its sources, while the video renders
  ready <week>    : the link to watch it, and how to approve
  posted <week> <text> : where it went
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


def main(kind: str, week: str, extra: str = "") -> None:
    repo = os.environ.get("GITHUB_REPOSITORY", "wisamk-ctrl/ai-youtube-pipeline")
    folder = ROOT / "reviewed" / week
    if kind == "drafted":
        src = (folder / "sources_ok.txt").read_text(encoding="utf-8") if (folder / "sources_ok.txt").exists() else ""
        what = "explainer Short (from the approved ranking)" if "-exp-" in week else "breaking Short"
        body = (f"**New {what} drafted: `{week}`**\n\nRendering now (about 5 minutes). The script, line by line "
                f"with the article each line rests on:\n\n{src}\n\nI'll post the video link here when it's ready.")
    elif kind == "ready":
        url = f"https://github.com/{repo}/raw/previews/{week}-files/short_01.mp4"
        from pipeline.config import load_settings
        from pipeline.publish.social import channels_line
        where = channels_line(load_settings())
        body = (f"**Ready to check: `{week}`**\n\n▶️ {url}\n\nTo publish to {where}, reply here with:\n\n"
                f"```\npost {week}\n```\n\nNo reply, no post." + (f"\n\n{extra}" if extra else ""))
    elif kind == "failed":
        run = os.environ.get("RUN_URL", "")
        owner = repo.split("/")[0]
        body = (f"**⚠️ NOT posted, or not everywhere: `{week}`** (@{owner})\n\nThe posting step failed"
                + (f": {run}" if run else "") + ". What did go out is listed here; nothing listed means nothing was sent.\n\n"
                f"{extra}\n\nOnce the cause is fixed, reply on the Breaking Shorts issue with `post {week}` to send it.")
        alert(repo, week, body)
    else:
        body = f"**Posted: `{week}`**\n\n{extra}"
        clear_alert(repo, week)
    comment(body)
    from scripts.notify import whatsapp
    issue = f"https://github.com/{repo}/issues?q=is%3Aopen+%22Breaking+Shorts%22+in%3Atitle"
    whatsapp({"drafted": f"AI This Week: breaking Short script ready, video rendering (~10 min).\n{week}\nScript and sources: {issue}",
              "ready": f"AI This Week: breaking Short ready to check.\n▶️ https://github.com/{repo}/raw/previews/{week}-files/short_01.mp4\n"
                       f"To publish, reply on the Breaking Shorts issue: post {week}\n{issue}"}.get(
        kind, f"AI This Week: NOT POSTED {week}. The posting step failed.\n{issue}" if kind == "failed"
        else f"AI This Week: posted {week}.\n{extra}"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], " ".join(sys.argv[3:]))
