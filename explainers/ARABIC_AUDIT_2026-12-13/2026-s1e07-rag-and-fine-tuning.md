# 2026-s1e07-rag-and-fine-tuning: Arabic clarity-by-ear audit

**Verdict:** a few fixes. 1 must and 12 should. This is the clearest of the three scripts. The main issues are unmarked «نص» (read as "text") and two lines where the meaning slips.

Source: `reviewed/2026-s1e07-rag-and-fine-tuning/script.md`, checked against `-en`. No factual drift from the English found. The Arabic introduces OWASP at its first mention (step four) instead of later, which is fine.

| # | where (opening words) | current (exact Arabic) | proposed (exact Arabic) | why | severity |
|---|---|---|---|---|---|
| 1 | وحتى لو كل إشي ساع… | يعني "ضايع بالنص". | يعني "ضايع بالنُص". | Unmarked «نص» is read as "text" (style guide), which is fatal for "lost in the middle". The next line has the same problem: «ولما كان بالنص» should be «ولما كان بالنُص». | should |
| 2 | تخيّلوا سوبرماركت… | والإمبيدينغ بيعطي كل فقرة عنوان، ممرّ ورفّ، حسب معناها. وقاعدة بيانات المتّجهات هي اللي بتحفظ هالعناوين. | والإمبيدينغ بيعطي كل فقرة مكان، ممرّ ورفّ، حسب معناها. وقاعدة بيانات المتّجهات هي اللي بتحفظ هالأماكن. | «عنوان» next to «فقرة» is heard as "heading/title", not "address". | should |
| 3 | إذا قارنّاها بالتدريب الكامل… | صارت التلت. | صارت تلت اللي كانت. | «صارت التلت» (became "the third") does not land as "a third of what it was". | should |
| 4 | الخطوة التانية: اجمعوا المصادر… | والنسخ القديمة بدها تطلع، | والنسخ القديمة بدها تنشال، | «تطلع» can mean go up, go out or appear. "Must come out" needs «تنشال». | should |
| 5 | الخطوة السابعة: قيسوا… | حطّ شات بوت فوق حوالي عشر آلاف مقال داخلي. | عمل شات بوت بيجاوب من حوالي عشر آلاف مقال داخلي. | «فوق» calques "put a chatbot over" literally ("on top of"). | should |
| 6 | أوبن إيه آي بتقول إنه البحث ممكن يجيب الكلام الغلط… | أو يجيب كلام ما إله علاقة، لدرجة إنه | أو يجيب كلام كتير ما إله علاقة، لدرجة إنه | «لدرجة إنه» needs the quantity the English has ("so much"). Without it, the line doesn't follow. | should |
| 7 | أو البحث بيزبط، حسب أوبن إيه آي… | والموديل بيضل يغلط بالكلام الصح. | والموديل بيضل يغلط، مع إنه الكلام اللي انجاب صح. | This is heard as "keeps making mistakes in the correct words". The point (right text retrieved, wrong use) is lost. | must |
| 8 | والقطع ممكن تضيّع سياقها… | "زادت تلاتة بالمية عن الربع اللي قبل" … ولا أيّ ربع. | "زادت تلاتة بالمية عن ربع السنة اللي قبل" … ولا أيّ ربع سنة. | In Ammani, «الربع» alone also means "the guys". "Quarter" needs «ربع السنة». | should |
| 9 | وقدّيش حجم هالتدريب؟… | غلف نيوز{Gulf News} نشرت | جريدة غلف نيوز{Gulf News} نشرت | Says what the name is. | should |
| 10 | وهيئة كهرباء ومياه دبي، ديوا… | بالنص الأول من 2024. | بالنُص الأول من 2024. | Unmarked, it is heard as "in the first text of 2024". | should |
| 11 | والعربي إله تحدّي خاص فيه… | والعربي حوالي نص بالمية بس من بيانات الإنترنت. | والعربي حوالي نُص بالمية بس من بيانات الإنترنت. | Same «نص» misreading, here on a key number. | should |
| 12 | بفتخر لما أشوف بنوك… | بيشغّلوا معرفتهم هم. | بيستفيدوا من معرفتهم هم. | «بيشغّلوا معرفتهم» calques "putting knowledge to work". | should |
| 13 | أولاً: الراغ بيخلّي الموديل يدوّر… | هو الامتحان والكتاب مفتوح. | هو الامتحان والكتاب معك. | As written it is heard as "it is the exam, and the book is open", two separate statements. Using «معك» matches the image set up earlier («تفوت عالامتحان والكتاب معك»). | should |
