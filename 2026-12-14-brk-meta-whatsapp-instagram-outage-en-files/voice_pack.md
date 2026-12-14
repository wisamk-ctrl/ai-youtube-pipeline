# Voice-first pack · 2026-12-14-brk-meta-whatsapp-instagram-outage-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-14-brk-meta-whatsapp-instagram-outage-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 485 chars)

```
Meta's WhatsApp and Instagram went down for thousands of users. The Jerusalem Post reports Facebook was hit too. In the UAE, many users could not share images, The National reports. Reddit users in Oman, Bahrain, Qatar and Kuwait reported similar issues. Some said WhatsApp Business stopped working in the UAE. Meta blamed a technical issue and says services are back. It follows similar Meta outages in June and July. Does your business rely on WhatsApp to reach customers: yes or no?
```
