# Voice-first pack · 2026-12-03-brk-sample-neurovia-ai-en

1 chunks · about 0.6 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-03-brk-sample-neurovia-ai-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 532 chars)

```
Neurovia AI, an Abu Dhabi company, is bringing its visual data technology to GITEX Global. The problem it tackles: video from cameras keeps filling up storage and networks. Neurovia says its NeuroStream technology cuts visual data storage by up to 95 per cent. And it says quality stays visually lossless, under its tested conditions. At the stand: live CCTV demos, with original and optimised video side by side. It is aimed at public safety, transport, media and education. Find Neurovia AI at Stand H33-C30, December 8th to 11th.
```
