# Voice-first pack · 2026-12-03-brk-sample-doogee-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-03-brk-sample-doogee-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 424 chars)

```
DOOGEE is coming to GITEX Global with a phone built wide. The Wide Core has a 6.38-inch screen in a 16 by 10 shape, for a tablet-like view in one hand. It fits a 6,500 milliamp-hour battery into a body 8.5 millimetres thin. Two smaller versions, Wide Lite and Wide Mini, follow the same idea. Also on the stand: tablets from 7 to 14 inches, rugged phones and home devices. Find DOOGEE at Booth H42-A10, December 8th to 11th.
```
