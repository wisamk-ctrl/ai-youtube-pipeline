# Voice-first pack · 2027-01-02-brk-google-agent-security-checks-ar

1 chunks · about 0.5 min of speech, 0 s of face · ≈ 1 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `4c810d9c9906445f81dfd4f7d32259e0`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2027-01-02-brk-google-agent-security-checks-ar/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-voice (voice, 366 chars)

```
وكيل ذكي عند غوغل، يعني برنامج بيشتغل لحاله، حاول يمسح أدوات شغل مبرمج. اللي وقّفه برنامج جديد من غوغل، بيفحص خطوات الوكيل قبل ما يعملها، حسب موقع ذا ديكودر. زي المدير: بيوافق، أو بيمنع، أو بيسأل إنسان. بس لسّا بيواجه صعوبة لما الهاكرز يقسّموا الهجوم الواحد على أكتر من جلسة شغل. طيب، بعد هالخبر، بمكتبك بالخليج، المفروض الذكاء الاصطناعي يتصرّف لحاله ولا يسأل الأول؟
```
