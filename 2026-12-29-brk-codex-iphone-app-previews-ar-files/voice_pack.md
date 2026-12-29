# Voice-first pack · 2026-12-29-brk-codex-iphone-app-previews-ar

1 chunks · about 0.8 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-29-brk-codex-iphone-app-previews-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 586 chars)

```
شركة أوبن إيه آي عندها أداة اسمها كوديكس. هلّأ صارت تعرض معاينة لتطبيقات الآيفون بدون جهاز ماك. المستخدم بيوصف التطبيق اللي بدّه إياه بتشات جي بي تي، وبيجرّبه مباشرة. الميزة واصلة لمشتركين تشات جي بي تي بلس وبرو وبيزنس، اللي عندهم وصول لكوديكس كلاود. بالعرض التجريبي تبع أوبن إيه آي، كوديكس بيضيف زر فليب للعبة. والمستخدم بيقدر يطلب من كوديكس ينقل هاد الزر. المعاينة بتشتغل بالمتصفّح، وبتدعم جزء من سويفت يو آي تبع شركة آبل. بس عشان تنزّل التطبيق على الآيفون، لسّا بدّك جهاز ماك عليه إكس كود. طيب، بعد هالخبر، وين فريقك بالخليج رح يعمل النماذج الأولى للتطبيقات: عالموبايل ولا عاللابتوب؟
```
