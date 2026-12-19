# Voice-first pack · 2026-12-19-brk-anthropic-blocks-ai-research-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-19-brk-anthropic-blocks-ai-research-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 514 chars)

```
Anthropic will block pretraining research in its next Opus model. Co-founder Sam McCandlish announced it Friday, expecting it to be unpopular. He says financial models or fraud prevention tools should not be blocked. But he admits the blocks may flag some work by mistake. His reason: research could find compute multipliers, doing the same work with fewer chips. Critics on social media accuse Anthropic of anti-competitive behavior, TechCrunch reports. Would your team keep building on Claude after these blocks?
```
