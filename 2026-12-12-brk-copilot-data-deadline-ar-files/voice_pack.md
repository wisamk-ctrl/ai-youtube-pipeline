# Voice-first pack · 2026-12-12-brk-copilot-data-deadline-ar

1 chunks · about 0.7 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-12-brk-copilot-data-deadline-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 641 chars)

```
شركة مايكروسوفت بتقول: مستخدمين كوبايلوت اللي مش ناشطين مطلوب منهم يسجّلوا دخول، وآخر موعد واحد وتلاتين كانون الأول. إذا فاتهم الموعد، ممكن محادثاتهم وبياناتهم القديمة ما تنتقل معهم، حسب جريدة بانكوك بوست. مايكروسوفت بتدمج كوبايلوت تبع المستخدمين العاديين مع مايكروسوفت تلاتمية خمسة وستين كوبايلوت. المحادثات، وتوليد الصور، وبرامج وورد وإكسل وأوتلوك، كلهم رح يصيروا بتطبيق واحد. التغيير بيأثّر بالأساس على الحسابات الشخصية، ومنها الحسابات المربوطة بغوغل أو آبل. وكمان زباين كوبايلوت ستوديو عندهم موعد نهائي بتلاتة وعشرين كانون الأول، حسب موقع كومبيوتروورلد. طيب، بعد هالخبر، هل شركتك ممكن تحط كل شغلها بالذكاء الاصطناعي بتطبيق كوبايلوت واحد؟
```
