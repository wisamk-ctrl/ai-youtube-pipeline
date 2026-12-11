"""Two faults of 11 December 2026 (docs/LESSONS.md).

1. Four breaking Shorts were approved within 16 seconds. breaking-post.yml queued whole runs in the `social-queue`
   concurrency group; GitHub keeps one waiting run per group, so runs 48737521639 and 48737535196 were cancelled
   before they started and their Shorts were silently never posted.
2. Run 48739062655 posted a Short to four platforms, then waited 900 s for Buffer to finish sending it to TikTok,
   failed, and opened "Short not posted" (#258) for a Short that was out everywhere else."""
import importlib.util
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

from pipeline.publish import health, pending, social

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows"
NOW = datetime(2026, 12, 11, 9, 0, tzinfo=timezone.utc)
CFG = {"social": {"max_attempts": 3}}
PID = "6b1baaaa04d05f6a73799beb"


def _doc(name):
    return yaml.safe_load((WF / name).read_text(encoding="utf-8"))


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_script", ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def entry(week="2026-12-10-brk-x-ar", **posts):
    return {"id": f"{week}#1", "week": week, "file": "x.mp4", "url": "https://example.com/x.mp4", "title": "X",
            "due": "2026-12-11T07:46:52Z", "approved": True, "captions": {"tiktok": "caption"}, "posts": posts}


def held(**more):
    """The record run 48739062655 left for TikTok (no `via`: it was written before the fix)."""
    return {"status": "unconfirmed", "ref": PID, "attempts": 1, "at": "2026-12-11T07:46:52Z",
            "error": f"Buffer tiktok: post {PID} still sending after 900 s", **more}


# ── 1. No approval is lost ────────────────────────────────────────────────────────────────────────────────────
def test_no_run_waits_in_the_posting_queue_before_its_approval_is_saved():
    """A whole run that waits in a concurrency group can be cancelled before it does anything. Only the posting
    job waits; the approval is written to main by a job outside every group."""
    doc = _doc("breaking-post.yml")
    assert "concurrency" not in doc, "a workflow-level group cancels waiting runs, approvals with them"
    approve, post = doc["jobs"]["approve"], doc["jobs"]["post"]
    assert "concurrency" not in approve
    assert post["concurrency"] == {"group": "social-queue", "cancel-in-progress": False}
    assert post["needs"] == "approve"
    assert _doc("social.yml")["concurrency"]["group"] == "social-queue"     # one posting job at a time, both workflows


def test_the_approval_is_pushed_to_main_or_the_job_fails_and_says_so():
    approve = _doc("breaking-post.yml")["jobs"]["approve"]
    step = next(s for s in approve["steps"] if s.get("name") == "Plan and approve, saved to main")["run"]
    assert step.index("git reset -q --hard origin/main") < step.index("scripts/social.py plan") \
        < step.index("scripts/breaking_post.py") < step.index("git push -q origin HEAD:main")
    assert "::error::" in step and "exit 1" in step            # a retry loop ends with an explicit failure
    assert "social.py post" not in step                        # nothing is sent outside the queue
    said = next(s for s in approve["steps"] if s.get("name") == "Say a failed approval on the issue")
    assert "failure()" in said["if"] and "breaking_issue.py failed" in said["run"]


def test_the_posting_job_posts_every_approved_short_from_main_as_it_is_now():
    """The job that leaves the queue may not be the one started for this Short (that one may have been cancelled
    while it waited), and main has moved since the run was created."""
    for name, job in (("breaking-post.yml", "post"), ("social.yml", "social")):
        steps = _doc(name)["jobs"][job]["steps"]
        assert steps[0]["uses"].startswith("actions/checkout@") and steps[0]["with"]["ref"] == "main", name
    text = (WF / "breaking-post.yml").read_text(encoding="utf-8")
    assert "python scripts/social.py post --report" in text and "post --id" not in text
    assert "social.py post --report" in (WF / "social.yml").read_text(encoding="utf-8")
    assert _doc("social.yml")["permissions"]["issues"] == "write"       # the hourly run reports on the issue too


