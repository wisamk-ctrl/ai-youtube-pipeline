"""Other weekly-roundup runs for a week that have not finished yet: queued, waiting or running.

    python scripts/queued_runs.py <week> <this run's id>     → one run link per line (nothing: none)

Why (2026-12-06): GitHub keeps one pending run per concurrency group (weekly-<week>). The founder's corrected render
(run 47643973683) was waiting in the group when the final-4K chain dispatched its publish run, and GitHub cancelled
the waiting render 2 s later to make room. The chain asks this first and does not publish while a newer render of
the same week is queued; the founder replies publish once it has finished.

A run is matched by its name (weekly.yml `run-name`: "<phase> week=<week>"), the only place the runs API shows the
inputs. The week must match exactly: 2026-W50 is not 2026-W50-en. Timing tests ("(test run)") have a group of their
own and are never counted. Exit 2 when GitHub cannot be asked: the caller must not publish on a guess."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

STATUSES = ("queued", "waiting", "pending", "requested", "in_progress")
WEEK_IN_NAME = re.compile(r"(?:^|\s)week=(\S+)(?=\s|$)")
TEST_MARK = "(test run)"


def week_of(name: str | None) -> str | None:
    """The week a run's name says it is for, or None (a run named before run-name existed)."""
    m = WEEK_IN_NAME.search(name or "")
    return m.group(1) if m else None


def pending_for(runs: list[dict], week: str, self_id: int | str) -> list[dict]:
    """The runs in `runs` that would share this run's concurrency group and are not this run, oldest first."""
    seen, out = set(), []
    for r in runs:
        name = r.get("display_title") or r.get("name") or ""
        if str(r.get("id")) == str(self_id) or r.get("id") in seen or TEST_MARK in name:
            continue
        if week_of(name) == week and r.get("status") != "completed":
            seen.add(r.get("id"))
            out.append(r)
    return sorted(out, key=lambda r: r.get("created_at", ""))


def fetch(repo: str, status: str) -> list[dict]:
    res = subprocess.run(["gh", "api", f"repos/{repo}/actions/workflows/weekly.yml/runs?status={status}&per_page=100",
                          "--jq", ".workflow_runs"], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"gh api (status={status}): {res.stderr.strip()[:300]}")
    return json.loads(res.stdout or "[]") or []


def main(week: str, self_id: str) -> int:
    repo = os.environ["GITHUB_REPOSITORY"]
    try:
        runs = [r for s in STATUSES for r in fetch(repo, s)]
    except (RuntimeError, ValueError) as exc:
        print(f"queued_runs: could not list the weekly runs: {exc}", file=sys.stderr)
        return 2
    for r in pending_for(runs, week, self_id):
        print(f"{r.get('html_url', '')} ({r.get('display_title', '')}, {r.get('status', '')})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
