# Voice-first pack · 2027-01-01-exp-difc-ai-roles-explained-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2027-01-01-exp-difc-ai-roles-explained-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 496 chars)

```
In Dubai's DIFC, AI that assesses people will need certification. Think credit scoring or risk profiling. The rules call this inferential processing. Organisations must meet the certification requirements from 1 January 2028. The rules split responsibility between three roles. Providers design and train the system. Deployers put it into use. Operators run it. The rules also cover systems built by one party but run by another. Provider, deployer or operator: which role does your company hold?
```