def test_four_approvals_at_once_are_all_posted_by_whichever_job_runs(tmp_path, monkeypatch):
    """The run of 11 December: four approvals on main, one posting job. Every Short goes out and each gets its
    own comment, whichever run that job belongs to."""
    script = _load("social")
    weeks = [f"2026-12-1{n}-brk-story-{n}-ar" for n in range(4)]
    for w in weeks:
        (tmp_path / "reviewed" / w).mkdir(parents=True)
        (tmp_path / "reviewed" / w / "breaking.yaml").write_text("title: x\n")
    queue = [entry(w, youtube={"status": "queued"}) for w in weeks]
    monkeypatch.setattr(script, "ROOT", tmp_path)
    monkeypatch.setattr(script, "REPORTED", tmp_path / "output" / "reported.txt")
    lines = social.post_due(queue, CFG, lambda e: Path("x.mp4"), {"youtube": lambda e, f: {"url": "https://y/" + e["week"]}}, NOW)
    said = []
    assert script.report(queue, lines, tell=lambda kind, week, text: said.append((kind, week, text))) == weeks
    assert [(k, w) for k, w, _ in said] == [("posted", w) for w in weeks]
    assert all(f"https://y/{w}" in t for _, w, t in said)
    assert (tmp_path / "output" / "reported.txt").read_text().split() == weeks


def test_an_approved_short_nobody_posted_stays_listed_as_waiting():
    """The trace when the posting job never ran: the hourly run has work, and the health check names the Short."""
    q = [entry(youtube={"status": "queued"})]
    assert pending.anything_to_do(q, NOW)
    assert "still waiting" in health.queue_problems(q, datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc))[0]


def test_a_report_step_that_did_not_post_the_short_does_not_call_it_posted_twice():
    text = (WF / "breaking-post.yml").read_text(encoding="utf-8")
    step = text[text.index("- name: Report on the issue"):]
    assert "output/reported.txt" in step and "posted and reported by an earlier run" in step
    assert "kind=failed" in step and "kind=queued" in step


# ── 2. A slow Buffer send ─────────────────────────────────────────────────────────────────────────────────────
ORGS = {"data": {"account": {"organizations": [{"id": "org1", "name": "AI This Week"}]}}}
CHANNELS = {"data": {"channels": [{"id": "ch-tt", "name": "aithisweek", "service": "tiktok"}]}}


class Resp:
    status_code, text = 200, ""

    def __init__(self, data):
        self.data = data

    def json(self):
        return self.data


class Http:
    def __init__(self, *answers):
        self.answers, self.sent = list(answers), []

    def post(self, url, **kw):
        self.sent.append(kw["json"])
        return Resp(self.answers.pop(0))


def test_buffer_stops_waiting_after_three_minutes_and_keeps_the_post_id():
    slept = []
    http = Http(ORGS, CHANNELS, {"data": {"createPost": {"post": {"id": PID, "status": "sending"}}}},
                *[{"data": {"post": {"id": PID, "status": "sending"}}} for _ in range(100)])
    with pytest.raises(social.Unconfirmed) as exc:
        social.Buffer("key", http=http, sleep=slept.append).post("tiktok", "x", video_url="https://example.com/a.mp4")
    assert sum(slept) == 180 and exc.value.ref == PID and exc.value.via == "buffer"
    assert len([s for s in http.sent if "createPost" in s["query"]]) == 1


