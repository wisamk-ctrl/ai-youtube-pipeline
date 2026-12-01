# Voice-first pack · 2026-12-01-brk-anthropic-model-delay-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-01-brk-anthropic-model-delay-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 466 chars)

```
Anthropic has delayed an AI model by 6 weeks. Yahoo Finance discussed the move with Jeff Richards of Notable Capital. His firm was an early investor in Anthropic, now a public company. Richards says Anthropic has always called itself the responsible AI company. He says slowing down signals confidence in where the company is headed. Letters from Dario and Sam Altman say AI must stay under control. Should Gulf companies prefer AI vendors that slow down for safety?
```
