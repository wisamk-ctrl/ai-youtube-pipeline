# Voice-first pack · 2026-12-30-brk-anthropic-spacex-claude-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 1 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-30-brk-anthropic-spacex-claude-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 455 chars)

```
Anthropic has cut SpaceX engineers off Claude, a report says. For over a year, SpaceX used Anthropic's models on Grok, the Times reports. Gulf teams, note the rule: Anthropic bans training rival AI without permission. Some engineers reportedly used personal accounts to dodge an earlier block. SpaceX reportedly shut down projects involving hundreds of workers. Anthropic has yet to comment publicly. Would your company rely on one AI supplier: yes or no?
```
