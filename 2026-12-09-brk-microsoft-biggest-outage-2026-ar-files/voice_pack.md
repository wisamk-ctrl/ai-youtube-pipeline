# Voice-first pack · 2026-12-09-brk-microsoft-biggest-outage-2026-ar

1 chunks · about 0.8 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-09-brk-microsoft-biggest-outage-2026-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 628 chars)

```
انقطاع مايكروسوفت بتشرين التاني كان أكبر انقطاع بـ2026. هيك بتقول أوكلا، الشركة اللي بتملك داون ديتيكتور. ووصل عدد البلاغات من المستخدمين لحوالي تلاتة فاصلة خمسة وتسعين مليون بلاغ بيوم واحد. الانقطاع أثّر على خدمات أوتلوك وتيمز، وكمان مايكروسوفت تلات مية خمسة وستين وكوبايلوت. والمشكلة ضلّت حوالي عشرين ساعة. المستشفيات والجهات الحكومية وخدمات الهجرة كمان حسّوا فيه، حسب التقرير. ويوتيوب إجا بالمركز التاني، بحوالي اتنين فاصلة سبعة وسبعين مليون بلاغ، بانقطاع صار بشباط. أوكلا بتقول إنّه الانقطاعات مش بالضرورة عم تزيد، بس حجمها عم يكبر. طيب، بعد هالخبر، شو رأيكم: هل المفروض الشركات بالخليج يكون عندها بديل احتياطي لأدوات الشغل؟
```
