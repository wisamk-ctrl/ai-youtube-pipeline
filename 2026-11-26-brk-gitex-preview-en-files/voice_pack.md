# Voice-first pack · 2026-11-26-brk-gitex-preview-en

1 chunks · about 0.6 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-11-26-brk-gitex-preview-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 524 chars)

```
GITEX Global opens in Dubai on December 7th. The organisers bill it as the world's biggest tech and AI show. They expect more than 6,000 exhibitors, and visitors from over 120 countries. It opens with a one-day summit, then moves to Expo City Dubai, December 8th to 11th. Microsoft, AWS, Google, G42 and Huawei are on the floor. The big themes: AI sovereignty, data centres, robots and AI agents. We'll bring you the biggest GITEX announcements as they land. Which launch are you most curious about? Tell us in the comments.
```
