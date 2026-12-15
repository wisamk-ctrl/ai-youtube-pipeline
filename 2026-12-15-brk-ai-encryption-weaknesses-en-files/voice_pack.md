# Voice-first pack · 2026-12-15-brk-ai-encryption-weaknesses-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-15-brk-ai-encryption-weaknesses-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 506 chars)

```
Anthropic and OpenAI used AI to find weaknesses in encryption. Both used unreleased models on maths protecting internet data. The firms say today's encryption has not been broken. The worry: attackers steal encrypted data now, to decrypt it later. Anthropic reported its findings to the US government and restricted access. Both are moving to post-quantum encryption earlier than planned. They expect to finish in the first half of 2027. In the Gulf, would your organisation move to post-quantum early too?
```
