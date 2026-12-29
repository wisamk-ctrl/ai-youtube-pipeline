# Voice-first pack · 2026-12-28-brk-gemini-encryption-safeguards-ar

1 chunks · about 0.8 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-28-brk-gemini-encryption-safeguards-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 620 chars)

```
غوغل ديب مايند صارت تمنع أي حدا يستخدم جيميناي عشان يكسر التشفير. المنع بلّش بموديلين، جيميناي كاربون وجيميناي نيون، حسب وكالة رويترز. وهاد التشفير هو اللي بيحمي معاملاتك البنكية، ورسايلك الخاصة، وتحديثات البرامج. وغوغل بتقول إنه خطر كسر التشفير بيكبر بسرعة، والسبب الذكاء الاصطناعي. ورح تكتبها بشكل واضح بسياسة الاستخدام: ممنوع تستخدم جيميناي عشان تكسر التشفير أو تخلّيه أضعف. بس فرق الحماية بتقدر تكمّل شغلها على جيميناي، وتنقل برامجها لتشفير جديد بيصمد قدّام الكمبيوترات الكمومية. وغوغل بتعترف إنه أحيانا ممكن ينرفض طلب سليم. طيب، بعد هالخبر، فريق الأمن بشركتكم بالخليج عنده ثقة بالحماية اللي حطّتها غوغل على جيميناي؟
```
