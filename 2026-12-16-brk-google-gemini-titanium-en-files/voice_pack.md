# Voice-first pack · 2026-12-16-brk-google-gemini-titanium-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-16-brk-google-gemini-titanium-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 494 chars)

```
Google says Gemini Titanium helped find over 100 critical flaws. Raluca Ada Popa says five outside researchers did it in 48 hours. What could this mean for Gulf security teams? Google says Titanium finds vulnerabilities, tests exploits and writes patches. Popa says adversaries already use agents to chain exploits. Google limits direct access to a small group of vetted partners. Wells Fargo expects cyber AI spending to rise sixfold by 2031. Would your security team let AI write its patches?
```
