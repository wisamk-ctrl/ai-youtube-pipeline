# Voice-first pack · 2026-12-05-brk-nsa-big-tech-warning-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-05-brk-nsa-big-tech-warning-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 548 chars)

```
Apple, Google, Microsoft and OpenAI issued a joint warning. It follows a warning from the US National Security Agency. They say AI-driven threats can overcome existing security measures. Amazon, Anthropic and Oracle also urge organisations to update fast. Neither the NSA nor the companies specified their findings. The NSA points to post-quantum cryptography, built to withstand quantum computer attacks. Britain's cyber centre targets completion of that migration by 2035. Will Gulf organisations speed up their switch to post-quantum encryption?
```
