# Voice-first pack · 2026-12-18-brk-anthropic-revenue-12x-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-18-brk-anthropic-revenue-12x-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 484 chars)

```
Anthropic's third-quarter revenue rose 12x to $17 billion, The Motley Fool reports. But the article says its quarter-on-quarter growth slowed significantly. SpaceX, which bought xAI, saw AI revenue rise 830% to $7.56 billion. AI now makes up more than half of SpaceX's quarterly revenue. Both rank among the world's 10 largest listed companies, the article says. Anthropic's fourth-quarter results are due in January or February. Anthropic or xAI: which would your Gulf team build on?
```
