# Voice-first pack · 2027-01-02-brk-anthropic-ai-speed-limit-ar

1 chunks · about 0.4 min of speech, 0 s of face · ≈ 1 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2027-01-02-brk-anthropic-ai-speed-limit-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 362 chars)

```
شركة أنثروبيك، اللي قيمتها تقريبا تريليونين دولار، بدها حدّ لسرعة تطوير الذكاء الاصطناعي. رئيسها التنفيذي داريو أمودي مع قانون بيحطّ الحماية قبل أي ذكاء اصطناعي جديد. يعني إلك، أدوات الذكاء الاصطناعي الجديدة ممكن توصلك أبطأ. بس في منتقدين بيقولوا إنه هيك قوانين ممكن بالآخر تحمي الشركات العملاقة. طيب، بعد هالخبر، شو بتختار شركتك بالخليج أول: الحماية ولا السرعة؟
```
