# Voice-first pack · 2026-12-28-brk-megaspeed-nvidia-charges-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-28-brk-megaspeed-nvidia-charges-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 505 chars)

```
Singapore charges Megaspeed over $162 million in Nvidia servers. Prosecutors allege 576 servers with Nvidia chips were illegally transferred. The US is also investigating Megaspeed over alleged AI chip smuggling. Court documents seen by Reuters say the alleged conspiracy ran January to May 2024. Washington accuses partner firm Aperia of diverting chips to China. Singapore is the first country to bring charges against Megaspeed. Gulf teams buying AI servers: would you audit your supplier's chip trail?
```
