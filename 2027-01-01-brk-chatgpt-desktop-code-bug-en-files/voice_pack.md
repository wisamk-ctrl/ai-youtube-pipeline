# Voice-first pack · 2027-01-01-brk-chatgpt-desktop-code-bug-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2027-01-01-brk-chatgpt-desktop-code-bug-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 457 chars)

```
ChatGPT's desktop app sent users' code to OpenAI without permission. It happened even with both core privacy controls switched on. Security startup Mooth says working on Git code repositories triggered it. Up to 1 MiB left after every prompt. OpenAI's Thibault Sottiaux says the faulty code arrived in a June update. OpenAI has fixed the bug and removed the data. It now promises an audit. In the Gulf, would your team allow or block desktop AI coding apps?
```
