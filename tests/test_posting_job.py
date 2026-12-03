"""The posting job, as it runs on GitHub (2026-12-03). It has no ffmpeg and no browser, and nothing exercised it
before a change merged: a cover change that called ffmpeg passed every test and then stopped two breaking Shorts
from being posted, under an issue comment that read "Posted". These tests run the job's own steps without ffmpeg,
and the alert that now goes out when a post fails."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_script", ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def no_tools(tmp_path, monkeypatch):
    """The posting job's machine: Python and nothing else on the path."""
    empty = tmp_path / "bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))


def test_planning_a_short_with_a_cover_needs_nothing_but_python(tmp_path, monkeypatch, no_tools, capsys):
    week = "2026-12-03-brk-test-story-en"
    script = _load("social")
    out = tmp_path / "output" / week
    (out / "shorts").mkdir(parents=True)
    (out / "shorts" / "short_01.mp4").write_bytes(b"video")
    (out / "shorts" / "short_01_cover.png").write_bytes(b"\x89PNG not really")
    (out / "shorts" / "shorts.json").write_text(json.dumps(
        [{"title": "A test story", "file": "short_01.mp4", "cover": "short_01_cover.png"}]))
    queue = tmp_path / "queue.json"
    calls = []

    def gh(*args):
        calls.append(args)
        return ""
    monkeypatch.setattr(script, "ROOT", tmp_path)
    monkeypatch.setattr(script, "QUEUE", queue)
    monkeypatch.setattr(script, "gh", gh)
    monkeypatch.setenv("GITHUB_REPOSITORY", "someone/somewhere")
    script.plan(week)
    saved = json.loads(queue.read_text())
    entries = saved if isinstance(saved, list) else saved.get("queue", saved.get("entries", []))
    mine = [e for e in entries if e["id"] == f"{week}#1"]
    assert len(mine) == 1 and mine[0]["cover"] and not mine[0].get("cover_jpg")
    upload = next(c for c in calls if c[:2] == ("release", "upload"))
    assert any(str(a).endswith(".mp4") for a in upload) and any(str(a).endswith(".png") for a in upload)
    assert "cover JPEG not made" in capsys.readouterr().out


def test_a_failed_post_is_reported_as_not_posted_with_its_own_issue_and_alert(monkeypatch):
    script = _load("breaking_issue")
    ran, sent = [], []

    class Done:
        returncode, stdout = 0, ""

    def run(cmd, **kw):
        ran.append(cmd)
        d = Done()
        d.stdout = "37\n" if cmd[:3] == ["gh", "issue", "list"] and "--search" in cmd else ""
        return d
    monkeypatch.setattr(script.subprocess, "run", run)
    monkeypatch.setitem(sys.modules, "scripts.notify", type(sys)("scripts.notify"))
    sys.modules["scripts.notify"].whatsapp = lambda text: sent.append(text) or True
    monkeypatch.setenv("GITHUB_REPOSITORY", "someone/somewhere")
    monkeypatch.setenv("RUN_URL", "https://github.com/someone/somewhere/actions/runs/1")
    script.main("failed", "2026-12-03-brk-x-en", "")
    created = next(c for c in ran if c[:3] == ["gh", "issue", "create"])
    assert created[created.index("--title") + 1] == "Short not posted: 2026-12-03-brk-x-en"
    assert created[created.index("--label") + 1] == "run-failed"
    body = created[created.index("--body") + 1]
    assert "NOT posted" in body and "@someone" in body and "actions/runs/1" in body and "post 2026-12-03-brk-x-en" in body
    said = next(c for c in ran if c[:3] == ["gh", "issue", "comment"])
    assert "NOT posted" in said[said.index("--body") + 1] and "**Posted" not in said[said.index("--body") + 1]
    assert sent and "NOT POSTED" in sent[0]


def test_a_post_that_went_out_closes_its_alert(monkeypatch):
    script = _load("breaking_issue")
    ran = []

    class Done:
        returncode, stdout = 0, ""

    def run(cmd, **kw):
        ran.append(cmd)
        d = Done()
        if cmd[:3] == ["gh", "issue", "list"]:
            d.stdout = "37\n" if "--search" in cmd else "91\n"
        return d
    monkeypatch.setattr(script.subprocess, "run", run)
    monkeypatch.setitem(sys.modules, "scripts.notify", type(sys)("scripts.notify"))
    sys.modules["scripts.notify"].whatsapp = lambda text: True
    monkeypatch.setenv("GITHUB_REPOSITORY", "someone/somewhere")
    script.main("posted", "2026-12-03-brk-x-en", "- youtube: posted https://y")
    assert ["gh", "issue", "close", "91"] == next(c for c in ran if c[:3] == ["gh", "issue", "close"])[:4]


def test_the_posting_workflow_reports_a_failed_step_as_failed():
    text = (ROOT / ".github" / "workflows" / "breaking-post.yml").read_text(encoding="utf-8")
    assert 'steps.post.outcome }}" != "success"' in text and "kind=failed" in text
    assert 'breaking_issue.py "$kind" "$WEEK"' in text and 'breaking_issue.py posted' not in text
    assert "RUN_URL:" in text


def test_a_jpeg_made_in_the_render_is_sent_without_ffmpeg(tmp_path, monkeypatch, no_tools):
    """The render has ffmpeg and leaves the cover's JPEG beside it; the posting job only has to copy it."""
    week = "2026-12-03-brk-test-story-en"
    script = _load("social")
    out = tmp_path / "output" / week
    (out / "shorts").mkdir(parents=True)
    (out / "shorts" / "short_01.mp4").write_bytes(b"video")
    (out / "shorts" / "short_01_cover.png").write_bytes(b"png")
    (out / "shorts" / "short_01_cover.jpg").write_bytes(b"jpeg made in the render")
    (out / "shorts" / "shorts.json").write_text(json.dumps(
        [{"title": "A test story", "file": "short_01.mp4", "cover": "short_01_cover.png"}]))
    queue, calls = tmp_path / "queue.json", []
    monkeypatch.setattr(script, "ROOT", tmp_path)
    monkeypatch.setattr(script, "QUEUE", queue)
    monkeypatch.setattr(script, "gh", lambda *a: calls.append(a) or "")
    monkeypatch.setenv("GITHUB_REPOSITORY", "someone/somewhere")
    script.plan(week)
    saved = json.loads(queue.read_text())
    entries = saved if isinstance(saved, list) else saved.get("queue", saved.get("entries", []))
    mine = next(e for e in entries if e["id"] == f"{week}#1")
    assert mine["cover_jpg"].endswith(".jpg")
    upload = next(c for c in calls if c[:2] == ("release", "upload"))
    sent = next(Path(a) for a in upload if str(a).endswith(".jpg"))
    assert sent.read_bytes() == b"jpeg made in the render"


def test_a_name_that_is_no_short_is_said_on_the_issue():
    text = (ROOT / ".github" / "workflows" / "breaking-post.yml").read_text(encoding="utf-8")
    step = text[text.index("- name: Which Short?"):text.index("- uses: actions/setup-python")]
    assert 'breaking_issue.py failed' in step and "|| true" in step and "exit 1" in step
