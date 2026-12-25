# Voice-first pack · 2026-12-25-exp-claude-code-data-retention-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-25-exp-claude-code-data-retention-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 500 chars)

```
Claude Code's new default Opus requires data retention, with one exception. The exception: organisations confirmed for zero data retention with that model. Release v2.1.354 made Claude Opus 5.6 the default Opus on most plans. To stay on Opus 5.5, the notes point to one environment setting. On Enterprise plans, Opus 5.6 starts switched off until an admin allows it. So a default change can change data retention too. Gulf managers: does your team check retention terms before accepting new defaults?
```
