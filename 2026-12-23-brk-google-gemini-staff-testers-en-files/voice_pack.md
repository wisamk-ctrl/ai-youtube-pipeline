# Voice-first pack · 2026-12-23-brk-google-gemini-staff-testers-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 1 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-23-brk-google-gemini-staff-testers-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 455 chars)

```
Google turns 100,000 engineers into daily Gemini testers. Melvin Johnson, who leads Gemini post-training, revealed the rebuild. Post-training decides if a model is useful, the report says. "We had to rebuild the entire post-training stack," Johnson said. Every day, 100,000 employees flag issues that feed straight into training. OpenAI leans more on contracted labelers, the report says. Your own staff or outside labelers: who would test your team's AI?
```
