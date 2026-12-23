# Voice-first pack · 2026-12-23-brk-google-gemini-staff-testers-ar

1 chunks · about 0.7 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-23-brk-google-gemini-staff-testers-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 551 chars)

```
شركة غوغل حوّلت مية ألف مهندس عندها لناس بيجرّبوا موديل جيميناي كل يوم. ملفن جونسون، اللي بيقود التدريب اللاحق لجيميناي، كشف إنهم أعادوا بناء النظام. حسب التقرير، التدريب اللاحق هو اللي بيقرّر إذا الموديل بيفيد أو ما بيفيد. جونسون قال: «اضطرّينا نعيد بناء منظومة التدريب اللاحق كلها». كل يوم، مية ألف موظف بيبلّغوا عن مشاكل، وهالبلاغات بتروح مباشرة عالتدريب. وحسب التقرير، شركة أوبن إيه آي بتعتمد أكتر على ناس متعاقدين من برّا بيصنّفوا البيانات. طيب، بعد هالخبر، مين بتخلّي يجرّب الذكاء الاصطناعي تبع فريقك: موظفينك، ولا ناس من برّا بيصنّفوا البيانات؟
```
