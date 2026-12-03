"""The stock-clip cache on GitHub (2026-12-03). The render job saved it under a new key on every run, about 2.9 GB
each time with almost nothing new in it. Three of them filled the repository's 10 GB of caches and pushed out the
Whisper model, Chromium and the packages, so renders downloaded those again. The cache is now saved only when its
files changed, and the saves it replaces are deleted."""
import os
from pathlib import Path

import yaml

from scripts import media_cache_keep as keep

ROOT = Path(__file__).resolve().parent.parent
V_PLAIN, V_IMAGE = "6fad" * 16, "70a4" * 16


def _cache(i, key, created, ref="refs/heads/main", version=V_PLAIN):
    return {"id": i, "key": key, "createdAt": created, "ref": ref, "version": version}


def test_the_fingerprint_follows_the_files_not_their_dates(tmp_path):
    (tmp_path / "video").mkdir()
    (tmp_path / "video" / "pixabay_1.mp4").write_bytes(b"a" * 10)
    first = keep.fingerprint(tmp_path)
    os.utime(tmp_path / "video" / "pixabay_1.mp4", (1, 1))                 # a restore sets new dates
    assert keep.fingerprint(tmp_path) == first
    (tmp_path / "video" / "pixabay_2.mp4").write_bytes(b"b")
    assert keep.fingerprint(tmp_path) != first                             # a new clip
    (tmp_path / "video" / "pixabay_2.mp4").unlink()
    assert keep.fingerprint(tmp_path) == first                             # pruned back
    (tmp_path / "video" / "pixabay_1.mp4").write_bytes(b"a" * 11)
    assert keep.fingerprint(tmp_path) != first                             # a file that grew (the verdicts file)
    assert keep.fingerprint(tmp_path / "missing") == keep.fingerprint(tmp_path / "also-missing")


def test_only_the_saves_this_one_replaces_are_deleted():
    caches = [
        _cache(1, "media-100-1", "2026-12-03T15:03:00.185239Z"),
        _cache(2, "media-101-1", "2026-12-03T15:06:27.868961Z"),
        _cache(3, "media-102-1", "2026-12-03T16:30:00.000000Z"),            # saved by another render while this one ran
        _cache(4, "media-200-1", "2026-12-03T17:00:00.000000Z"),            # this run's own save
        _cache(5, "media-090-1", "2026-12-03T10:00:00Z", version=V_IMAGE),  # the container's line: restored only there
        _cache(6, "media-091-1", "2026-12-03T10:00:00Z", ref="refs/heads/other"),
        _cache(7, "whisper-medium-small.en-v4", "2026-12-01T10:00:00Z"),
    ]
    stale = keep.stale(caches, key="media-200-1", ref="refs/heads/main", started="2026-12-03T16:00:00Z")
    assert stale == [1, 2]


def test_nothing_is_deleted_unless_this_runs_save_is_there():
    caches = [_cache(1, "media-100-1", "2026-12-03T15:03:00Z"), _cache(2, "media-101-1", "2026-12-03T15:06:27Z")]
    assert keep.stale(caches, key="media-200-1", ref="refs/heads/main", started="2026-12-03T16:00:00Z") == []


def test_the_render_job_saves_the_cache_only_when_it_changed():
    flow = (ROOT / ".github" / "workflows" / "weekly.yml").read_text(encoding="utf-8")
    steps = yaml.safe_load(flow)["jobs"]["render"]["steps"]
    uses = [s.get("uses", "") for s in steps]
    media = [s for s in steps if "MEDIA_CACHE" in str(s.get("with", {}).get("path", ""))]
    assert [s["uses"].split("@")[0] for s in media] == ["actions/cache/restore", "actions/cache/save"]
    assert not any(u.startswith("actions/cache@") and "MEDIA" in str(s.get("with")) for u, s in zip(uses, steps))
    restore, save = media
    assert restore["with"]["restore-keys"] == "media-" and save["with"]["key"] == restore["with"]["key"]
    assert "steps.media_after.outputs.changed == 'true'" in save["if"] and "always()" in save["if"]
    names = [s.get("name", "") for s in steps]
    run, drop = names.index("Run phase"), [i for i, s in enumerate(steps) if "media_cache_keep stale" in str(s.get("run", ""))][0]
    assert steps.index(restore) < run < steps.index(save) < drop                  # delete only after the new save
    assert "steps.media_save.outcome == 'success'" in steps[drop]["if"]
    assert "gh cache delete" in steps[drop]["run"]
