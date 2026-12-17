"""weekly.yml fixes of 2026-12-10, each from a real run:
  - failure alerts by exact title (the English breaking Short's failure landed on s1e07's #216, and any green render
    closed every render alert);
  - the final-4K chain never dispatches publish over a newer render waiting for the week (6 Dec: run 47643973683
    was cancelled 2 s after the chain's publish dispatch);
  - a save to main that fails, fails the step, and a failed `git pull --rebase` never leaves conflict markers behind
    (the release queue loop exited 0 after three failed pushes; 7 Dec news-watch 47914303130 left them in
    data/breaking.json)."""
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / ".github" / "workflows"
RF = ROOT / ".github" / "scripts" / "run_failed.js"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import queued_runs  # noqa: E402
from scripts import mac_alert_relay as relay  # noqa: E402

node = pytest.mark.skipif(not shutil.which("node"), reason="node not installed")


def _wf(name):
    return yaml.safe_load((WF / name).read_text(encoding="utf-8"))


def _step(job, prefix, wf=None):
    wf = wf or _wf("weekly.yml")
    return next(s for s in wf["jobs"][job]["steps"] if str(s.get("name", "")).startswith(prefix))


def _node(js: str):
    out = subprocess.run(["node", "-e", f"const rf=require({json.dumps(str(RF))});process.stdout.write(JSON.stringify({js}))"],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


# --- 1. failure alerts --------------------------------------------------------------------------------------------

S1E07 = "Run failed: render job (workflow_dispatch, phase=assemble, 2026-s1e07-agents-en)"
BRK_EN = "Run failed: render job (workflow_dispatch, phase=assemble, 2026-12-09-brk-1-en)"
BRK_AR = "Run failed: render job (workflow_dispatch, phase=assemble, 2026-12-09-brk-1-ar)"


@node
def test_alert_title_carries_the_week_and_matches_exactly():
    t = _node("rf.title({which:'render', event:'workflow_dispatch', phase:'assemble', week:'2026-12-09-brk-1-en'})")
    assert t == BRK_EN
    assert _node("rf.title({which:'script', event:'schedule', phase:'', week:''})") == "Run failed: script job (schedule)"
    issues = [{"number": 216, "title": S1E07}, {"number": 230, "title": BRK_AR},
              {"number": 231, "title": BRK_EN, "pull_request": {}}]   # a PR with that title is not the alert
    found = _node(f"[rf.find({json.dumps(issues)}, {json.dumps(BRK_EN)}) || null, "
                  f"rf.find({json.dumps(issues)}, {json.dumps(BRK_AR)}).number]")
    assert found == [None, 230]       # the English Short's failure no longer lands on #216 (or the Arabic twin's)


@node
def test_a_green_later_step_closes_the_weeks_earlier_alerts_and_nothing_else():
    """2026-12-17: #373 (score, s2e06) stayed open after the week's voicelisten and assemble ran green."""
    def alert(n, phase, week, which="render"):
        return {"number": n, "title": f"Run failed: {which} job (workflow_dispatch, phase={phase}, {week})"}
    issues = [alert(1, "score", "2026-s2e06-x"), alert(2, "voicelisten", "2026-s2e06-x"),
              alert(3, "assemble", "2026-s2e06-x"), alert(4, "publish", "2026-s2e06-x"),
              alert(5, "score", "2026-s2e06-x-en"),                      # the English twin is another week
              alert(6, "score", "2026-s2e06-x", which="script"),         # another job's alert
              {**alert(7, "score", "2026-s2e06-x"), "pull_request": {}},
              {"number": 8, "title": "Review: episode (2026-s2e06-x)"}]
    def closed(phase):
        js = f"rf.settled({json.dumps(issues)}, {{event:'workflow_dispatch', phase:'{phase}', week:'2026-s2e06-x'}}).map(i => i.number)"
        return _node(js)
    assert closed("assemble") == [1, 2, 3]            # its own, and the steps before it; publish stays open
    assert closed("voicelisten") == [1, 2]
    assert closed("score") == [1]                     # a green score closes only its own alert
    assert closed("publish") == [1, 2, 3, 4]
    p = _node("rf.parse('Run failed: render job (workflow_dispatch, phase=score, 2026-s2e06-x)')")
    assert p == {"which": "render", "event": "workflow_dispatch", "phase": "score", "week": "2026-s2e06-x"}
    script = _step("render", "Close run-failed issues")["with"]["script"]
    assert "rf.settled(open.data" in script


@node
def test_mac_relay_still_raises_the_new_titles():
    t = _node("rf.title({which:'render', event:'workflow_dispatch', phase:'publish', week:'2026-W50-en'})")
    level, text = relay.classify_issue({"title": t, "user": {"login": relay.BOT}, "html_url": "u"}, "owner")
    assert level == "urgent" and t in text


def test_alert_finds_its_issue_by_exact_title_and_tells_the_breaking_thread():
    script = _wf("weekly.yml")["jobs"]["alert"]["steps"][-1]["with"]["script"]
    assert "startsWith(prefix)" not in script and "run_failed.js" in script
    assert "rf.title({ which, event: context.eventName, phase, week })" in script and "rf.find(open.data, title)" in script
    # A breaking Short has no review issue: the failure also goes on the "Breaking Shorts" issue, by its exact title
    # (the title scripts/breaking_issue.py uses), when reviewed/<week>/breaking.yaml exists.
    from scripts import breaking_issue
    assert f"i.title === '{breaking_issue.TITLE}'" in script
    assert "reviewed/${week}/breaking.yaml" in script and "getContent" in script
    # the alert job checks out .github/scripts only: the helper must be in it
    co = _wf("weekly.yml")["jobs"]["alert"]["steps"][0]
    assert co["with"]["sparse-checkout"] == ".github/scripts"


def test_a_green_render_closes_only_its_own_week():
    # 2026-12-17: its own phase's alert and the same week's earlier steps (rf.settled, tested above); the matching
    # lives in run_failed.js, so the step itself still has no prefix match or filter of its own.
    close = _step("render", "Close run-failed issues (render")
    script = close["with"]["script"]
    assert "startsWith(" not in script and "filter(" not in script
    assert "rf.settled(open.data, { which: 'render', event: context.eventName, phase: process.env.PHASE, week: process.env.WEEK })" in script
    assert close["env"] == {"WEEK": "${{ inputs.week }}", "PHASE": "${{ inputs.phase }}"}
    assert close["if"] == "${{ !inputs.test_run }}"


# --- 2. the publish chain never cancels a waiting render ----------------------------------------------------------

def _run(i, name, status="queued", created="2026-12-06T10:00:00Z"):
    return {"id": i, "display_title": name, "status": status, "created_at": created, "html_url": f"https://x/runs/{i}"}


def test_run_name_carries_the_week_like_the_concurrency_group():
    wf = _wf("weekly.yml")
    rn = wf["run-name"]
    assert "week={1}" in rn and "inputs.week || 'scheduled'" in rn and "(test run)" in rn
    assert "inputs.week || 'scheduled'" in wf["concurrency"]["group"]     # the same week string as the group
    # what GitHub would render for the 6 Dec runs
    assert queued_runs.week_of("assemble week=2026-W49-en 4K") == "2026-W49-en"
    assert queued_runs.week_of("assemble week=2026-W49-en") == "2026-W49-en"
    assert queued_runs.week_of("weekly-roundup") is None                  # a run named before run-name existed


def test_pending_for_counts_only_other_runs_of_the_same_week():
    runs = [
        _run(1, "assemble week=2026-W49-en 4K", "in_progress"),          # this run, the chain's own
        _run(47643973683, "assemble week=2026-W49-en", "pending"),        # the founder's corrected render
        _run(3, "assemble week=2026-W49", "queued"),                     # the Arabic week: another group
        _run(4, "assemble week=2026-W49-en (test run)", "queued"),       # timing test: its own group
        _run(5, "publish week=2026-W49-en", "completed"),
        _run(47643973683, "assemble week=2026-W49-en", "pending"),        # listed again under another status
    ]
    got = queued_runs.pending_for(runs, "2026-W49-en", "1")
    assert [r["id"] for r in got] == [47643973683]
    assert queued_runs.pending_for(runs[:1] + runs[2:5], "2026-W49-en", 1) == []


def test_queued_runs_refuses_to_guess_when_github_cannot_be_asked(tmp_path, monkeypatch, capsys):
    gh = tmp_path / "gh"
    gh.write_text("#!/bin/sh\necho 'HTTP 502' >&2\nexit 1\n")
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    assert queued_runs.main("2026-W49-en", "1") == 2
    assert "could not list" in capsys.readouterr().err


def test_queued_runs_asks_every_unfinished_status(tmp_path, monkeypatch, capsys):
    log = tmp_path / "calls"
    gh = tmp_path / "gh"
    gh.write_text(f"#!/bin/sh\necho \"$2\" >> {log}\n"
                  "case \"$2\" in *status=pending*) echo '[{\"id\":9,\"display_title\":\"assemble week=W\",\"status\":\"pending\",\"html_url\":\"https://x/9\"}]';; *) echo '[]';; esac\n")
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    assert queued_runs.main("W", "1") == 0
    assert capsys.readouterr().out.startswith("https://x/9 ")
    asked = log.read_text()
    for s in ("queued", "waiting", "pending", "requested", "in_progress"):
        assert f"actions/workflows/weekly.yml/runs?status={s}&" in asked


def _chain(tmp_path, newer: str, rc: int):
    """Run the chain step's own bash with python and gh stubbed; return (exit code, what was called)."""
    step = _step("render", "Chain — final 4K render → publish")
    assert "queued_runs.py" in step["run"] and step["run"].index("queued_runs.py") < step["run"].index("gh workflow run")
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    log = tmp_path / "log"
    (bin_ / "python").write_text(
        "#!/bin/sh\n"
        f"if [ \"$1\" = scripts/queued_runs.py ]; then printf '%s' \"$FAKE_NEWER\"; exit $FAKE_RC; fi\n"
        f"echo \"python $*\" >> {log}\n")
    (bin_ / "gh").write_text(f"#!/bin/sh\necho \"gh $*\" >> {log}\n")
    for f in bin_.iterdir():
        f.chmod(f.stat().st_mode | stat.S_IEXEC)
    env = {**os.environ, "PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}", "FAKE_NEWER": newer, "FAKE_RC": str(rc),
           "WEEK": "2026-W49-en", "PUBLISH_AGAIN": "false", "GITHUB_RUN_ID": "1", "GITHUB_REPOSITORY": "o/r"}
    res = subprocess.run(["bash", "-eo", "pipefail", "-c", step["run"]], env=env, capture_output=True, text=True)
    return res.returncode, (log.read_text() if log.exists() else ""), res.stdout


def test_chain_publishes_when_nothing_newer_waits(tmp_path):
    rc, calls, _ = _chain(tmp_path, "", 0)
    assert rc == 0 and "gh workflow run weekly.yml" in calls and "-f phase=publish -f week=2026-W49-en" in calls
    assert "review_issue.py" not in calls


def test_chain_holds_publish_while_a_newer_render_waits(tmp_path):
    rc, calls, out = _chain(tmp_path, "https://x/runs/47643973683 (assemble week=2026-W49-en, pending)", 0)
    assert rc == 0 and "gh workflow run" not in calls
    assert "review_issue.py note 2026-W49-en" in calls and "newer render" in calls and "47643973683" in calls
    assert "reply `publish`" in calls and "::warning::" in out


def test_chain_holds_publish_when_the_runs_cannot_be_listed(tmp_path):
    rc, calls, out = _chain(tmp_path, "", 2)
    assert rc == 1 and "gh workflow run" not in calls and "review_issue.py note" in calls and "::error::" in out


# --- 3. saves to main ---------------------------------------------------------------------------------------------

PUSH = ROOT / "scripts" / "push_main.sh"


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


@pytest.fixture
def repos(tmp_path, monkeypatch):
    """origin (bare, main), and two clones: `ours` (the run) and `theirs` (another job pushing meanwhile)."""
    for k, v in {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                 "GIT_COMMITTER_EMAIL": "t@t", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}.items():
        monkeypatch.setenv(k, v)
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    seed = tmp_path / "seed"
    subprocess.run(["git", "clone", "-q", str(origin), str(seed)], check=True, capture_output=True)
    _git(seed, "checkout", "-q", "-b", "main")
    (seed / "data").mkdir()
    (seed / "data" / "breaking.json").write_text('{"tried": []}\n')
    (seed / "data" / "other.json").write_text("{}\n")
    _git(seed, "add", ".")
    _git(seed, "commit", "-q", "-m", "seed")
    _git(seed, "push", "-q", "origin", "main")
    clones = []
    for n in ("ours", "theirs"):
        d = tmp_path / n
        subprocess.run(["git", "clone", "-q", "-b", "main", str(origin), str(d)], check=True)
        clones.append(d)
    return origin, *clones


def _push(cwd, *args):
    return subprocess.run(["bash", str(PUSH), *args], cwd=cwd, capture_output=True, text=True,
                          env={**os.environ, "PUSH_RETRY_SLEEP": "0"})


def test_push_main_rebases_onto_a_moved_main(repos):
    origin, ours, theirs = repos
    (theirs / "data" / "other.json").write_text('{"x": 1}\n')
    _git(theirs, "commit", "-qam", "theirs")
    _git(theirs, "push", "-q", "origin", "main")
    (ours / "data" / "breaking.json").write_text('{"tried": ["a"]}\n')
    _git(ours, "commit", "-qam", "ours")
    assert _push(ours).returncode == 0
    log = _git(origin, "log", "--format=%s", "main")
    assert log.split() == ["ours", "theirs", "seed"]


def test_push_main_fails_loudly_and_leaves_no_conflict_markers(repos):
    origin, ours, theirs = repos
    (theirs / "data" / "breaking.json").write_text('{"tried": ["b"]}\n')
    _git(theirs, "commit", "-qam", "theirs")
    _git(theirs, "push", "-q", "origin", "main")
    (ours / "data" / "breaking.json").write_text('{"tried": ["a"]}\n')
    _git(ours, "commit", "-qam", "ours")
    res = _push(ours)
    assert res.returncode == 1 and "3 tries" in res.stderr
    text = (ours / "data" / "breaking.json").read_text()
    assert "<<<<<<<" not in text and ">>>>>>>" not in text and json.loads(text) == {"tried": ["a"]}
    assert not (ours / ".git" / "rebase-merge").exists() and not (ours / ".git" / "rebase-apply").exists()
    assert _git(ours, "status", "--porcelain") == ""
    assert _git(origin, "log", "-1", "--format=%s", "main").strip() == "theirs"


def test_push_main_autostash_keeps_unstaged_files(repos):
    origin, ours, theirs = repos
    (theirs / "data" / "other.json").write_text('{"x": 2}\n')
    _git(theirs, "commit", "-qam", "theirs")
    _git(theirs, "push", "-q", "origin", "main")
    (ours / "data" / "breaking.json").write_text('{"tried": ["c"]}\n')
    _git(ours, "add", "data/breaking.json")
    _git(ours, "commit", "-qm", "ours")
    (ours / "data" / "breaking.json").write_text('{"local": true}\n')  # an unstaged edit, as the render leaves
    assert _push(ours, "--autostash").returncode == 0
    assert (ours / "data" / "breaking.json").read_text() == '{"local": true}\n'
    assert _git(origin, "log", "-1", "--format=%s", "main").strip() == "ours"


LOOP = re.compile(r"for \w+ in [^;]+; do[^\n]*git push[^\n]*done")


def test_no_workflow_save_loop_can_fail_silently():
    for f in sorted(WF.glob("*.yml")):
        text = f.read_text(encoding="utf-8")
        assert not re.search(r"git push[^\n]*&& break", text), f"{f.name}: a push loop that ends green after failing"
        for loop in LOOP.findall(text):
            assert "exit 0" in loop and "rebase --abort" in loop, f"{f.name}: {loop}"
        for line in text.splitlines():
            if "scripts/push_main.sh" in line and not line.lstrip().startswith("#"):
                # either the bare call (bash -e fails the step) or a fallback that says what was lost
                rest = line.split("scripts/push_main.sh", 1)[1]
                assert rest.strip() in ("", "--autostash") or re.search(r'\|\| (\{ )?echo "::(error|warning)::', rest), \
                    f"{f.name}: {line.strip()}"


def test_the_release_queue_save_fails_the_run():
    """The 6 Dec class of fault: data/releases.json never reached main and the run stayed green."""
    step = _step("render", "Save the release queue")
    assert "scripts/push_main.sh" in step["run"] and "::error::" in step["run"] and "exit 1" in step["run"]
    assert "&& break" not in step["run"]
    for name in ("news-watch.yml", "release.yml", "inbox.yml", "carousel.yml"):
        text = (WF / name).read_text(encoding="utf-8")
        assert "scripts/push_main.sh ||" in text, name


def test_push_main_merges_a_release_queue_changed_on_main_meanwhile(repos):
    """2026-12-13 (run 49081565147): the publish run added W50-en to data/releases.json while the release job had
    rewritten the queue on main; every pull stopped on a conflict, the push gave up and the episode was not queued."""
    origin, ours, theirs = repos
    a = {"week": "W1", "video_id": "A", "release_at": "2026-12-13T13:00:00Z", "status": "waiting"}
    for d in (theirs, ours):
        _git(d, "pull", "-q", "origin", "main")
    (theirs / ".gitattributes").write_text("data/releases.json merge=jsonq\n")
    (theirs / "data" / "releases.json").write_text(json.dumps([a], indent=2))
    _git(theirs, "add", ".")
    _git(theirs, "commit", "-qm", "queue A")
    _git(theirs, "push", "-q", "origin", "main")
    _git(ours, "pull", "-q", "origin", "main")
    # the release job marks A public and saves it...
    (theirs / "data" / "releases.json").write_text(json.dumps([{**a, "status": "public", "at": "x"}], indent=2))
    _git(theirs, "commit", "-qam", "release A")
    _git(theirs, "push", "-q", "origin", "main")
    # ...while the publish run, from the older checkout, queues B
    b = {"week": "W2", "video_id": "B", "release_at": "2026-12-13T14:00:00Z", "status": "waiting"}
    (ours / "data" / "releases.json").write_text(json.dumps([a, b], indent=2))
    _git(ours, "commit", "-qam", "queue B")
    res = _push(ours)
    assert res.returncode == 0, res.stderr
    got = json.loads(_git(origin, "show", "main:data/releases.json"))
    assert got == [{**a, "status": "public", "at": "x"}, b]
