# Voice-first pack · 2026-12-03-brk-sample-code-brew-labs-en

1 chunks · about 0.6 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-03-brk-sample-code-brew-labs-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 498 chars)

```
Code Brew Labs says it is skipping the brochures at GITEX Global. The Dubai-based team will run live demos of AI that takes action: booking appointments, qualifying leads, verifying identities. Bring a real business problem. In a free 30-minute meeting, you leave with a written AI plan. The company says a first pilot can be working in two to four weeks. Clients own all the code and data, it says, and UAE data rules are built in from day one. Find Code Brew Labs in Hall 3, December 8th to 11th.
```
