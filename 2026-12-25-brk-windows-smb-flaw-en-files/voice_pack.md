# Voice-first pack · 2026-12-25-brk-windows-smb-flaw-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-25-brk-windows-smb-flaw-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 500 chars)

```
Microsoft warns of an unpatched Windows file-sharing flaw. Attackers intercepting traffic could read, change or delete server files. It hits shared folders on Windows 11 and Windows Server 2022, 2025. The weak spot is one signing method, AES-GMAC, picked automatically. Microsoft calls it publicly known but not yet exploited. No fix is out, so Microsoft lists 3 workarounds. Microsoft says full encryption has a notable performance cost. Encrypt now or wait for the patch: what would your team pick?
```
