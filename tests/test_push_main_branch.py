"""scripts/push_main.sh on a branch: only the run's own commits reach main (2027-01-01)."""
import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "push_main.sh"


def _git(cwd, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True,
                          capture_output=True, text=True).stdout.strip()


def _commit(cwd, name, text):
    (cwd / name).write_text(text)
    _git(cwd, "add", name)
    _git(cwd, "commit", "-q", "-m", name)


def _push(run, sha, branch):
    env = {**os.environ, "GITHUB_REF_NAME": branch, "GITHUB_SHA": sha, "PUSH_RETRY_SLEEP": "0", "GIT_AUTHOR_NAME": "t",
           "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    return subprocess.run(["bash", str(SCRIPT), "--autostash"], cwd=run, env=env, capture_output=True, text=True)


def _setup(tmp_path):
    far, run = tmp_path / "far.git", tmp_path / "run"
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(far))
    _git(tmp_path, "clone", "-q", str(far), str(run))
    _git(run, "checkout", "-q", "-B", "main")
    _commit(run, "base", "1")
    _git(run, "push", "-q", "origin", "main")
    return far, run


def test_a_branch_run_saves_its_ledger_and_none_of_the_branch(tmp_path):
    far, run = _setup(tmp_path)
    _git(run, "checkout", "-q", "-b", "fix/words")
    _commit(run, "script.md", "not approved")
    sha = _git(run, "rev-parse", "HEAD")
    _commit(run, "spend", "1")
    (run / "base").write_text("local work, not committed")
    assert _push(run, sha, "fix/words").returncode == 0
    assert _git(far, "ls-tree", "--name-only", "main").split() == ["base", "spend"]
    # the run's own checkout is untouched, and a second save sends only what is new
    assert (run / "script.md").exists() and "local work" in (run / "base").read_text()
    _commit(run, "queue", "2")
    assert _push(run, sha, "fix/words").returncode == 0
    assert _git(far, "ls-tree", "--name-only", "main").split() == ["base", "queue", "spend"]
    assert _git(far, "rev-list", "--count", "main") == "3"


def test_a_branch_run_of_unknown_start_leaves_main_alone(tmp_path):
    far, run = _setup(tmp_path)
    _git(run, "checkout", "-q", "-b", "fix/words")
    _commit(run, "script.md", "not approved")
    assert _push(run, "", "fix/words").returncode == 1
    assert _git(far, "ls-tree", "--name-only", "main") == "base"


def test_a_run_on_main_works_as_before(tmp_path):
    far, run = _setup(tmp_path)
    _commit(run, "spend", "1")
    assert _push(run, _git(run, "rev-parse", "HEAD"), "main").returncode == 0
    assert _git(far, "ls-tree", "--name-only", "main").split() == ["base", "spend"]
