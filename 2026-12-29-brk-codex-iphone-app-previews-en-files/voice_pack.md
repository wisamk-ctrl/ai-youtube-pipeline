# Voice-first pack · 2026-12-29-brk-codex-iphone-app-previews-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `25dd1b60a483415185d86ecc1465a8ff`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-29-brk-codex-iphone-app-previews-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 450 chars)

```
OpenAI's Codex now previews iPhone apps without a Mac. Users describe an app in ChatGPT and test it live. It reaches ChatGPT Plus, Pro and Business users with Codex Cloud access. In OpenAI's demo, Codex adds a flip button to a game. Users can ask Codex to move that button. Previews run in a browser, supporting part of Apple's SwiftUI. Installing on an iPhone still needs a Mac with Xcode. Phone or laptop: where would your Gulf team prototype apps?
```
