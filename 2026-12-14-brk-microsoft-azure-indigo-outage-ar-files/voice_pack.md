# Voice-first pack · 2026-12-14-brk-microsoft-azure-indigo-outage-ar

1 chunks · about 0.8 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-14-brk-microsoft-azure-indigo-outage-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 578 chars)

```
انقطاع بخدمة أزور تبعت مايكروسوفت وقّف أكتر من ميتين وخمسين رحلة لشركة الطيران إنديغو. أكبر شركة طيران بالهند لغت أكتر من ميتين وخمسين رحلة يوم الاتنين. مايكروسوفت بتقول إنّه خدمة التخزين بأزور وقفت عن الشغل بأكتر من منطقة كلاود يوم الأحد. وأول تقييم إلها بيشير لتغيير بالسوفتوير أو بالإعدادات. ومايكروسوفت حكت لقناة سي إن بي سي إنّه ما كان هجوم إلكتروني. ووزارة الطيران بالهند بتراقب الوضع ليل نهار. وهلّأ إنديغو بتقول إنّه أنظمتها رجعت تشتغل، وبتعرض ترجّع المصاري أو تعمل حجز جديد ببلاش. طيب، بعد هالخبر، لو شركتك بدها تشغّل أنظمتها الحساسة، بتختار مزوّد كلاود واحد ولا اتنين؟
```
