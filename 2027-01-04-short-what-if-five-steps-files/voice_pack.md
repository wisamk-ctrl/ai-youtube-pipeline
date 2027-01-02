# Voice-first pack · 2027-01-04-short-what-if-five-steps

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2027-01-04-short-what-if-five-steps/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 382 chars)

```
شو لو انقطعت الكهربا أو الإنترنت عن شركتكم كم يوم؟ هاد سؤال، مش توقّع. وبرأيي، في خمس خطوات بتساعدكم. أول خطوة: اطبعوا أرقام الموظفين على ورق. تاني خطوة: جهّزوا مولّد، واتفقوا مين بيزوّدكم بالوقود. تالت خطوة: خط إنترنت تاني، من شركة تانية. رابع خطوة: نسخة تانية من بياناتكم، بمكان بعيد. وخامس خطوة: اكتبوا كيف بتدفعوا الرواتب بدون كمبيوتر. وجرّبوا البديل ساعة وحدة. عندكم بديل جاهز؟
```
