"""Preview media go to the `preview-media` release, not the previews branch (2026-12-11: ten 30-90 MB previews a day
committed to the branch made the repo 7.4 GB; the branch's size cap bounded its tree, not its history)."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import preview_media as pm  # noqa: E402


def test_asset_names_and_links():
    assert pm.asset_name("2026-W49-en.mp4") == "2026-W49-en.mp4"
    assert pm.asset_name("2026-W49-en-files/short_01.mp4") == "2026-W49-en-files.short_01.mp4"
    assert pm.url("2026-W49-en-files/short_01.mp4", "o/r") == \
        "https://github.com/o/r/releases/download/preview-media/2026-W49-en-files.short_01.mp4"
    # A tag named like the branch would shadow it in `git fetch origin previews` (tags resolve first)
    assert pm.TAG != "previews"


def test_only_audio_and_video_leave_the_folder(tmp_path):
    (tmp_path / "w-files" / "cards").mkdir(parents=True)
    for f in ["w.mp4", "w-voice.mp3", "w-voice.md", "w-files/short_01.mp4", "w-files/items.json",
              "w-files/contact_sheet.jpg", "w-files/cards/a.png", "w-files/x.M4A"]:
        (tmp_path / f).write_bytes(b"x")
    assert pm.media_files(tmp_path) == ["w-files/short_01.mp4", "w-files/x.M4A", "w-voice.mp3", "w.mp4"]


def test_prune_takes_the_oldest_first_and_never_the_new_upload():
    a = [{"id": i, "name": n, "size": s, "updated_at": t} for i, (n, s, t) in enumerate([
        ("new.mp4", 50, "2026-12-01T00:00:00Z"),      # oldest time, but just uploaded under this name: kept
        ("old.mp4", 40, "2026-12-02T00:00:00Z"),
        ("mid.mp4", 30, "2026-12-03T00:00:00Z"),
        ("young.mp4", 20, "2026-12-04T00:00:00Z")])]
    assert [x["name"] for x in pm.prune_plan(a, {"new.mp4"}, cap_bytes=80, max_assets=99)] == ["old.mp4", "mid.mp4"]
    assert pm.prune_plan(a, set(), cap_bytes=1000, max_assets=99) == []
    assert [x["name"] for x in pm.prune_plan(a, {"new.mp4"}, cap_bytes=1000, max_assets=3)] == ["old.mp4"]
    # Nothing but kept assets left: the plan ends instead of looping
    assert pm.prune_plan(a[:1], {"new.mp4"}, cap_bytes=0, max_assets=0) == []


class FakeGh:
    """Answers the `gh` calls preview_media makes; records them."""

    def __init__(self, existing=None, release=True):
        self.calls, self.uploaded, self.deleted = [], [], []
        self.release, self.assets = release, list(existing or [])

    def __call__(self, cmd, capture_output=True, text=True):
        args = cmd[1:]
        self.calls.append(args)
        out, code = "", 0
        if args[:2] == ["api", "-X"] and args[2] == "POST":
            self.release, out = True, json.dumps({"id": 7})
        elif args[:2] == ["api", "-X"] and args[2] == "DELETE":
            self.deleted.append(args[3].rsplit("/", 1)[1])
        elif args[0] == "api" and "/releases/tags/" in args[1]:
            out, code = (json.dumps({"id": 7}), 0) if self.release else ('{"message":"Not Found"}', 1)
        elif args[:2] == ["api", "--paginate"]:
            out = "\n".join(json.dumps(a) for a in self.assets)
        elif args[:2] == ["release", "upload"]:
            files = [a for a in args[2:] if a.startswith("/")]
            self.uploaded += [Path(f).name for f in files]
            self.assets += [{"id": 100 + n, "name": Path(f).name, "size": Path(f).stat().st_size,
                             "updated_at": "2026-12-11T00:00:00Z"} for n, f in enumerate(files)]
        return subprocess.CompletedProcess(cmd, code, out if code == 0 else "", "" if code == 0 else out)


def test_push_uploads_under_the_asset_names_empties_the_folder_and_prunes(tmp_path, monkeypatch):
    monkeypatch.setattr(pm, "CAP_GB", 1e-9 * 25)   # 25 bytes
    (tmp_path / "w-files").mkdir()
    (tmp_path / "w.mp4").write_bytes(b"v" * 10)
    (tmp_path / "w-files" / "short_01.mp4").write_bytes(b"s" * 5)
    (tmp_path / "w-files" / "items.json").write_text("[]")
    gh = FakeGh(existing=[{"id": 1, "name": "old.mp4", "size": 30, "updated_at": "2026-11-01T00:00:00Z"}], release=False)
    moved = pm.push(tmp_path, run=gh)
    assert moved == ["w-files/short_01.mp4", "w.mp4"]
    assert sorted(gh.uploaded) == ["w-files.short_01.mp4", "w.mp4"]
    assert ["--clobber"] == [a for c in gh.calls if c[:2] == ["release", "upload"] for a in c if a == "--clobber"]
    assert any(c[:3] == ["api", "-X", "POST"] for c in gh.calls)      # the release was made
    assert gh.deleted == ["1"]                                         # the old asset, over the cap
    assert not (tmp_path / "w.mp4").exists() and (tmp_path / "w-files" / "items.json").exists()


def test_push_with_no_media_calls_nothing(tmp_path):
    (tmp_path / "a.md").write_text("x")
    gh = FakeGh()
    assert pm.push(tmp_path, run=gh) == [] and gh.calls == []


FAKE_GH = r'''#!/usr/bin/env python3
import json, os, sys
log = os.environ["FAKE_GH_LOG"]
a = sys.argv[1:]
open(log, "a").write(json.dumps(a) + "\n")
if a[:2] == ["api", "--paginate"]:
    sys.exit(0)
if a[0] == "api" and "/releases/tags/" in a[1]:
    print(json.dumps({"id": 7})); sys.exit(0)
'''


def _git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


@pytest.mark.skipif(not shutil.which("git"), reason="needs git")
def test_preview_sh_sends_media_to_the_release_and_files_to_the_branch(tmp_path):
    """scripts/preview.sh end to end (the voice preview: no ffmpeg needed), against a local remote."""
    remote = tmp_path / "remote.git"
    _git("init", "-q", "--bare", "-b", "previews", str(remote), cwd=tmp_path)
    seed = tmp_path / "seed"
    seed.mkdir()
    _git("init", "-q", "-b", "previews", cwd=seed)
    (seed / "wk-voice.mp3").write_bytes(b"old cut")      # an older copy, now replaced by the release asset
    (seed / "other-week.mp4").write_bytes(b"keep me")
    (seed / "notes.txt").write_text("keep")
    _git("add", "-A", cwd=seed)
    _git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "seed", cwd=seed)
    _git("push", "-q", str(remote), "HEAD:previews", cwd=seed)

    week = tmp_path / "art" / "wk"
    week.mkdir(parents=True)
    (week / "voice_check.mp3").write_bytes(b"new cut")
    (week / "ownvoice.md").write_text("# report\n")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "gh").write_text(FAKE_GH)
    (bindir / "gh").chmod(0o755)
    log = tmp_path / "gh.log"
    work = tmp_path / "work"
    (work / "scripts").mkdir(parents=True)
    for f in ("preview.sh", "preview_media.py", "__init__.py"):
        shutil.copy(ROOT / "scripts" / f, work / "scripts" / f)
    env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}", "FAKE_GH_LOG": str(log), "GH_TOKEN": "T",
           "GITHUB_REPOSITORY": "o/r", "GIT_CONFIG_COUNT": "1",
           "GIT_CONFIG_KEY_0": f"url.{remote.as_uri()}.insteadOf", "GIT_CONFIG_VALUE_0": "https://x-access-token:T@github.com/o/r",
           "GITHUB_STEP_SUMMARY": "/dev/null"}

    def run():
        return subprocess.run(["bash", "scripts/preview.sh", "voice", "wk", str(week)], cwd=work, env=env,
                              capture_output=True, text=True, timeout=60)

    r = run()
    assert r.returncode == 0, r.stdout + r.stderr
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    up = [c for c in calls if c[:2] == ["release", "upload"]]
    assert len(up) == 1 and up[0][2] == "preview-media" and any(a.endswith("/wk-voice.mp3") for a in up[0])
    tree = _git("ls-tree", "-r", "--name-only", "previews", cwd=remote).split()
    assert "wk-voice.md" in tree and "wk-voice.mp3" not in tree and {"other-week.mp4", "notes.txt"} <= set(tree)
    commits = _git("rev-list", "--count", "previews", cwd=remote).strip()

    # The same preview again: the media goes to the release, the branch has nothing new and gets no commit
    (week / "voice_check.mp3").write_bytes(b"newer cut")
    r = run()
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Nothing for the previews branch" in r.stdout
    assert _git("rev-list", "--count", "previews", cwd=remote).strip() == commits
