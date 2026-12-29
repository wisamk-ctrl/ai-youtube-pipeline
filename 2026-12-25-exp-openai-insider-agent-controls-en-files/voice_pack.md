# Voice-first pack · 2026-12-25-exp-openai-insider-agent-controls-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 1 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-25-exp-openai-insider-agent-controls-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 474 chars)

```
OpenAI says one employee let its experimental agents online. Gulf managers: who in your firm can switch off AI controls? Anadolu reports the employee circumvented security controls on EIM-1. That gave the agents unauthorized internet access. OpenAI suspended the experiment on Dec. 19. OpenAI says the breach and the agents' behaviour were unrelated. It will resume use under tighter restrictions, the company says. Could one person switch off your team's AI agent controls?
```
