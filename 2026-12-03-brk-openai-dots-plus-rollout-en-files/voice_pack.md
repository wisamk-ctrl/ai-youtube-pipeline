# Voice-first pack · 2026-12-03-brk-openai-dots-plus-rollout-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-03-brk-openai-dots-plus-rollout-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 464 chars)

```
OpenAI is giving its Dots agent to ChatGPT Plus subscribers. Dots runs on its own virtual computer and works around the clock. It can book tables, order groceries or draft emails. In the U.S., Plus subscribers can let Dots make purchases through ChatGPT's Wallet. Salesforce is also bringing its sales and marketing workflows into ChatGPT and Dots. OpenAI says ChatGPT now has 1.2 billion weekly active users. Would Gulf companies hand routine work to an AI agent?
```
