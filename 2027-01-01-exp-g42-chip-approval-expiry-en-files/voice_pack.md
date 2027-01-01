# Voice-first pack · 2027-01-01-exp-g42-chip-approval-expiry-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 1 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2027-01-01-exp-g42-chip-approval-expiry-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 418 chars)

```
G42's US chip approval could lapse on April 6, 2027. Expiry is automatic, unless the US export bureau BIS gives notice. The approval covers two UAE names: G42 and Core42. It lists them as approved end users for advanced computing items. FourWeekMBA's headline says G42 must become a US company or reapply. Semafor calls chips a key test for US-Gulf ties. Does your AI project have a backup compute supplier, yes or no?
```
