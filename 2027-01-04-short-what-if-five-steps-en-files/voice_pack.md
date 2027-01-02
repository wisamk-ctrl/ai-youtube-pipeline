# Voice-first pack · 2027-01-04-short-what-if-five-steps-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2027-01-04-short-what-if-five-steps-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 455 chars)

```
What if your company lost electricity or internet for days? It's a question, not a prediction. In my opinion, five steps help. One: print your staff's phone numbers on paper. Two: have a generator, and agree who'll supply the fuel. Three: get a second internet line, from another provider. Four: keep a second copy of your data, far away. Five: write down how you'd pay salaries without computers. Then test the backup for one hour. Is your company ready?
```
