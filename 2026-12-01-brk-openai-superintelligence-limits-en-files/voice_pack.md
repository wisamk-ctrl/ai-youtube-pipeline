# Voice-first pack · 2026-12-01-brk-openai-superintelligence-limits-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-01-brk-openai-superintelligence-limits-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 545 chars)

```
OpenAI's Sam Altman wants limits on superintelligence. Altman, Greg Brockman and others posted the call on Monday. First principle: limit how smart superintelligence becomes compared with people. Second: show sufficient safeguards before models cross certain capability thresholds. Shared standards, they say, stop cautious firms falling behind. Anthropic CEO Dario Amodei said its next model slips at least 6 weeks. Amodei says it was proactive, not after any incident. Should Gulf AI developers adopt shared superintelligence safety standards?
```
