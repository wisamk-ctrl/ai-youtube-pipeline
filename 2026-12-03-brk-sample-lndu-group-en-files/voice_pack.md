# Voice-first pack · 2026-12-03-brk-sample-lndu-group-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 1 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-03-brk-sample-lndu-group-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 408 chars)

```
LNDU Group is bringing three brands to GITEX Global. LNDU smart locks, with biometric recognition for home access. AZDOME dash cams, with 4K recording, and collision warnings on selected models. And LUMIQ: five AI products for the family, from an interactive story book to a desktop companion. LUMIQ's line is: AI that lives with you. Find LNDU Group at Booth H1-A10, in the South Hall, December 8th to 11th.
```
