"""
Phase 3 — Option A: HeyGen (voice + avatar in one API).

HeyGen renders your custom avatar speaking with your cloned voice from text.
A long script is sent as several *scenes*, each with the same avatar and voice,
which HeyGen stitches into one MP4 (a "studio" video). Splitting on sentence
boundaries keeps each scene under the per-scene text limit and avoids
mid-sentence cuts.

Endpoints used (HeyGen API v3; support for v1 and v2 ended 2026-10-31):
    POST /v3/videos  {"type": "studio", "scenes": [...]}  → {"data": {"video_id": ...}}
    GET  /v3/videos/{video_id}  → {"data": {"status", "video_url", "failure_code", "failure_message"}}

`video_url` is a short-lived signed URL, so we download immediately.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

import requests

from pipeline.config import require_env
from pipeline.video.common import VideoGenerationError, download, http, http_once, poll_until
from pipeline import spend

log = logging.getLogger(__name__)

BASE = "https://api.heygen.com"
MAX_SCENES = 50  # HeyGen's limit on scenes per request


class HeyGenClient:
    def __init__(self, cfg: dict[str, Any]) -> None:
        self.vcfg = cfg["video"]
        self.hcfg = dict(cfg["video"]["heygen"])
        if os.environ.get("HEYGEN_AVATAR_TYPE"):
            self.hcfg["avatar_type"] = os.environ["HEYGEN_AVATAR_TYPE"]
        # A secret or workflow input wins; otherwise the presenter's IDs in settings.yaml.
        self.avatar_id = os.environ.get("HEYGEN_AVATAR_ID") or self.hcfg.get("avatar_id") or require_env("HEYGEN_AVATAR_ID")
        if cfg.get("language") == "en":   # English week: the English clone (pipeline/language.py), never the Arabic secret
            self.voice_id = os.environ.get("HEYGEN_VOICE_ID_EN") or self.hcfg.get("voice_id_en") or self.hcfg.get("voice_id") or require_env("HEYGEN_VOICE_ID_EN")
        else:
            self.voice_id = os.environ.get("HEYGEN_VOICE_ID") or self.hcfg.get("voice_id") or require_env("HEYGEN_VOICE_ID")
        self.session = requests.Session()
        self.session.headers.update({
            "X-Api-Key": require_env("HEYGEN_API_KEY"),
            "Content-Type": "application/json",
            "Accept": "application/json",
        })

    def _resolution(self) -> str:
        """The size to ask for. HeyGen renders 4K only for filmed avatars on Avatar III; a photo look stops at 1080p
        and post-production scales it."""
        filmed = self.hcfg["avatar_type"] != "talking_photo" and self.hcfg["full_render_engine"] == "avatar_iii"
        tall = int(self.hcfg["height"])
        return "4k" if filmed and tall >= 2160 else "1080p" if tall >= 1080 else "720p"

    def build_payload(self, chunks: list[str], title: str) -> dict[str, Any]:
        """One scene per text chunk; identical avatar/voice/background keeps cuts invisible."""
        if len(chunks) > MAX_SCENES:
            raise VideoGenerationError(f"{len(chunks)} scenes exceeds HeyGen's {MAX_SCENES}; raise max_chars_per_chunk")
        # No "caption": subtitles are burned in post, where Arabic RTL typography can be controlled.
        return {
            "type": "studio",
            "title": title,
            "aspect_ratio": "16:9",
            "resolution": self._resolution(),
            "scenes": [
                {
                    "type": "avatar_video",
                    "input": {
                        "type": "avatar",       # one type for filmed and photo looks alike
                        "avatar_id": self.avatar_id,
                        "script": chunk,
                        "voice_id": self.voice_id,
                        "voice_settings": {"speed": self.hcfg["voice_speed"]},
                        # always named: HeyGen's default engine, and so the price, changes on 2027-01-01
                        "engine": {"type": self.hcfg["full_render_engine"]},
                        "background": {"type": "color", "color": self.hcfg["background_color"]},
                    },
                }
                for chunk in chunks
            ],
        }

    def submit(self, chunks: list[str], title: str) -> str:
        spend.guard("HeyGen avatar video")
        resp = http_once(self.session, "POST", f"{BASE}/v3/videos", json=self.build_payload(chunks, title))
        body = resp.json()
        if body.get("error") or not body.get("data", {}).get("video_id"):
            raise VideoGenerationError(f"HeyGen rejected the job: {body}")
        video_id = body["data"]["video_id"]
        log.info("HeyGen job submitted: %s (%d scenes)", video_id, len(chunks))
        return video_id

    def wait(self, video_id: str) -> str:
        def check() -> tuple[str, dict[str, Any]]:
            data = http(self.session, "GET", f"{BASE}/v3/videos/{video_id}").json().get("data") or {}
            return data.get("status", "unknown"), data

        data = poll_until(check, done={"completed"}, failed={"failed"},
                          interval=self.vcfg["poll_interval_s"], timeout=self.vcfg["poll_timeout_s"],
                          label=f"HeyGen {video_id}")
        return data["video_url"]

    def render(self, chunks: list[str], title: str, dest: Path) -> Path:
        video_id = self.submit(chunks, title)
        # Persist the job ID first: if this process dies mid-poll, the render
        # (which is already billed) can be recovered with `--resume-video-id`.
        dest.with_suffix(".job.txt").write_text(f"heygen:{video_id}\n", encoding="utf-8")
        return download(self.wait(video_id), dest)

    def resume(self, video_id: str, dest: Path) -> Path:
        return download(self.wait(video_id), dest)
