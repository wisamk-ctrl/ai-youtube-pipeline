# Voice-first pack · 2026-12-28-brk-gemini-encryption-safeguards-ar

1 chunks · about 0.7 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-28-brk-gemini-encryption-safeguards-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 600 chars)

```
شركة غوغل ديب مايند منعت موديل جيميناي من كسر التشفير. حسب وكالة رويترز، في ضوابط حماية بلّشت تنزل. هاي الضوابط على جيميناي كاربون وجيميناي نيون. هاد النوع من التشفير بيحمي المعاملات البنكية، والرسايل الخاصة، وتحديثات البرامج. والشركة بتقول إنه الذكاء الاصطناعي بيزيد خطر كسر التشفير بسرعة كبيرة. وسياسة الشركة رح تمنع بشكل صريح أي إشي بيضعف أمان التشفير. بس فرق الحماية بيقدروا يضلّوا يستخدموا جيميناي، عشان ينقلوا الكود لتشفير مصمّم يصمد قدّام الكمبيوترات الكمومية. وغوغل بتعترف إنه ممكن أحيانا توقّف طلبات مشروعة. طيب، بعد هالخبر، يا فرق الأمن بالخليج: هل فريقكم رح يثق بضوابط جيميناي على التشفير؟
```
