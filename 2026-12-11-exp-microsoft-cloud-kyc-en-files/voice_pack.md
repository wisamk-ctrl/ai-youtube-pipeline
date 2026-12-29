# Voice-first pack · 2026-12-11-exp-microsoft-cloud-kyc-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 1 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-11-exp-microsoft-cloud-kyc-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 454 chars)

```
Microsoft wants cloud compute checked like a bank account. Tom's Hardware reports it wants banking-style Know Your Customer checks for compute. In plain words: know who rents the power behind AI. Microsoft also wants governments able to halt frontier AI releases. Its president urges mandatory safety testing for advanced models, Khaleej Times reports. The company says AI will not save itself. Should Gulf cloud providers vet who rents their AI compute?
```