def test_a_post_buffer_is_still_sending_is_a_note_not_a_failure(monkeypatch):
    q = [entry(youtube={"status": "queued"}, tiktok={"status": "queued"})]

    def slow(e, f):
        raise social.Unconfirmed(f"Buffer tiktok: post {PID} still sending after 180 s", ref=PID, via="buffer")
    lines = social.post_due(q, CFG, lambda e: Path("x.mp4"), {"youtube": lambda e, f: {"url": "https://y"}, "tiktok": slow}, NOW)
    r = q[0]["posts"]["tiktok"]
    assert r["status"] == "unconfirmed" and r["ref"] == PID and r["via"] == "buffer" and PID in r["note"]
    assert [x[0] for x in lines] == ["✅", "⏳"]
    script = _load("social")                      # the run ends green: scripts/social.py fails on ❌ and ⚠️ only
    src = (ROOT / "scripts" / "social.py").read_text(encoding="utf-8")
    assert 'x.startswith(("❌", "⚠️"))' in src
    said = []
    monkeypatch.setattr(script, "ROOT", ROOT / "tests" / "nowhere")
    assert script.report(q, lines, tell=lambda *a: said.append(a)) == []      # not a breaking Short: no comment


def test_an_unconfirmed_post_with_no_id_to_look_up_still_fails_the_run():
    q = [entry(tiktok={"status": "queued"})]

    def lost(e, f):
        raise social.Unconfirmed("Buffer tiktok: no answer to the post request (timeout)")
    lines = social.post_due(q, CFG, lambda e: Path("x.mp4"), {"tiktok": lost}, NOW)
    assert lines[0].startswith("⚠️") and "note" not in q[0]["posts"]["tiktok"]
    assert not pending.lookup_due(q[0]["posts"]["tiktok"], NOW)


def test_the_next_run_writes_the_link_once_buffer_has_sent_it():
    q = [entry(tiktok=held())]
    asked = []

    def state(pid):
        asked.append(pid)
        return {"status": "sent", "url": "https://www.tiktok.com/@aithisweek/video/1", "error": ""}
    lines = social.confirm_pending(q, {"buffer": state}, CFG, NOW)
    r = q[0]["posts"]["tiktok"]
    assert asked == [PID] and lines[0].startswith("✅")
    assert r["status"] == "posted" and r["url"].endswith("/video/1") and r["buffer_id"] == PID
    assert "error" not in r and "note" not in r
    assert social.confirm_pending(q, {"buffer": state}, CFG, NOW) == [] and asked == [PID]     # asked once


def test_still_sending_is_never_sent_again():
    q = [entry(tiktok=held())]
    sent = []
    lines = social.confirm_pending(q, {"buffer": lambda pid: {"status": "sending", "url": "", "error": ""}}, CFG, NOW)
    lines += social.post_due(q, CFG, lambda e: Path("x.mp4"), {"tiktok": lambda e, f: sent.append(e["id"])}, NOW)
    assert sent == [] and q[0]["posts"]["tiktok"]["status"] == "unconfirmed" and lines[0].startswith("⏳")
    assert "Still sending" in q[0]["posts"]["tiktok"]["note"]


def test_a_state_that_cannot_be_read_changes_nothing():
    q = [entry(tiktok=held())]
    before = json.dumps(q)

    def down(pid):
        raise RuntimeError("Buffer: HTTP 503")
    sent = []
    lines = social.confirm_pending(q, {"buffer": down}, CFG, NOW)
    social.post_due(q, CFG, lambda e: Path("x.mp4"), {"tiktok": lambda e, f: sent.append(1)}, NOW)
    assert json.dumps(q) == before and sent == [] and lines[0].startswith("⏳")
    assert social.confirm_pending(q, {}, CFG, NOW) == []          # no Buffer key this run: nothing asked, nothing changed


@pytest.mark.parametrize("state, word", [({"status": "error", "url": "", "error": "TikTok rejected the video"}, "rejected"),
                                         ({"status": "absent", "url": "", "error": ""}, "no longer has")])
