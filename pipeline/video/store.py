"""What was paid for once, kept where the next run finds it (founder 2026-12-09: "never pay twice").

The sentence stores (eleven_sentences.yaml, heygen_sentences.yaml) and the face store (faces.yaml) live in the
week's folder and, after every change, as assets of the week's `voice-<week>` GitHub release, beside the audio they
point to. A run that fails keeps no artifact of its own that the next run reads (weekly.yml uploads the week's
artifact only on success), so the next run reads the release copy back and merges it: the stores are keyed by
content (a sentence's text and voice settings, a face's text, picture and engine), so a merge can never mix up two
lines."""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Callable

import requests

log = logging.getLogger(__name__)


def _repo() -> str:
    return os.environ.get("GITHUB_REPOSITORY", "wisamk-ctrl/ai-youtube-pipeline")


def remote(tag: str, name: str) -> dict[str, Any] | None:
    """The release copy of a store, or None (no release yet, no copy, offline)."""
    import yaml
    try:
        r = requests.get(f"https://github.com/{_repo()}/releases/download/{tag}/{name}", timeout=60)
        if r.status_code != 200:
            return None
        data = yaml.safe_load(r.text) or {}
        return data if isinstance(data, dict) else None
    except Exception as exc:  # noqa: BLE001 — the local copy still holds
        log.warning("Store %s/%s not read from the release: %s", tag, name, str(exc)[:160])
        return None


def upload(files: list[Path], tag: str) -> dict[str, str]:
    """Files onto the week's release (created when missing); file name → public link."""
    from pipeline.video.eleven_tts import publish
    return publish(files, tag)


def load(path: Path, tag: str, remote_fn: Callable[[str, str], dict | None] | None = None) -> dict[str, Any]:
    """The local store merged with its release copy. A key in both keeps the local entry (it is the newer)."""
    import yaml
    local: dict[str, Any] = {}
    if path.exists():
        try:
            local = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError):
            local = {}
    far = (remote_fn or remote)(tag, path.name) or {}
    merged = {**far, **local}
    if len(merged) > len(local):
        log.info("Store %s: %d entries kept from an earlier run's release copy", path.name, len(merged) - len(local))
    return merged


def save(path: Path, data: dict[str, Any], tag: str, upload_fn: Callable[[list[Path], str], Any] | None = None) -> None:
    """Writes the store, then puts a copy on the release. A failed upload is logged: the local copy is kept."""
    import yaml
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    try:
        (upload_fn or upload)([path], tag)
    except Exception as exc:  # noqa: BLE001 — the paid audio is already on the release; this is its index
        log.warning("Store %s not copied to the release %s: %s", path.name, tag, str(exc)[:200])
