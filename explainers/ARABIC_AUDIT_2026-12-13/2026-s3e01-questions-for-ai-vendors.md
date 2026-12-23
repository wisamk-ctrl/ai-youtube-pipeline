# 2026-s3e01-questions-for-ai-vendors: Arabic by-ear audit

**Verdict: needs a pass.** The script is mostly clear and faithful. It has one added sentence that is not in the English, one business term heard as a different word («رخص»), the presenter's name spelled outside the founder's spelling, and about a dozen lines where a referent is missing or a word can be heard two ways.

"Current" quotes the exact words that change (a substring of the line). "Line" is the line number in `script.md`.

| # | where (opening words, line) | current (exact Arabic) | proposed (exact Arabic) | why | severity |
|---|---|---|---|---|---|
| 1 | «ولحد آخر 2026، صفحة المساعدة» (L4) | ولحد آخر 2026، صفحة المساعدة تبع أوبن إيه آي{OpenAI} نفسها بتقول هيك. | وصفحة المساعدة تبع أوبن إيه آي{OpenAI} نفسها، بآخر 2026، بتقول هيك. | "As of late 2026" heard as «لحد» = "until the end of 2026", which sounds like a deadline. The founder's rule bans «لحد» for this. | should |
| 2 | «أهلاً فيكم بـ«أسبوع الذكاء الاصطناعي»» (L11) | معكم وسام كيشك. | معكم وسام كِشِّك. | The founder fixed the spelling «كِشِّك» (style guide §4, 2026-12-06). The pronunciation pin only matches «كشّك», so «كيشك» goes to the voice untested. | must |
| 3 | «طيب، شو اللي بينحسب نظام» (L61) | وهي منظمة سياسات بين الحكومات | وهي منظمة دولية بتجمع حكومات | Word-for-word calque of "intergovernmental policy organisation". It is hard to parse when heard once. | should |
| 4 | «ولحد آخر 2026، [Pause] المنظمة بتعدّ» (L79) | ولحد آخر 2026، [Pause] المنظمة بتعدّ سبعة وأربعين دولة ملتزمة فيها | وبآخر 2026، [Pause] المنظمة بتعدّ سبعة وأربعين جهة ملتزمة فيها | The English says 47 "adherents", not countries; the OECD's list includes the EU. «لحد» also reads as "until". | should |
| 5 | «ودبي إلها طبقة خاصة فيها» (L115) | ودبي إلها طبقة خاصة فيها. | ودبي إلها قواعد إضافية خاصة فيها. | "Adds its own layer" is a calque. «طبقة» does not say rules. | should |
| 6 | «تخيّلوا سيارة مستأجرة لشركتكم» (L203) | بس وين بتنصان؟ | بس وين بيعملولها صيانة؟ | «بتنصان» is a rare passive and hard to catch at speed. The listener can lose the analogy's key question. | should |
| 7 | «ولحد آخر 2026، بتحطّ الإمارات» (L216) | ولحد آخر 2026، بتحطّ الإمارات للاتنين | وبآخر 2026، بتحطّ الإمارات للاتنين | "As of" given as «لحد» (until). The founder's rule bans this. | should |
| 8 | «وفي حدّ واحد: مع توطين» (L218) | وفي حدّ واحد: مع توطين تشغيل الموديل بالإمارات، صفحة أوبن إيه آي بتقول إنه وكلاء مساحة العمل الأذكياء مش متوفّرين. | بس في استثناء واحد: مع توطين تشغيل الموديل بالإمارات، صفحة أوبن إيه آي بتقول إنه الوكلاء الأذكياء تبع مساحة العمل مش متوفّرين. | «حدّ» is heard as «حدا» (someone). «مساحة العمل الأذكياء» sounds like "smart workspace". | should |
| 9 | «لما بتنسأل الصفحة إذا توطين» (L224) | بيخلّي كل المعالجة جوّا المنطقة، الجواب: "لأ." | بيخلّي كل المعالجة جوّا البلد، الصفحة بتجاوب: "لأ." | In a Gulf show «المنطقة» is heard as "the Middle East", but here the region is the UAE. Line 2 already says «برّا البلد». | should |
| 10 | «وبعدين في نوعين» (L281) | وبعدين في نوعين. | وبعدين، تقرير سوك تو إله نوعين. | Missing referent: two types of what? | should |
| 11 | «يعني النوع بيفرق، والفترة» (L287) | يعني النوع بيفرق، والفترة اللي بيغطّيها كمان بتفرق. ومين فينا بيقرأ هالتفاصيل لآخرها؟ | يعني النوع بيفرق، والفترة اللي بيغطّيها كمان بتفرق. | This adds a sentence and a judgement that are not in the English. The rule is a translation, never a rewrite. | must |
| 12 | «والمعهد بيقول كمان إنه بيدرس» (L299) | عن مزوّد واحد بيقدّم هالخدمات | عن شركة امتثال وحدة بتقدّم هالخدمات | In this episode «مزوّد» always means the AI vendor. The English means a compliance vendor, so the listener hears an allegation against an AI vendor. | should |
| 13 | «إس جي إس{SGS}، شركة شهادات» (L309) | بتقول إنها عطت أول شهادة آيزو اتنين وأربعين ألف وواحد إلها بالسعودية | بتقول إنها عطت أول شهادة آيزو اتنين وأربعين ألف وواحد من عندها بالسعودية | «إلها» is easily missed, so the claim is heard as "the first such certificate in Saudi Arabia". The English says SGS's first. | should |
| 14 | «ما بيصير لحدا يعرض نظام تجارياً» (L343) | متطلبات التدقيق والشهادات تبع المفوّض. | متطلبات التدقيق والشهادات تبع مفوّض حماية البيانات بالمركز. | Which commissioner? The bare «المفوّض» has no referent. | should |
| 15 | «وبيقول كمان إنه المفروض ما تستخدم» (L418) | وبيقول كمان إنه المفروض ما تستخدم موديلات ذكاء اصطناعي ما إلها سيطرة عليها. | وبيقول كمان إنه المؤسسات المفروض ما تستخدم موديلات ذكاء اصطناعي ما إلها هي سيطرة عليها. | No subject. «ما إلها سيطرة عليها» is heard as "models that have no control", not "that the firm cannot control". | should |
| 16 | «العرض التجريبي بيورجي أحسن يوم» (L491) | وهالسؤالين عن اليوم التاني. | وهالسؤالين عن اللي بيصير بعد ما يشتغل النظام. | "Day two" is a calque. «اليوم التاني» is heard as "the next day". | should |
| 17 | «المزوّد بيقدر يورجيكم قدّامكم» (L495) | المزوّد بيقدر يورجيكم قدّامكم، كيف النظام بينوقف؟ | هل المزوّد بيقدر يورجيكم، قدّامكم، كيف النظام بينوقف؟ | Heard as a statement ("the vendor can show you"). A question needs to open as a full question. | should |
| 18 | «السؤال التامن: كيف بنطلع؟» (L516) | السؤال التامن: كيف بنطلع؟ | السؤال التامن: كيف بنطلع منكم إذا بدنا؟ | «كيف بنطلع» alone means "how do we go out". It needs "leave the vendor". | should |
| 19 | «المذكّرة الأمريكية بتعدّ حمايات» (L521) | ورخص واضحة | وتراخيص استخدام واضحة | «رخص» next to "pricing transparency" is heard as «رُخص» (cheapness). A manager must hear "licences" clearly. | must |
| 20 | «ولحد آخر 2026، أوبن إيه آي بتقول» (L560) | ولحد آخر 2026، أوبن إيه آي بتقول | وبآخر 2026، أوبن إيه آي بتقول | "As of" given as «لحد» (until), so the no-extra-cost claim sounds as if it ends at year end. | should |
| 21 | «الإرشادات البريطانية بتقول: "وزّعوا» (L568) | الإرشادات البريطانية بتقول: "وزّعوا المخاطر عالأطراف الأقدر تديرها." | الإرشادات البريطانية بتقول إنه المخاطر بتنوزّع عالأطراف الأقدر تديرها. | By ear the quote marks vanish, so «وزّعوا» sounds like the show telling the audience what to do. | should |
| 22 | «وهاد كان "طالما" العملاء» (L581) | الحواجز وفلاتر المحتوى تبعها | ضوابط الحماية وفلاتر المحتوى تبعها | "Guardrails" given as «الحواجز» (barriers or checkpoints) is a calque. | should |

Counts: must 3, should 19.
