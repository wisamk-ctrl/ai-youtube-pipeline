# Voice-first pack · 2026-11-29-brk-openai-php-flaws-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-11-29-brk-openai-php-flaws-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 436 chars)

```
OpenAI says its AI helped find two critical PHP flaws. PHP is estimated to power nearly 70% of the internet. The flaws are rated 9.2 out of 10 for danger. Experts say attackers could use them to take over servers. PHP released fixes Wednesday; US agency CISA urges immediate patching. CISA says it has not seen the flaws exploited yet. OpenAI calls it a new phase for AI-found bugs. Would your company let AI hunt for its security bugs?
```
