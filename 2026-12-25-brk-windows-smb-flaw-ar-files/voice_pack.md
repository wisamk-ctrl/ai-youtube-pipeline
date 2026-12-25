# Voice-first pack · 2026-12-25-brk-windows-smb-flaw-ar

1 chunks · about 0.8 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-25-brk-windows-smb-flaw-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 615 chars)

```
شركة مايكروسوفت بتحذّر من ثغرة بمشاركة الملفات بويندوز، ولسّا ما إلها تحديث يصلّحها. المهاجمين اللي بيعترضوا حركة الاتصال ممكن يقرأوا ملفات السيرفر، أو يغيّروها، أو يمسحوها. الثغرة بتأثّر على المجلدات المشتركة بويندوز إحداشر، وبويندوز سيرفر 2022 و2025. نقطة الضعف بطريقة توقيع وحدة اسمها إيه إي إس جي ماك، والنظام بيختارها لحاله. مايكروسوفت بتقول إنّ الثغرة معروفة للعامة، وبتقول كمان إنها لسّا ما انستغلّت. ما في تحديث يصلّحها لهلّأ، فمايكروسوفت عطت تلات حلول مؤقتة. ومايكروسوفت بتقول إنّ التشفير الكامل إله أثر واضح على الأداء. طيب، بعد هالخبر، لو فريقكم قدّامه خيارين، يشفّر هلّأ ولا يستنّى التحديث، شو رح يختار؟
```
