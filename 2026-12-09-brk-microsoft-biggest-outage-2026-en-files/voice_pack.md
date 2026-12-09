# Voice-first pack · 2026-12-09-brk-microsoft-biggest-outage-2026-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-09-brk-microsoft-biggest-outage-2026-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 502 chars)

```
Microsoft's November outage was 2026's biggest, says Downdetector owner Ookla. It drew about 3.95 million user reports in a single day. Outlook, Teams, Microsoft 365 and Copilot were hit for about 20 hours. Hospitals, government agencies and immigration services felt it too, the report says. YouTube came second, with about 2.77 million reports in February. Ookla says outages aren't necessarily more frequent, but their scale is growing. Should Gulf companies keep a backup for their workplace tools?
```
