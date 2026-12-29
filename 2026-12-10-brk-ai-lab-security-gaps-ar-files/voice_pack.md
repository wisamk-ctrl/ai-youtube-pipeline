# Voice-first pack · 2026-12-10-brk-ai-lab-security-gaps-ar

1 chunks · about 0.7 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-10-brk-ai-lab-security-gaps-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 572 chars)

```
مسؤولين بيحذّروا: موديلات الذكاء الاصطناعي تبعت أوبن إيه آي وأنثروبيك موجودة بمكاتب حمايتها ضعيفة. المسؤولين حكوا لأكسيوس إنّه المباني بمنطقة باي إيريا حمايتها ضعيفة. وجوجل كمان من المختبرات المعرّضة للاختراق والتجسس. والتقييمات بتحط موديلات الشركتين عند مستوى الأمان رقم تلاتة حسب مقياس راند، أو أقل منه. وهاد المستوى بيعتبروه مش كافي قدّام هجمات من دول. تقرير المخاطر تبع أنثروبيك بشهر آب اعتبر تهديدات الدول برّا نطاقه. والشركتين بيتعهّدوا يستعملوا تشفير مقاوم للحوسبة الكمومية قبل نص سنة 2027. طيب، بعد ما سمعت هالخبر، شركتك بتأمّن شركات الذكاء الاصطناعي على بياناتها؟
```
