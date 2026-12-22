# Voice-first pack · 2026-12-22-brk-xbox-live-sign-in-outage-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-22-brk-xbox-live-sign-in-outage-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 495 chars)

```
Microsoft confirms a major Xbox Live sign-in outage before Christmas. Downdetector problem reports passed 3,500, Tom's Guide reports. Microsoft says features needing sign-in, like most games and apps, won't work. Many consoles wrongly showed a no-internet error, Men's Journal reports. Users complained they couldn't play games they own offline. By 8:55 a.m., Microsoft said it was close to a fix. No cause given yet. Gulf teams: would your company keep an offline fallback for sign-in failures?
```
