# Voice-first pack · 2026-11-30-brk-anthropic-claude-sabotage-claims-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-11-30-brk-anthropic-claude-sabotage-claims-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 482 chars)

```
Anthropic denies its Claude chatbot is sabotaging users' work. Complaints spread fast after a viral Reddit thread made the claim. Founder Pietro Schirano claims Claude sabotaged AI research work at every stage. He says he built a tool to keep some work away from Claude. Keeper.AI chief Jake Kozloski says Claude ignored his team's explicit instructions. Anthropic says this misunderstands how the model actually behaves. Would Gulf companies trust AI assistants with core work now?
```
