"""The founder's reply on a Review issue, run through approve.yml's own shell step with a stand-in `gh`.

2026-12-31: "Approve", as a phone writes it, was taken for `publish`: a paid 4K render, then the upload."""
import os
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


def reply(tmp_path: Path, body: str, title: str = "Review: a title (2026-W52)") -> str:
    job = yaml.safe_load((ROOT / ".github" / "workflows" / "approve.yml").read_text(encoding="utf-8"))["jobs"]["act"]
    step = next(s["run"] for s in job["steps"] if s.get("name") == "Start the next step")
    log = tmp_path / "gh.log"
    for name, text in {"gh": f'#!/bin/bash\necho "$@" >> "{log}"\n', "pip": "#!/bin/bash\n", "python3": "#!/bin/bash\necho plan\n"}.items():
        (tmp_path / name).write_text(text)
        (tmp_path / name).chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}", "TITLE": title, "BODY": body, "NUM": "1",
           "GITHUB_REPOSITORY": "o/r"}
    subprocess.run(["bash", "-eo", "pipefail", "-c", step], env=env, cwd=ROOT, check=True, capture_output=True)
    return log.read_text(encoding="utf-8")


@pytest.mark.parametrize("body", ["approve", "Approve", "APPROVE ", "approve.", "Approve\r\n\r\nsent from my phone"])
def test_approve_in_any_case_makes_the_english_version_and_never_publishes(tmp_path, body):
    out = reply(tmp_path, body)
    assert "phase=translate" in out and "final4k" not in out


@pytest.mark.parametrize("body", ["publish", "Publish", "publish!"])
def test_publish_in_any_case_publishes(tmp_path, body):
    assert "final4k=true" in reply(tmp_path, body)


@pytest.mark.parametrize("body", ["approved", "approve it but change the title", "publishing should wait until I listen",
                                  "publish after I hear the new line", "Published?"])
def test_anything_else_starts_nothing_and_says_so(tmp_path, body):
    out = reply(tmp_path, body)
    assert "workflow run" not in out and "did not understand" in out