def test_only_a_post_buffer_reports_failed_or_gone_is_sent_again_and_once(state, word):
    q = [entry(tiktok=held())]
    sent = []

    def again(e, f):
        sent.append(e["id"])
        return {"buffer_id": "new", "url": "https://www.tiktok.com/@aithisweek/video/2", "via": "buffer"}
    lines = social.confirm_pending(q, {"buffer": lambda pid: state}, CFG, NOW)
    assert q[0]["posts"]["tiktok"]["status"] == "failed" and word in q[0]["posts"]["tiktok"]["error"]
    assert lines[0].startswith("🔁")                      # not a failure of the run: it is sent again just below
    lines += social.post_due(q, CFG, lambda e: Path("x.mp4"), {"tiktok": again}, NOW)
    r = q[0]["posts"]["tiktok"]
    assert sent == [q[0]["id"]] and r["status"] == "posted" and r["attempts"] == 2 and r["url"].endswith("/video/2")


def test_a_post_buffer_failed_on_its_last_try_is_given_up_and_said():
    q = [entry(tiktok=held(attempts=3))]
    lines = social.confirm_pending(q, {"buffer": lambda pid: {"status": "error", "url": "", "error": "rejected"}}, CFG, NOW)
    assert q[0]["posts"]["tiktok"]["status"] == "skipped" and lines[0].startswith("❌")


def test_buffer_state_reads_and_never_posts():
    http = Http({"data": {"post": {"id": PID, "status": "sent", "externalLink": "https://t/1", "error": None}}},
                {"data": {"post": None}}, {"errors": [{"message": "Unauthorized"}]})
    bf = social.Buffer("key", http=http, sleep=lambda s: None)
    assert bf.state(PID) == {"status": "sent", "url": "https://t/1", "error": ""}
    assert bf.state(PID)["status"] == "absent"
    with pytest.raises(RuntimeError, match="Unauthorized"):       # refused is not "gone": nothing is sent again
        bf.state(PID)
    assert all(s["query"].startswith("query") for s in http.sent)


