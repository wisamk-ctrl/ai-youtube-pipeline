# Voice-first pack · 2026-12-26-brk-iran-threatens-gulf-ai-ar

1 chunks · about 0.6 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-26-brk-iran-threatens-gulf-ai-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 513 chars)

```
الحرس الثوري الإيراني بيهدّد مواقع ذكاء اصطناعي أمريكية بالخليج. بيقولوا إنّه الاستثمارات الأمريكية بالذكاء الاصطناعي رح تتحوّل لرماد. هاد التهديد بيصير إذا رجعت الضربات الجوية الأمريكية على إيران. المتحدّث حسين محبّي رجع كرّر هالكلام بطهران. الرسالة ما سمّت ولا شركة ولا مبنى، حسب موقع أوتلوك إنديا. بشهر آذار، مسيّرات إيرانية ضربت داتا سنترات لشركة أمازون بالإمارات. أمازون بتقول إنّه بعض بيانات العملاء بالبحرين والإمارات ما بتنرجع. طيب، بعد هالخبر، شركتك بتخلّي بياناتها المهمة كتير بمنطقة كلاود وحدة بالخليج؟
```
