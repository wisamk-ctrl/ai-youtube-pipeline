# Voice-first pack · 2026-12-03-brk-post-quantum-encryption-warning-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-03-brk-post-quantum-encryption-warning-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 513 chars)

```
OpenAI, Google and Apple just backed an NSA encryption warning. The NSA says AI discoveries threaten systems protecting sensitive information. Amazon, Microsoft and Oracle signed too. They urge a move to post-quantum cryptography as soon as possible. Anthropic says Claude found a way to crack a decades-old math problem. Anthropic says it poses no immediate threat to today's systems. Cloudflare CEO Matthew Prince warned: do not ignore this. Will Gulf governments switch to post-quantum encryption by next year?
```
