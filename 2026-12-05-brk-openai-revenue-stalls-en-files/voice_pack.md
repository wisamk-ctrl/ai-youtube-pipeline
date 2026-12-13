# Voice-first pack · 2026-12-05-brk-openai-revenue-stalls-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 1 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-05-brk-openai-revenue-stalls-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 458 chars)

```
OpenAI's revenue stalled in November, the Wall Street Journal reports. The ChatGPT maker hit $50 billion in annualized revenue. That is almost 20% below its internal fourth-quarter target. Growth was essentially flat since September, the report says. Oracle stock fell 8.7% on Friday, Yahoo Finance reports. OpenAI is Oracle's anchor AI cloud customer. Broadcom fell 8.4% and Intel 7% as chip stocks slid. Will Gulf data center plans slow if AI demand cools?
```
