# Voice-first pack · 2026-12-03-brk-amazon-ergo-open-weights-en

1 chunks · about 0.7 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-03-brk-amazon-ergo-open-weights-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 616 chars)

```
Amazon just released Ergo, a frontier AI model with open weights. Open weights means anyone can download it and run it on their own hardware. It has 1.1 trillion parameters, and uses 55 billion for each token. Amazon built it for coding, and for AI agents that work through long tasks. In Amazon's own tests, it ranks first among US open-weights models on seven coding benchmarks. On Amazon Bedrock it costs 1 dollar per million input tokens, and 3 for output. The licence is free and allows commercial products, under an acceptable use policy. Would Gulf firms run an open model like this in their own data centres?
```
