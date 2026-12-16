# Voice-first pack · 2026-12-16-brk-copilot-80m-weekly-users-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-16-brk-copilot-80m-weekly-users-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 481 chars)

```
Microsoft's Copilot doubles to 80 million weekly commercial users. Bloomberg says executive Jacob Andreou told staff on Tuesday. The count blends paid and free users. Microsoft moved 170 million consumer users into one Copilot system. In June, Microsoft said Copilot had more than 30 million paid users. Its office tools have more than 450 million corporate users. Andreou says retention and answer quality improved. In the Gulf, Copilot or ChatGPT: which does your team use daily?
```
