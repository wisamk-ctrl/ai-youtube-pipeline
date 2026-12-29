# Voice-first pack · 2026-12-22-brk-xbox-live-sign-in-outage-ar

1 chunks · about 0.9 min of speech, 0 s of face · ≈ 3 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-22-brk-xbox-live-sign-in-outage-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 641 chars)

```
شركة مايكروسوفت أكّدت إنه في انقطاع كبير بتسجيل الدخول على إكس بوكس لايف، قبل عيد الميلاد. حسب موقع توم'ز غايد، عدد البلاغات عن مشاكل على موقع داون ديتيكتور تعدّى تلات آلاف وخمسمية بلاغ. مايكروسوفت بتقول إنه الميزات اللي بدها تسجيل دخول، زي أغلب الألعاب والتطبيقات، ما رح تشتغل. وحسب مجلة مينز جورنال، أجهزة إكس بوكس كتير طلّعت بالغلط رسالة إنه ما في إنترنت. المستخدمين اشتكوا إنهم ما قدروا يلعبوا ألعاب هي ملكهم، بدون إنترنت. الساعة تمانية وخمسة وخمسين الصبح، كانت مايكروسوفت قايلة إنها قرّبت تحلّ المشكلة. ولسّا ما حكت شو السبب. طيب، بعد هالخبر، يا فرق الشغل بالخليج: هل شركتكم رح تخلّي عندها بديل بيشتغل بدون إنترنت، إذا وقف تسجيل الدخول؟
```
