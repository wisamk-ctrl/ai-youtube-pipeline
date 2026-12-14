# Voice-first pack · 2026-12-14-brk-meta-whatsapp-instagram-outage-ar

1 chunks · about 0.7 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-14-brk-meta-whatsapp-instagram-outage-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 507 chars)

```
صار انقطاع عند شركة ميتا: واتساب وإنستغرام وقفوا عند آلاف المستخدمين. وحسب جريدة جيروزاليم بوست، فيسبوك كمان تأثّر. وبالإمارات، كتير مستخدمين ما قدروا يبعتوا صور، حسب جريدة ذا ناشونال. ومستخدمين على موقع ريديت من عمان والبحرين وقطر والكويت حكوا عن مشاكل شبيهة. وفي ناس قالوا إنّه واتساب للأعمال وقف بالإمارات. ميتا قالت إنّه السبب مشكلة تقنية، وإنّه الخدمات رجعت. وهاد الانقطاع إجا بعد انقطاعات شبيهة عند ميتا بشهر حزيران وشهر تموز. طيب، بعد هالخبر، هل شركتك بتعتمد على واتساب عشان توصل لزباينها؟ آه ولا لأ؟
```
