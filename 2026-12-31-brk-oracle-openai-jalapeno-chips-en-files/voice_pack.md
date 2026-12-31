# Voice-first pack · 2026-12-31-brk-oracle-openai-jalapeno-chips-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-31-brk-oracle-openai-jalapeno-chips-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 513 chars)

```
Oracle is borrowing up to $16 billion for OpenAI's chips. The Information reports Broadcom is the lender, at 5.5% interest. Gulf viewers, here's the target: Nvidia's gross margins, usually more than 70%. OpenAI designed Jalapeño with Broadcom, mainly to run AI models. The Information's reporter estimates success could cut OpenAI's compute costs 50%. OpenAI says it matches Nvidia's Blackwell on some internal tests. Performance at scale is still unclear. Nvidia or custom chips: which would your company choose?
```
