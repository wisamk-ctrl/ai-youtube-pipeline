# Voice-first pack · 2026-12-31-brk-oracle-openai-jalapeno-chips-ar

1 chunks · about 0.9 min of speech, 0 s of face · ≈ 3 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-12-31-brk-oracle-openai-jalapeno-chips-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 713 chars)

```
شركة أوراكل عم تتديّن مبلغ بيوصل لستّعشر مليار دولار، عشان تشتري شرايح أوبن إيه آي. واللي بيديّنها هي شركة برودكوم، بفايدة خمسة ونص بالمية، حسب موقع ذي إنفورميشن. لكل اللي بيتابعونا من الخليج، هاد هو الهدف: هامش الربح الإجمالي عند إنفيديا، اللي بالعادة أكتر من سبعين بالمية. الشريحة اسمها هالابينيو، صمّمتها أوبن إيه آي مع برودكوم، وشغلها الأساسي تشغيل موديلات الذكاء الاصطناعي. وإذا نجحت الشريحة، ممكن تنزّل تكلفة الحوسبة على أوبن إيه آي خمسين بالمية، حسب تقدير مراسل ذي إنفورميشن. أوبن إيه آي بتقول إنه أداء شريحتها بمستوى شريحة بلاكويل من إنفيديا، ببعض اختباراتها الداخلية. بس لسّا مش واضح كيف رح يكون أداءها لما تشتغل على نطاق واسع. طيب، بعد هالخبر، شو بتختار شركتك: شرايح إنفيديا، ولا شرايح مصمّمة حسب الطلب؟
```
