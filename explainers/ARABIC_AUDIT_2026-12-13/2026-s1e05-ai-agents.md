# 2026-s1e05-ai-agents: Arabic clarity-by-ear audit

**Verdict:** a few fixes. 3 must and 25 should. Most are 1-3 word fixes. The three must-fix lines are the opening number with no unit, «محكومين» and the bare «تم».

Source: `reviewed/2026-s1e05-ai-agents/script.md`, checked against `-en`. No factual drift from the English found. «كيشك» is not flagged: `config/pronunciation.yaml` maps it to Kishshek.

| # | where (opening words) | current (exact Arabic) | proposed (exact Arabic) | why | severity |
|---|---|---|---|---|---|
| 1 | الشات بوت بيجاوب. الوكيل الذكي بيتصرّف… | خلّص بالكامل حوالي وحدة من كل خمسة بس | خلّص بالكامل حوالي مهمة وحدة من كل خمسة بس | The hook's number does not say what it counts ("one of five what?"). This is the founder's "17" complaint. | must |
| 2 | وبعدين بتيجي الدورة… | "عادةً هي بس موديلات لغوية بتستخدم أدوات، حسب ردّ البيئة، بدورة" | "عادةً هي بس موديلات لغوية بتستخدم أدوات، حسب النتيجة اللي بترجعلها، بدورة بتتكرّر" | «ردّ البيئة» calques "environmental feedback" and is heard as nature or the environment. «بدورة» alone can mean "in a course". | should |
| 3 | وهاد الفرق عملياً… | شو رأيكم، بتعطوه هالحرية؟ | طيب، إنتو بتعطوا الوكيل هالحرية؟ | This is the «شو رأيكم» question pattern the founder disliked. The pronoun «ـه» has no clear referent at the end of a long paragraph. | should |
| 4 | وأنثروبيك بتضيف تحذير… | ومحطات بيوقف فيها الوكيل لحتى يرجع لإنسان | ونقاط بيوقف عندها الوكيل ويستنّى إنسان | «محطات» is the calque the founder banned. «يرجع لإنسان» is vague (go back to a person?). | should |
| 5 | إذا في غلط، الدورة بتلفّ مرة تانية… | وهاد هو "ردّ البيئة" اللي بتحكي عنه أنثروبيك. | وهاد هو "النتيجة اللي بترجع" اللي بتحكي عنها أنثروبيك. | Keeps the term matching the fix in #2. | should |
| 6 | لاحظوا شو اللي بيضل يعمله الإنسان… | والوكيل بيعمل الكبس اللي بالنص. | والوكيل بيعمل الكبسات اللي بيناتهم. | «بالنص» is heard as "in the text" (style guide's نص warning). The singular «الكبس» is odd. | should |
| 7 | البشر خلّصوا أكتر من اتنين وسبعين بالمية… | أكتر من اتناعش بشوي. | أكتر من اتناعش بالمية بشوي. | Bare number with no unit, right after a percentage. | should |
| 8 | ولقوا كمان إنه جي بي تي فايف بوينت فايف… | بيوقف عند حوالي تلطعش بالمية | نتيجته بتعلق عند حوالي تلطعش بالمية | "Plateaus" rendered as «بيوقف» sounds like the model stops working at 13%. | should |
| 9 | وفي مقياس تاني من ميتر… | بيخلّصها الوكيل بحوالي نص المرات. | بيخلّصها الوكيل بحوالي نُص المرات. | Unmarked «نص» can be read as "text" (style guide). The same applies to «بنص المرات» in the line «وفي قراءة غلط منتشرة…», which becomes «بنُص المرات». | should |
| 10 | بآذار 2025، ميتر لقت… | ميتر حطّت الأفق تبع موديل واحد، لعمل قهوة بمطبخ حقيقي، على حوالي دقيقتين بس | ميتر قدّرت الأفق تبع موديل واحد، لعمل قهوة بمطبخ حقيقي، بحوالي دقيقتين بس | «حطّت … على» calques "put … at" and does not read as an estimate. | should |
| 11 | وميتر بتقول كمان إنه تقديراتها… | كان فيها هامش خطأ قدّ الضعف، بكل اتجاه. | كان فيها هامش خطأ، يعني الرقم الحقيقي ممكن يكون نُصّه أو ضعفه. | "Factor of two in each direction" calqued word for word is not followable by ear. | should |
| 12 | (same line) وبمهام الكمبيوتر اللي بتعتمد عالشاشة… | الأفق أقل بأربعين مرة، [Pause] لمية مرة. | الأفق أقل، [Pause] بين أربعين ومية مرة. | The pause splits the range, so the listener hears "40 times lower" and then a stray «لمية مرة». | should |
| 13 | وفي نتيجة كمان بتهمّ… | الحكّام الآليين | المصحّحين الآليين | «الحكّام» is first heard as "rulers", in an episode full of governments. | should |
| 14 | فكّروا بميرا، وهي بتقدّم مستندات السكان… | ينتبه فيه لهالفجوة. | ينتبه فيه لضعف الوكلاء بالشغل الطويل. | "This gap" has no referent by ear. The paragraph before it is about weakness on long, on-screen work. | should |
| 15 | وأواسب بتضيف إنه هالأوامر… | وقديش الحقن بيكون مؤذي | وقديش حقن الأوامر بيكون مؤذي | «الحقن» alone is heard as a medical injection. | should |
| 16 | ونيست{NIST}، جهة المعايير… | "آخر شكل لمشكلة قديمة كتير بأمن الكمبيوتر" | "أحدث شكل لمشكلة قديمة كتير بأمن الكمبيوتر" | «آخر» is heard as "final", but the English says "latest". | should |
| 17 | بكانون التاني 2025، نيست فحصت… | وهاد مش ترتيب. | وهاد مش مقارنة مين أحسن. | «ترتيب» can mean tidiness or arrangement. The point is that this is not a ranking. | should |
| 18 | وبعدين نيست حلّلت مسابقة عامة… | يعني الموديل الأذكى مش تلقائياً الأأمن. | يعني الموديل الأذكى مش تلقائياً الأكتر أمان. | «الأأمن» (double hamza) is a stumble for the voice and the ear. | should |
| 19 | وجزء التكلفة جاي من الدورة نفسها… | بيضحّوا بالتكلفة ووقت الانتظار مقابل نتايج أحسن. | بيصرفوا مصاري ووقت انتظار أكتر مقابل نتايج أحسن. | "Trade X for Y" calqued as «بيضحّوا بالتكلفة» can be heard as giving up cost, which is the opposite. | should |
| 20 | بس نظرة غارتنر إلها وجهين… | وبـ2024، حطّت هالنسبة على صفر. | وبـ2024، كانت هالنسبة حسب غارتنر صفر. | «حطّت … على صفر» calques "put it at zero" and sounds like "set it to zero". | should |
| 21 | ومن البنوك هون، بنك الإمارات دبي الوطني… | ومن البنوك هون، بنك الإمارات دبي الوطني{Emirates NBD} | ومن البنوك بالمنطقة، بنك الإمارات دبي الوطني{Emirates NBD}، بنك إماراتي، | «هون» to an Ammani listener means Jordan. The English says what the name is ("a UAE bank"). | should |
| 22 | (same line) | "مش إنك تنادي موديل لغوي كبير" | "مش إنك تشغّل موديل لغوي كبير" | «تنادي» calques "calling" a model, as if summoning it by voice. | should |
| 23 | (same line) | "بينخلقوا وهمّ محكومين" | "بينخلقوا والضوابط مبنية فيهم" | «محكومين» is heard as "sentenced/convicted", so it sounds like "born convicted". | must |
| 24 | ومجلس الوزراء بيقول إنه التطبيق على مراحل… | وخليج تايمز{Khaleej Times} بتقول … نقلته ذا ناشونال{The National} | وجريدة خليج تايمز{Khaleej Times} بتقول … نقلته جريدة ذا ناشونال{The National} | The listener needs to know what the names are (rule: «شركة…»، «موقع…»). | should |
| 25 | أبوظبي بتقول إنه خدمة تم أوتو جوف… | وبتقول إنه رضا الزباين عن تم طلع | وبتقول إنه رضا الزباين عن خدمة تمّ طلع | A bare «تم» (no shadda, no braces) matches no pronunciation key and is read as the verb "was done", which breaks the sentence. | must |
| 26 | (same line) | لأربعة وتسعين ونص. | لأربعة وتسعين ونُص بالمية. | The second number has no unit, and unmarked «نص» can be misread. | should |
| 27 | وهيئة الطرق بدبي بتقول إنه مساعدها، محبوب… | مساعدها، محبوب، بيقدر | مساعدها اللي اسمه محبوب، بيقدر | «محبوب» is heard as the adjective "beloved", not a name. | should |
| 28 | عشان هيك، المشاريع اللي بثق فيها أكتر… | والكبار منها معلّمين | والخطوات الكبيرة منها معلّمة | «الكبار» is heard as "the elders/seniors". The referent (steps) is lost. | should |
