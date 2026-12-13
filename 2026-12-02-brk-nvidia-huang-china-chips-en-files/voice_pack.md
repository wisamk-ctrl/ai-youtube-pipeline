# Voice-first pack · 2026-12-02-brk-nvidia-huang-china-chips-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-02-brk-nvidia-huang-china-chips-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 485 chars)

```
NVIDIA's Jensen Huang reportedly admits chips were diverted to China. The Times of India says he said it in a closed-door congressional interview. That interview reportedly lasted nearly 12 hours. Representative Gregory Meeks says it marks a shift from earlier denials. Huang reportedly did not plead the Fifth, but often could not recall details. Congress now wants testimony from Trump administration officials and NVIDIA board members. Will this slow AI chip deliveries to the Gulf?
```
