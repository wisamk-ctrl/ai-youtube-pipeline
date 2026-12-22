# Voice-first pack · 2026-12-22-brk-us-ai-chip-curbs-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-22-brk-us-ai-chip-curbs-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 487 chars)

```
US Congress passes AI chip curbs after the Nvidia scandal. The House voted 331-0, a day after the Senate passed it unanimously. Saudi Gazette reports it controls countries making equipment with American AI chips. Firms must also track semiconductors to stop smuggling to restricted nations. It follows Nvidia CEO Jensen Huang revealing an affair with a suspected Chinese spy. Whether Donald Trump will sign it remains unclear. Would your team still build on American AI chips: yes or no?
```