def test_the_hourly_run_wakes_for_a_post_buffer_still_holds_and_stops_after_a_week(tmp_path):
    q = [entry(youtube={"status": "posted"}, tiktok=held())]
    assert pending.anything_to_do(q, NOW)
    assert not pending.anything_to_do(q, datetime(2026, 12, 19, tzinfo=timezone.utc))
    assert not pending.anything_to_do([entry(tiktok={"status": "unconfirmed", "ref": "P", "error": "TikTok publish P: still X"})], NOW)
    late = health.queue_problems(q, datetime(2026, 12, 19, tzinfo=timezone.utc), days=30)
    assert "by hand" in late[0]                                    # past the week a person is asked
    assert "reads how it ended" in health.queue_problems(q, NOW)[0]
    text = (WF / "social.yml").read_text(encoding="utf-8")
    assert "python3 scripts/social_due.py >> \"$GITHUB_OUTPUT\"" in text
    # the gate runs before anything is installed: standard library only
    out = subprocess.run([sys.executable, "-I", "-S", str(ROOT / "scripts" / "social_due.py")], capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.strip() in ("run=true", "run=false"), out.stderr


def test_the_confirmation_is_reported_on_the_issue_and_survives_a_queue_merge(tmp_path, monkeypatch):
    script = _load("social")
    week = "2026-12-10-brk-x-ar"
    (tmp_path / "reviewed" / week).mkdir(parents=True)
    (tmp_path / "reviewed" / week / "breaking.yaml").write_text("title: x\n")
    monkeypatch.setattr(script, "ROOT", tmp_path)
    monkeypatch.setattr(script, "REPORTED", tmp_path / "output" / "reported.txt")
    remote = [entry(week, youtube={"status": "posted", "attempts": 1, "url": "https://y"}, tiktok=held())]
    ours = json.loads(json.dumps(remote))
    lines = social.confirm_pending(ours, {"buffer": lambda pid: {"status": "sent", "url": "https://t/1", "error": ""}}, CFG, NOW)
    said = []
    script.report(ours, lines, tell=lambda *a: said.append(a))
    assert said[0][0] == "posted" and "https://t/1" in said[0][2] and "https://y" in said[0][2]
    merged = social.merge_posts(remote, ours)                       # another job saved the queue meanwhile
    assert merged[0]["posts"]["tiktok"]["status"] == "posted"
    # a failure Buffer reports, with the tries used up, is reported as NOT posted
    bad = [entry(week, tiktok=held(attempts=3))]
    lines = social.confirm_pending(bad, {"buffer": lambda pid: {"status": "error", "url": "", "error": "rejected"}}, CFG, NOW)
    script.report(bad, lines, tell=lambda *a: said.append(a))
    assert said[1][0] == "failed" and "rejected" in said[1][2]


def test_an_approval_saved_while_main_moves_is_tried_again_and_undoes_nobody(tmp_path):
    """The approve step itself, against a real remote: another approval lands between this one's commit and its
    push. The step starts again from main, and both approvals are on main at the end."""
    if not __import__("shutil").which("git"):
        pytest.skip("needs git")
    step = next(s for s in _doc("breaking-post.yml")["jobs"]["approve"]["steps"]
                if s.get("name") == "Plan and approve, saved to main")["run"]

    def git(*a, cwd):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True, capture_output=True)
    origin, seed, work, other = (tmp_path / n for n in ("origin.git", "seed", "work", "other"))
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(seed)], check=True, capture_output=True)
    (seed / "data").mkdir(), (seed / "scripts").mkdir()
    (seed / "data" / "social_queue.json").write_text("[]\n")
    # stand-ins for plan and approve: add this week to the queue file as it is now
    (seed / "scripts" / "social.py").write_text("print('planned')\n")
    (seed / "scripts" / "breaking_post.py").write_text(
        "import json, os, subprocess, sys\n"
        "q = json.load(open('data/social_queue.json'))\n"
        "q.append(sys.argv[1]); json.dump(sorted(set(q)), open('data/social_queue.json', 'w'))\n"
        "flag = os.environ['RACE_FLAG']\n"
        "if not os.path.exists(flag):\n"          # the first time only: someone else's approval reaches main first
        "    open(flag, 'w').close(); subprocess.run(['bash', os.environ['RACE']], check=True)\n")
    git("add", "-A", cwd=seed), git("commit", "-q", "-m", "seed", cwd=seed), git("push", "-q", "origin", "HEAD:main", cwd=seed)
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(other)], check=True, capture_output=True)
    race = tmp_path / "race.sh"
    race.write_text(f"cd {other} && echo '[\"other-week\"]' > data/social_queue.json && git -c user.name=o -c user.email=o@o "
                    "commit -q -am other && git push -q origin HEAD:main\n")
    tools = tmp_path / "bin"
    tools.mkdir()
    (tools / "sleep").write_text("#!/bin/sh\nexit 0\n")
    (tools / "sleep").chmod(0o755)
    (tools / "python").symlink_to(sys.executable)
    env = {**__import__("os").environ, "WEEK": "my-week", "RACE": str(race), "RACE_FLAG": str(tmp_path / "raced"),
           "PATH": f"{tools}:{__import__('os').environ['PATH']}"}
    done = subprocess.run(["bash", "-eo", "pipefail", "-c", step], cwd=work, env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "main moved meanwhile" in done.stdout
    shown = subprocess.run(["git", "--git-dir", str(origin), "show", "main:data/social_queue.json"], capture_output=True, text=True)
    assert json.loads(shown.stdout) == ["my-week", "other-week"]
    # and when main can never be reached the step fails, with the Short named
    env["RACE_FLAG"] = str(tmp_path / "raced2")
    (seed / "x").write_text("x"), git("add", "-A", cwd=seed), git("commit", "-q", "-m", "x", cwd=seed)
    hook = origin / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    race.write_text("true\n")
    env["WEEK"] = "third-week"
    lost = subprocess.run(["bash", "-eo", "pipefail", "-c", step], cwd=work, env=env, capture_output=True, text=True)
    assert lost.returncode == 1 and "::error::" in lost.stdout and "third-week" in lost.stdout
