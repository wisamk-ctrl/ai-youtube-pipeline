# Voice-first pack · 2026-11-29-brk-eisman-ai-revenue-concentration-en

1 chunks · about 0.6 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-11-29-brk-eisman-ai-revenue-concentration-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 481 chars)

```
Steve Eisman says OpenAI and Anthropic fuel hyperscalers' AI revenue. Citing Wall Street reports, he puts their share at 70%. That covers Microsoft, Amazon and Alphabet. Microsoft's capex reached $116 billion in fiscal 2026, Yahoo Finance reports. He says both labs lose a lot of money and are in a price war. He puts their combined future commitments at $2 trillion. If either fails, he says AI capex would slow enormously. In the Gulf, would your company rely on just one AI lab?
```
