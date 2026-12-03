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
    for package in ("ffmpeg", "fonts-noto-core", "git", "gh", "zstd", "tzdata"):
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
