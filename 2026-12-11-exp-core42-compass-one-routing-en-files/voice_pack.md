# Voice-first pack · 2026-12-11-exp-core42-compass-one-routing-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-11-exp-core42-compass-one-routing-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 473 chars)

```
Microsoft co-engineered a platform to keep sovereign AI rules intact. Can regulated firms use frontier models without moving data? Abu Dhabi's Core42, part of G42, calls it Compass One. It routes each AI request by policy, sovereignty, cost and latency. Requests outside sovereign rules are refused, with a reason. Its UAE catalogue includes Jais, K2 and Falcon. Core42 gives no pricing or launch date yet. In the Gulf, will policy routing be proven live or stay a preview?
```
