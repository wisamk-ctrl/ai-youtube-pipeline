# Voice-first pack · 2026-12-15-brk-ai-encryption-weaknesses-ar

1 chunks · about 0.7 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-15-brk-ai-encryption-weaknesses-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 596 chars)

```
شركتين أنثروبيك وأوبن إيه آي استخدموا الذكاء الاصطناعي عشان يلاقوا نقاط ضعف بالتشفير. الشركتين استخدموا موديلات لسّا ما نزلت، عالرياضيات اللي بتحمي بيانات الإنترنت. الشركتين بيقولوا إنّه التشفير المستخدم هلّأ ما انكسر. الخوف هون: إنّه المهاجمين يسرقوا البيانات المشفّرة هلّأ، عشان يفكّوا تشفيرها بعدين. أنثروبيك بلّغت الحكومة الأمريكية باللي لقته، وقيّدت الوصول إله. والشركتين بينتقلوا للتشفير ما بعد الكمّي، يعني اللي بيصمد قدّام الكمبيوترات الكمّية، أبكر من ما كان مخطّط. ومتوقّعين يخلّصوا بالنص الأول من 2027. طيب، بعد هالخبر، هل مؤسستك هون بالخليج رح تنتقل هي كمان للتشفير ما بعد الكمّي بدري؟
```
