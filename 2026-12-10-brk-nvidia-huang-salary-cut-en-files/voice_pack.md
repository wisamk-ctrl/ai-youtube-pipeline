# Voice-first pack · 2026-12-10-brk-nvidia-huang-salary-cut-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-10-brk-nvidia-huang-salary-cut-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 460 chars)

```
Nvidia has cut CEO Jensen Huang's salary to $1. His 2025 base pay was $1.5 million, SEC records show. Gulf News reports he forfeits $189 million in stock awards. No cash incentives either, through fiscal year 2028. He resigned November 12 after admitting an affair, The National reports. Trump and Vance lobbied Nvidia's board to bring him back. Lawmakers are questioning him over alleged export law breaches. Will Gulf firms keep trusting Nvidia for AI chips?
```
