# Voice-first pack · 2026-12-10-brk-g42-uae-us-ai-campus-ar

1 chunks · about 0.6 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-10-brk-g42-uae-us-ai-campus-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 475 chars)

```
شركة جي فورتي تو حقّقت إنجاز كبير بمشروع المجمّع الإماراتي الأمريكي للذكاء الاصطناعي. وشركة خزنة داتا سنترز خلّصت أول ميتين ميغاواط من قدرة الحوسبة هناك. وهلّأ في مبنيين من مباني الداتا سنتر، دخلوا مرحلة التجهيز قبل التشغيل. وموقع تريد أرابيا بيوصف هالخطوة بإنها إنجاز كبير بأعمال الإنشاء لجي فورتي تو. يعني ميتين ميغاواط من قدرة الحوسبة المخصّصة للذكاء الاصطناعي صارت جاهزة، وقرّبت تشتغل. طيب، بعد هالخبر، شو رأيكم: الخليج رح يصير من أهم مراكز قدرة الحوسبة للذكاء الاصطناعي؟
```
