# Voice-first pack · 2027-01-02-brk-anthropic-ai-speed-limit-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2027-01-02-brk-anthropic-ai-speed-limit-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 465 chars)

```
Anthropic, worth nearly $2 trillion, wants an AI speed limit. CEO Dario Amodei backs a law putting security before new AI. For you, new AI tools could arrive more slowly. A similar California plan would limit computer power for building new AI. Running AI tools people already use wouldn't count. So companies with more customers could build more. Critics say such rules can end up protecting the giants. Security or speed: which would your Gulf company pick first?
```
