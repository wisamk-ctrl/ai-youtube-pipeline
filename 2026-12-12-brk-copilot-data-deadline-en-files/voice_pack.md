# Voice-first pack · 2026-12-12-brk-copilot-data-deadline-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-12-brk-copilot-data-deadline-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 484 chars)

```
Microsoft: inactive Copilot users must sign in by December 31. Miss it, and old chats and data may not migrate, Bangkok Post reports. Microsoft is merging consumer Copilot with Microsoft 365 Copilot. Chats, image generation, Word, Excel and Outlook move into one app. It mainly hits personal accounts, including ones linked to Google or Apple. Copilot Studio customers face a December 23 deadline too, Computerworld reports. Would your business put all its AI work in one Copilot app?
```
