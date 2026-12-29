# Voice-first pack · 2026-12-02-brk-deepmind-cellgemma-open-model-en

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-02-brk-deepmind-cellgemma-open-model-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 478 chars)

```
Google DeepMind just released CellGemma, an open AI model. It predicts how human cells respond to drugs and gene edits. It has 4.5 billion effective parameters and runs on one GPU. Weights are free on Hugging Face under Apache 2.0. Its virtual screens covered 19,880 genes and 15,000 compounds. But the preprint shows not every ranked drug worked. Top-ranked drug NVP-BHG712 boosted CAR T killing of thyroid cancer cells. Would Gulf research teams trust an open model like this?
```
