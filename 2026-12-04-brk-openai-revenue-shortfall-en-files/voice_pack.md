# Voice-first pack · 2026-12-04-brk-openai-revenue-shortfall-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-04-brk-openai-revenue-shortfall-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 493 chars)

```
OpenAI is missing its revenue targets, the Journal reports. It ended November at about $50 billion in annualized revenue. That is roughly unchanged from two months earlier. And nearly 20% below the company's internal target for the quarter. Nvidia shares fell 7% as the AI trade came under pressure. Neocloud providers CoreWeave and Nebius both fell more than 8%. OpenAI has projected around $750 billion in computing spending through 2030. Would your company still build on OpenAI after this?
```
