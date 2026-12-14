# Voice-first pack · 2026-12-14-brk-microsoft-azure-indigo-outage-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-14-brk-microsoft-azure-indigo-outage-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 506 chars)

```
Microsoft Azure outage grounds over 250 IndiGo flights. India's largest airline cancelled more than 250 flights on Monday. Microsoft says Azure storage failed across multiple regions on Sunday. Its first look points to a software or configuration change. Microsoft told CNBC it was not a cyberattack. India's aviation ministry is monitoring round the clock. IndiGo now says its systems are back online, offering refunds or free rebooking. One cloud or two: which would your company run critical systems on?
```
