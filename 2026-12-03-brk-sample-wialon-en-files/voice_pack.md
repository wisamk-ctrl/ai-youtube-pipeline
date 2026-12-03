# Voice-first pack · 2026-12-03-brk-sample-wialon-en

1 chunks · about 0.6 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-03-brk-sample-wialon-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 543 chars)

```
Wialon is bringing AI agents for vehicle fleets to GITEX Global. You describe a task in plain language. The agent sets up vehicles, checks devices and builds reports. Fleet data can also be questioned through ChatGPT or Claude. Wialon says more than 4 million vehicles are connected, in over 160 countries. Its Saudi data centre went live in August 2026, so fleet data can stay in the Kingdom. It says more than 40 Saudi companies run over 100,000 vehicles on Wialon. Live demos daily at half past two, Hall 5, Booth C20, December 8th to 11th.
```
