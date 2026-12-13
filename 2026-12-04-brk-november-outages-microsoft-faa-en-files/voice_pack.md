# Voice-first pack · 2026-12-04-brk-november-outages-microsoft-faa-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-04-brk-november-outages-microsoft-faa-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 507 chars)

```
Microsoft's Outlook, Teams and Copilot went down for days. The FAA grounded nearly 3,500 flights over a communications equipment failure. The Observer reports an estimated 633,000 travelers were displaced. Microsoft blames a bug that rerouted connections and overloaded servers. Chase, Apple and United Airlines also suffered outages between Nov. 12 and 17. Many online blame AI, though reported causes point to bugs and equipment failures. Would Gulf businesses still trust one provider for email and chat?
```
