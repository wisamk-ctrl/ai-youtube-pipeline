# Voice-first pack · 2026-12-18-brk-anthropic-revenue-12x-ar

1 chunks · about 0.8 min of speech, 0 s of face · ≈ 2 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-18-brk-anthropic-revenue-12x-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 586 chars)

```
إيرادات شركة أنثروبيك بالربع التالت زادت اتناعش ضعف، ووصلت لسبعتاش مليار دولار، حسب موقع ذا موتلي فول. بس المقال بيقول إنّه نموّها من ربع للربع اللي بعده تباطأ بشكل كبير. وشركة سبيس إكس، اللي اشترت شركة إكس إيه آي، إيراداتها من الذكاء الاصطناعي زادت تمنمية وتلاتين بالمية، ووصلت لسبعة فاصلة ستة وخمسين مليار دولار. هلّأ الذكاء الاصطناعي صار أكتر من نص إيرادات سبيس إكس بالربع. والشركتين من بين أكبر عشر شركات مدرجة بالبورصة بالعالم، حسب المقال. ونتائج أنثروبيك للربع الرابع متوقّعة بكانون التاني أو شباط. طيب، بعد هالخبر، أنثروبيك ولا إكس إيه آي: على أي وحدة فيهم رح يبني فريقك بالخليج؟
```
