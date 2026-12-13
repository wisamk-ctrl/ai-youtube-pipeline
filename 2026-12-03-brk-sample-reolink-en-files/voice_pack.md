# Voice-first pack · 2026-12-03-brk-sample-reolink-en

1 chunks · about 0.6 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-03-brk-sample-reolink-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 511 chars)

```
Reolink is bringing its newest security cameras to GITEX Global. The OMVI 3i Series makes its Middle East debut, with panoramic coverage and intelligent tracking. Its ReoNeura AI runs on the camera itself. Reolink says that means fast response, private data and no subscription fees. You can train it for your own scenario, like a bicycle leaving its parking spot. For businesses, the Professional Series adds 21 times optical zoom and 24-hour heat maps. Find Reolink in Hall 1, Booth C15, December 8th to 11th.
```
