# 2026-s2e01-arabic-ai-models — clarity-by-ear audit

**Verdict: a few fixes.** 6 must, 11 should. Most lines are clear. The real problems are words that are heard two ways («بنت/بنته» heard as "daughter", «البنا», «بيقدم»), one line that drifts from the English (K2 Think "strongest in maths"), and a few numbers or referents left for the listener to guess.

| # | where | current | proposed | why | severity |
|---|---|---|---|---|---|
| 1 | أهلاً فيكم بـ«أسبوع… (l.13) | معكم وسام كيشك. | معكم وسام كِشِّك. | The style guide and pronunciation_eleven spell the name «كِشِّك». «كيشك» matches no pin, so the voice says a long "ee". | must |
| 2 | في ناس مفكرين… (l.32) | رح يلقط العربي عالطريق، لحاله. | رح يلقط العربي لحاله، وهو بيتعلّم غيره. | «عالطريق» copies "along the way" word for word and sounds like "on the road". | should |
| 3 | تي آي آي، معهد الابتكار… (l.45) | بيقول إنها بتستخدم أكتر إشي بالكتابة | بيقول إنها بتنستخدم أكتر إشي بالكتابة | «بتستخدم» is active ("she uses"). The English means MSA "is used". | should |
| 4 | والصندوق بيوسع أقل. (l.91) | والصندوق بيوسع أقل. | وصندوق الكاشير بيوسع أقل. | "The box" was never mentioned. The listener cannot tell it is the cashier's till from the analogy. | must |
| 5 | دراسة وحدة نزّلت… (l.98) | دراسة وحدة نزّلت التوكنات بالكلمة تمنطعش بالمية | دراسة وحدة نزّلت عدد التوكنات لكل كلمة تمنطعش بالمية | Says what the 18% counts: tokens per word, not "the tokens in the word". | should |
| 6 | وإنسبشن بنت جيس… (l.133) | وإنسبشن بنت جيس مع إم بي زد يو إيه آي | وإنسبشن طوّرت جيس مع إم بي زد يو إيه آي | «بنت» right after a name is heard as "daughter of" ("Inception, daughter of Jais"). | should |
| 7 | وتدرّب على كوندور جالاكسي… (l.137) | سوبر كمبيوتر بنته جي فورتي تو وسيريبراس | سوبر كمبيوتر عملته جي فورتي تو وسيريبراس | «بنته» is heard as "his daughter", which breaks the sentence. | must |
| 8 | وبنفس البطاقة، كوين… (l.188) | بيجيب حوالي تلاتة وستين. | بيجيب حوالي تلاتة وستين بالمية. | The score has no unit, after 71 was given "بالمية". Same fix at l.190: «حوالي واحد وستين.» → «حوالي واحد وستين بالمية.» | should |
| 9 | الصنّاع فحصوا النسخة العربية… (l.211) | متوسّط علامات العربي كان ستة وخمسين فاصلة أربعة. [Pause] وطلع لتسعة وسبعين فاصلة ستة. | متوسّط علامات العربي قبل التعديل كان ستة وخمسين فاصلة أربعة. [Pause] وبعده طلع لتسعة وسبعين فاصلة ستة. | "Was 56.4… rose to 79.6" never says before or after what. The English "rose from… to" ties it to the adaptation. | should |
| 10 | موديل السبع مليار بيوضّح… (l.283) | موديل السبع مليار بيوضّح الترتيب. | موديل السبع مليار بيوضّح شو تعلّم أول، وشو بعدين. | In this episode «الترتيب» means "the leaderboard ranking". Here it means "the order of training", which is misleading. | should |
| 11 | البنا من الصفر… (l.354) | البنا من الصفر بيعطي الباني تحكّم كامل بكل إشي تعلّمه الموديل. | لما تبني من الصفر، بيكون عندك تحكّم كامل بكل إشي تعلّمه الموديل. | The founder banned «بنا» (heard as "with us"). «الباني» is also stiff. | must |
| 12 | ولحدّ أول كانون الأول 2026… (l.394) | ولحدّ أول كانون الأول 2026، موقع فنار نفسه بيقول | وبأول كانون الأول 2026، موقع فنار نفسه بيقول | «لحدّ» means "until", which suggests the site stopped saying it. The English is "as of". | should |
| 13 | موديل التفكير بيشتغل… (l.399) | وورقة كي تو ثينك بتقول إنه أقوى إشي بالرياضيات. | وورقة كي تو ثينك بتقول إنه نقطة قوته الأكبر هي الرياضيات. | Heard as "the strongest thing in maths", i.e. the best maths model. The English says maths is its strongest area. Factual drift. | must |
| 14 | وصنّاعه بيقولوا إنه أكبر نسخة… (l.425) | على اختبارات الحروف اللاتينية. | على اختبارات العربي المكتوب بحروف لاتينية. | "Tests of Latin letters" sounds like an alphabet test. The tests are Arabizi (Arabic in Latin script). | should |
| 15 | وبأيلول 2024، سدايا ومجمع… (l.441) | سدايا ومجمع الملك سلمان العالمي للغة العربية | سدايا ومَجْمَع الملك سلمان العالمي للغة العربية | This is the academy (majma'), not the «مُجَمَّع» campus pinned in pronunciation_eleven. Mark it, or add a pin, so the voice does not say "mujamma'". | should |
| 16 | اسألوا الصنّاع… (l.451) | اسألوا الصنّاع، وكذا واحد فيهم رقم واحد. | اسألوا الصنّاع، وكذا واحد فيهم رح يقلّكم إنه رقم واحد. | Heard once, "several of them are number one" sounds like a contradiction. The irony is that each one claims it. | should |
| 17 | والتواريخ كمان مهمة… (l.462) | لأنه الترتيب بيقدم بسرعة. | لأنه الترتيب بيصير قديم بسرعة. | Without vowels «بيقدم» can be heard as «بيقدّم» ("advances" or "presents"), which is the opposite meaning. | must |
