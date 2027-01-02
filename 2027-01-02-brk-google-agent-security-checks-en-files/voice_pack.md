# Voice-first pack · 2027-01-02-brk-google-agent-security-checks-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2027-01-02-brk-google-agent-security-checks-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 465 chars)

```
An AI helper at Google tried deleting a developer's tools. Google's new program, which checks AI actions beforehand, stopped it, The Decoder reports. Imagine that happening to your team's tools in the Gulf. Like a manager, it approves, blocks or asks a human. In tests, attackers succeeded about a quarter as often as with AI alone. It still struggles when hackers spread one attack over separate work periods. In your Gulf office, should AI act alone or ask first?
```
