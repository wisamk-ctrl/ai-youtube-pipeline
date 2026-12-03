# Voice-first pack · 2026-12-02-brk-google-gemini-4-live-translate-en

1 chunks · about 0.6 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-02-brk-google-gemini-4-live-translate-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 563 chars)

```
Google just announced Gemini 4 Live and Gemini 4 Live Translate. Gemini 4 Live starts speaking in 0.39 seconds, over three times faster. On the Tau Voice v2 test it scores 79.6 per cent, up from 65.1. Gemini 4 Live Translate covers more than 70 languages. It nearly halves the wait before translation starts, to under two seconds. Developers get more than 2,000 preset voices. Every audio stream carries an invisible SynthID watermark. It is rolling out in Google Translate, Meet and AI Studio now. Would Gemini 4 Live Translate change Arabic translation for you?
```
