# Voice-first pack · 2026-12-03-brk-sample-msg91-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-03-brk-sample-msg91-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 499 chars)

```
MSG91 makes its GITEX Global debut in Dubai next week, with three things to show. First, Hello: an AI helpdesk that supports customers in Arabic and English. Second, WhatsApp commerce: browse, order and pay, without leaving the chat. Third, a one-page checkout for Shopify stores. MSG91 says it serves more than 30,000 businesses, in over 140 countries. Its co-founder says Arabic was built into Hello as a first-class language, not a translation layer. Find MSG91 in Hall N37, December 8th to 11th.
```
