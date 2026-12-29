# Voice-first pack · 2026-12-02-brk-aws-anthropic-claude-on-premises-en

1 chunks · about 0.6 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-02-brk-aws-anthropic-claude-on-premises-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 540 chars)

```
AWS and Anthropic just put Claude inside customers' own data centers. It runs through AWS AI Factories and Amazon Bedrock. AWS installs and runs the hardware. The customer brings space and power. AWS Nitro v7 stops AWS and model providers from seeing customer data. Akbank in Türkiye, and Forlex and Petrobras in Brazil, are looking to adopt it. Claude Managed Agents for Amazon Bedrock also launched, in preview. A day earlier, OpenAI said its models are coming to AI Factories too. Could Gulf data rules now bring frontier AI on-premises?
```
