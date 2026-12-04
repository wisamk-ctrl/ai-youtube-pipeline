"""The render image (2026-12-03). The render job installed ffmpeg, the Arabic font and Chromium on every run, from
a mirror that is sometimes slow (30 s to 9 min), and a day of caching the packages ended with a failed render. The
tools are now built once into an image. These keep the recipe, the build and the render job saying the same thing."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
RECIPE = ROOT / "docker" / "render"
FLOWS = ROOT / ".github" / "workflows"


def _ref(repo: str, cwd: Path = ROOT) -> str:
    out = subprocess.run(["bash", str(cwd / "docker" / "render" / "ref.sh")], capture_output=True, text=True,
                         env={**os.environ, "GITHUB_REPOSITORY": repo}, check=True)
    return out.stdout.strip()


def test_the_recipe_holds_what_the_render_job_installed():
    text = (RECIPE / "Dockerfile").read_text(encoding="utf-8")
    froms = [line for line in text.splitlines() if line.startswith("FROM ")]
    assert froms and all("@sha256:" in line for line in froms)             # the bases cannot change under us
    assert "ubuntu:26.04@" in text                                          # the runner's own release: the same ffmpeg
    # DejaVu and Lato: the plain machine has them, and a card's sans-serif / monospace fallback resolves by the list
    for package in ("ffmpeg", "fonts-noto-core", "fonts-dejavu-core", "fonts-lato", "git", "gh", "zstd", "tzdata"):
        assert f" {package}" in text, package
    assert "requirements.lock" in text and "playwright install --with-deps chromium" in text
    assert "python install 3.12" in text
    assert "ln -sf bash /bin/sh" in text       # a container job runs steps with sh; the job's steps are written for bash


@pytest.mark.skipif(not shutil.which("sha256sum"), reason="needs sha256sum")
def test_the_image_is_named_by_its_recipe_and_packages(tmp_path):
    ref = _ref("Some/Repo")
    assert ref.startswith("ghcr.io/some/repo/render:") and len(ref.rsplit(":", 1)[1]) == 16
    assert _ref("Some/Repo") == ref
    copy = tmp_path / "repo"
    (copy / "docker" / "render").mkdir(parents=True)
    for name in ("Dockerfile", "ref.sh"):
        shutil.copy(RECIPE / name, copy / "docker" / "render" / name)
    (copy / "requirements.lock").write_text((ROOT / "requirements.lock").read_text() + "extra==1.0\n")
    assert _ref("Some/Repo", copy) != ref      # another package list is another image; the old one stays for old commits


def test_the_build_checks_the_image_before_it_is_pushed():
    flow = (FLOWS / "render-image.yml").read_text(encoding="utf-8")
    doc = yaml.safe_load(flow)
    assert doc["permissions"] == {"contents": "read", "packages": "write"}
    assert "docker/render/ref.sh" in flow
    assert 0 < flow.index("check.sh") < flow.index("docker push")
    assert "org.opencontainers.image.source=" in flow       # ties the package to this repo: the first push was denied without it
    paths = doc[True]["push"]["paths"]                                      # PyYAML reads the key `on` as True
    assert "requirements.lock" in paths and "docker/render/**" in paths
    check = (RECIPE / "check.sh").read_text(encoding="utf-8")
    for probe in ("ffmpeg", "faster_whisper", "chromium.launch", "Noto", "gh --version", "zstd"):
        assert probe in check, probe


def _weekly() -> dict:
    return yaml.safe_load((FLOWS / "weekly.yml").read_text(encoding="utf-8"))


def test_renders_use_the_image_unless_a_run_turns_it_off():
    """2026-12-04, after three green 4K runs in the image: on by default, so the renders the other workflows start
    (which pass no `image` input) use it too. `image=false` on a run is the way back to the plain machine."""
    doc = _weekly()
    switch = doc[True]["workflow_dispatch"]["inputs"]["image"]
    assert switch["type"] == "boolean" and switch["default"] is True
    find = doc["jobs"]["image"]
    assert "inputs.image" in find["if"] and find["outputs"]["ref"] == "${{ steps.find.outputs.ref }}"
    step = find["steps"][-1]["run"]
    assert "docker/render/ref.sh" in step and "manifest inspect" in step       # the name the build pushed, looked up
    assert doc["permissions"]["packages"] == "read"


def test_a_render_never_waits_on_the_image():
    """No image (not asked for, not built, the registry down, the lookup failed): the job runs on the machine and
    installs its tools as before. With the image, nothing is installed."""
    render = _weekly()["jobs"]["render"]
    assert render["needs"] == ["image"] and "!cancelled()" in render["if"]     # a skipped or failed lookup is no stop
    assert render["container"]["image"] == "${{ needs.image.outputs.ref }}"
    installs = [s for s in render["steps"] if "needs.image.outputs.ref == ''" in str(s.get("if", ""))]
    said = " ".join(str(s.get("uses", "")) + str(s.get("run", "")) + str(s.get("name", "")) for s in installs)
    for part in ("setup-python", "pip install -r requirements.lock", "Cache Chromium", "apt-get install -y -qq ffmpeg",
                 "playwright install --with-deps chromium"):
        assert part in said, part
    rest = [s for s in render["steps"] if s not in installs]
    assert not any("apt-get" in str(s.get("run", "")) or "pip install" in str(s.get("run", "")) for s in rest)
    assert any("Whisper" in str(s.get("name", "")) for s in rest)              # the model and the clips are still kept
