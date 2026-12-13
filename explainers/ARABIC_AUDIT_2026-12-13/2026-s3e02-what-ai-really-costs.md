# 2026-s3e02-what-ai-really-costs: Arabic by-ear audit

**Verdict: needs a pass.** The fleet analogy carries the episode well. Most must-fixes are one recurring calque: «لحد YEAR» for "by YEAR", which the founder banned. There is also one «البنا» (heard as "with us"), «رخصة» used where it can be heard as a driving licence or as "cheap", and a few numbers that do not say what they count.

"Current" quotes the exact words that change (a substring of the line). "Line" is the line number in `script.md`.

| # | where (opening words, line) | current (exact Arabic) | proposed (exact Arabic) | why | severity |
|---|---|---|---|---|---|
| 1 | «أهلاً فيكم بـ«أسبوع الذكاء الاصطناعي»» (L11) | معكم وسام كيشك. | معكم وسام كِشِّك. | The founder fixed the spelling «كِشِّك». The pronunciation pin only matches «كشّك», so «كيشك» goes to the voice untested. | must |
| 2 | «سعر المعرض عادةً هو رخصة» (L25) | سعر المعرض عادةً هو رخصة لكل مستخدم. | سعر المعرض عادةً هو رخصة استخدام لكل شخص. | Inside a car-fleet analogy, a bare «رخصة» is heard as a driving licence. A seat licence must be clear to a manager. | should |
| 3 | «وأوبن إيه آي{OpenAI}، الشركة اللي بتعمل» (L48) | أعلنت عن رخص بريميوم{Premium} | أعلنت عن رخص استخدام بريميوم{Premium} | «رخص» next to "Premium" can be heard as «رُخص» (cheapness), which says the opposite. | should |
| 4 | «وبالنسبة إلنا بالخليج، هاي أسعار القائمة» (L83) | هاي أسعار القائمة الأمريكية. | هاي الأسعار الرسمية بأمريكا. | "List price" is a calque. «أسعار القائمة الأمريكية» is heard as "the prices of the American list". | should |
| 5 | «وأوبن إيه آي بتخلّي الشركات اللي بتوصل» (L96) | اللي بتوصل لحد الاستخدام | اللي بتخلّص حصّة الاستخدام تبعها | «لحد» is heard as "until", so "reach until the usage" does not parse. | should |
| 6 | «إيه دبليو إس{AWS}، الكلاود تبع أمازون» (L120) | ولعيلة وحدة من سيرفرات الـGPU | ولنوع واحد من سيرفرات الـGPU | "Family of servers" is a calque. A «عيلة» of servers sounds odd. | should |
| 7 | «وتلاتة وستين بالمية، [Pause] كان عندهم» (L192) | على شكل رصيد. | على شكل رصيد عند المزوّدين. | A bare «رصيد» is heard as phone credit or a bank balance. Nothing says these are vendor credits that expire. | should |
| 8 | «وآي دي سي قالت بتشرين الأول 2026» (L194) | إنه هالرصيد مدّته بتخلص لحد أول 2027. | إنه مدّة هالرصيد بتخلص مع بداية 2027. | "By early 2027" given as «لحد» (until), so the line reads "its term ends until early 2027". | must |
| 9 | «قالت إنه المؤسسات رح تترك ستين بالمية» (L210) | [Pause] لحد آخر 2026. | [Pause] خلال 2026. | "Through 2026" given as «لحد», heard as "will keep abandoning until the end of 2026". | should |
| 10 | «ضعف الربط طلع بالمرتبة الأولى» (L233) | ضعف الربط طلع بالمرتبة الأولى، مناصفة مع شكوى تانية، بين أكتر الإشيا اللي بتزعجهم من مزوّدين الذكاء الاصطناعي: أربعة وتلاتين بالمية. | ضعف الربط كان من أكتر شغلتين بتزعجهم من مزوّدين الذكاء الاصطناعي: أربعة وتلاتين بالمية اشتكوا منه. | Too dense, and the trailing 34% does not say what it counts. | should |
| 11 | «اتنين وتلاتين بالمية قالوا إنهم قرّروا» (L240) | إنهم قرّروا ما يشتروا منتج برمجي واحد على الأقل. | إنهم تراجعوا عن شرا منتج برمجي واحد على الأقل. | «قرّروا ما يشتروا منتج … واحد» is heard as "decided not to buy a single product". Then «على الأقل» no longer parses. | should |
| 12 | «وغارتنر بتتوقّع إنه لحد 2029» (L294) | وغارتنر بتتوقّع إنه لحد 2029، | وغارتنر بتتوقّع إنه سنة 2029، | "By 2029" given as «لحد» (until). The founder banned this. | must |
| 13 | «بس خمسة وتلاتين بالمية من قدرات» (L338) | يعني جزء كبير من البنا بيصير بأماكن تانية بالشركة. | يعني جزء كبير من تطويرها بيصير بأماكن تانية بالشركة. | «البنا» is heard as «بنا» ("with us"). This is on the founder's list of words heard two ways. | must |
| 14 | «سنة 2024، غارتنر توقّعت إشي» (L399) | قالت إنه لآخر 2025، | قالت إنه قبل آخر 2025، | "By the end of 2025" given as «لـ…» (until). | must |
| 15 | «أكتر من أربعين بالمية من مشاريع الوكلاء» (L409) | [Pause] لحد آخر 2027. | [Pause] قبل آخر 2027. | "By the end of 2027" given as «لحد» (until). | must |
| 16 | «بس خمسطعش بالمية رجعلهم» (L448) | بس خمسطعش بالمية رجعلهم | بس خمسطعش بالمية من الشركات رجعلهم | The line follows a bare «وآي دي سي طلّعت إنه», so 15% of what is never said. | should |
| 17 | «وبتتوقّع يوصل لأربعطعش فاصلة ستة مليار» (L487) | [Pause] لحد 2028. | [Pause] سنة 2028. | "By 2028" given as «لحد» (until). | must |
| 18 | «وبي دبليو سي بتقول كمان إنه الرؤساء» (L493) | وهاد جبل الجليد مرة تانية. | وهاد الجزء اللي تحت خط المي مرة تانية. | The spoken script never says "iceberg"; only "below the waterline" (L199, L520). "Again" points at nothing the listener heard. | should |

Counts: must 7, should 11.
