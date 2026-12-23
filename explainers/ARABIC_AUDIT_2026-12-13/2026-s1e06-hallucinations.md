# 2026-s1e06-hallucinations: Arabic clarity-by-ear audit

**Verdict:** a few fixes. 1 must and 20 should. The script is clear overall. Most fixes are missing referents and a few words that are heard two ways.

Source: `reviewed/2026-s1e06-hallucinations/script.md`, checked against `-en`. No factual drift from the English found.

| # | where (opening words) | current (exact Arabic) | proposed (exact Arabic) | why | severity |
|---|---|---|---|---|---|
| 1 | والفرق مهم عملياً… | إذا سألت شات بوت عن التاريخ، | إذا سألت شات بوت عن إشي بالتاريخ، | «التاريخ» is first heard as "the date", but the English means history. | should |
| 2 | أوبن إيه آي بتعطي مثال… | لواحد من كتّاب ورقة أوبن إيه آي نفسها | لواحد من كتّاب بحث نشرته أوبن إيه آي نفسها | «ورقة» alone is a sheet of paper. The paper has not been introduced yet. | should |
| 3 | (same line) | ولما انسأل عن عيد ميلاده، | ولما انسأل عن عيد ميلاد نفس الكاتب، | The subject of the sentence before is the chatbot, so «ميلاده» is heard as the chatbot's birthday. | should |
| 4 | ونيست بتضيف تحذيرين… | منطق مألّف، أو مراجع مألّفة | منطق مخترع، أو مراجع مخترعة | «مألّف/مؤلّف» is heard as "author" or "composed", not "made up". | should |
| 5 | وهاد بيوضّح غلطة منتشرة… | بيكتب الكلمات اللي احتمالها أكبر تيجي بعدها. | بيكتب الكلمات اللي احتمالها أكبر تيجي بعد اللي كتبه. | «بعدها» has no referent: after what? | should |
| 6 | وبعدين في لوحة العلامات… | وبعدين في لوحة العلامات. | وبعدين في طريقة التصحيح. | "Scoreboard" calqued as «لوحة العلامات» sounds like a signboard. The later line «والحل اللي بتقترحه الورقة بيرجع للوحة العلامات» should become «…بيرجع لطريقة التصحيح». | should |
| 7 | والورقة بتحكيها كمان بلغة تقنية… | وإذا الموديل ما قدر يفرز جملة صح، | وإذا الموديل ما قدر يحط جملة بالكومة الصح، | «يفرز جملة صح» can be heard as "sort a true sentence" rather than "sort a sentence correctly". | should |
| 8 | أوبن إيه آي بتورجي هالأثر… | الأحدث قالها بأكتر من نص المرات. | الموديل الأحدث قالها بأكتر من نُص المرات. | A bare «الأحدث» leaves "the newer what?". Unmarked «نص» can be read as "text" (style guide). | should |
| 9 | فهل بنقدر نوقّف الهلوسة كلياً؟… | هي مش حتمية، حسب كلامها، | الهلوسة مش حتمية، حسب كلامها، | Right after «جواب أوبن إيه آي», «هي» is heard as OpenAI. | should |
| 10 | طيب، قديش بتصير هالشغلة؟… | الجواب الأمين بيبلّش من المسطرة. | الجواب الأمين بيبلّش من المسطرة اللي انقاست فيها النسبة. | The "ruler" metaphor lands cold by ear without saying what it measures. | should |
| 11 | فيكتارا{Vectara}، شركة عندها لوحة ترتيب… | وفيه، نسب الموديلات كانت من واحد فاصلة تمانية بالمية | وفيه، نسب الهلوسة عند الموديلات كانت من واحد فاصلة تمانية بالمية | The percentage does not say what it counts: rates of what? | must |
| 12 | حزيران 2023، محكمة فدرالية بنيويورك… | يبلّغوا كل قاضي انذكر اسمه بالكذب إنه كاتب حكم مزيّف. | يبلّغوا كل قاضي انحطّ اسمه بالكذب على حكم مزيّف. | The clause is too dense to parse at speed. | should |
| 13 | شباط 2024، كندا… | إنه بيقدر يطالب بسعر تذكرة العزاء بعد ما يسافر | إنه بيقدر يطالب بالسعر المخفّض لحالات الوفاة بعد ما يسافر | «تذكرة العزاء» is heard as a ticket to a funeral, not a discounted bereavement fare. | should |
| 14 | إذا تطلّعتوا على كل هالقضايا… | وبعدين ناس وقّعوها، أو قدّموها، أو نشروها، | وبعدين ناس وقّعوا على اللي طلّعته، أو قدّموه، أو نشروه، | «ـها» points back to «الأداة», so it sounds like people signed the tool. | should |
| 15 | والتوثيق تبع أمازون بيعطي اختبار بسيط… | وعلامة النجاح بتنحط من صفر، [Pause] لصفر فاصلة تسعة وتسعين. | وعلامة النجاح بتقدر تحطّها بين صفر، [Pause] وصفر فاصلة تسعة وتسعين. | «بتنحط من … لـ» sounds like the mark was changed from 0 to 0.99, not a range. | should |
| 16 | إذا حطّيتها على صفر فاصلة سبعة… | والأجوبة اللي علامتها أقل من هيك | فالأجوبة اللي علامتها أقل من هيك | With «و» the "if…" clause never gets its "then", so the line does not land. | should |
| 17 | وأنثروبيك بتقول إنه ميزة الاستشهادات… | وزبون عندها، إنديكس{Endex}، | وشركة من زباينها، إنديكس{Endex}، | Says what the name is (a company). «زبون عندها» sounds like one person. | should |
| 18 | المصرف المركزي الإماراتي أصدر مذكّرة… | جوّا الحلقة: الإنسان | جوّا حلقة القرار: الإنسان | In a show whose «الحلقة» is the episode, the first «جوّا الحلقة» is heard as "in the episode". Anchor it once. Later mentions can stay. | should |
| 19 | ونفس المذكّرة بتروح أبعد… | وحسب خليج تايمز{Khaleej Times}، | وحسب جريدة خليج تايمز{Khaleej Times}، | Says what the name is. | should |
| 20 | تخيّلوا بنك بدبي، مثال من عندي… | بدّه يطلق واحد. | بدّه يشغّل مساعد زي هاد. | «يطلق واحد» sounds like "divorce/fire one". «واحد» has no clear referent after the aside. | should |
| 21 | ولاحظوا شو اللي بيتنازل عنه هالتصميم… | وهاي المقايضة من جدول سيمبل كيو إيه: | وهاد نفس اللي شفناه بجدول سيمبل كيو إيه: | «المقايضة» (barter) calques "trade-off" and is opaque by ear. | should |
