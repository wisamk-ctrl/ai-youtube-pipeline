# Voice-first pack · 2026-12-10-brk-ai-lab-security-gaps-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-10-brk-ai-lab-security-gaps-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 512 chars)

```
OpenAI and Anthropic models sit in vulnerable offices, officials warn. Officials told Axios the Bay Area buildings are loosely secured. Google is among the labs exposed to hacking and espionage. Assessments put both labs' models at or below Rand Security Level 3. That level is considered inadequate against nation-state attackers. Anthropic's August risk report called nation-state threats out of scope. Both labs pledge post-quantum encryption by mid-2027. Would your company trust an AI lab with its data now?
```
