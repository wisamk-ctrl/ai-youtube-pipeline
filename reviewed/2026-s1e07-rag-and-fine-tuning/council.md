# Council (ar)

Advisory: the presenter decides what changes. Nothing here edits the script.

## Council verdict

## Where the Council Agrees

**The cost promise in the hook is broken.** Every advisor and every outside review flagged this, and they are right. The opening says *"وبآخر الحلقة رح تعرفوا قدّيش بيكلّف كل واحد"*. The cost section gives no amount. It offers *"الراغ أوفر من إعادة التدريب"*, billing mechanics (*"بينحسب حسب حجم كلام التدريب"*, *"حسب عدد التوكنات اللي داخلة"*), and *"وولا طريق ببلاش"*. That is a useful explanation of what drives cost. It is not "how much." Viewers who stayed for a number will feel misled.

**The regional section reads as a roll call.** *"أرامكو · ديوا · تمّ · كابيتيك · فنار"* arrives as five quick stories. Each has a different kind of outcome: model size, satisfaction score, cases resolved, build time, usage. Most are not tied back to the RAG-versus-fine-tuning choice the episode is built on. DEWA's *"رضا الزباين وصل خمسة وتسعين بالمية"* and TAMM's *"مليون وأربعمية ألف حالة"* are reported outcomes. The script does not say what architecture produced them.

**The decision rule comes too late.** The clearest takeaway in the episode is *"المشكلة نقص معرفة… هاي شغلة الراغ. المشكلة سلو

<details><summary>The Contrarian: response G</summary>

**Contrarian review: logic and flow**

1. **The hook promises something the script never delivers.** "وبآخر الحلقة رح تعرفوا قدّيش بيكلّف كل واحد". The cost section only says "الراغ أوفر من إعادة التدريب" and "بينحسب حسب حجم كلام التدريب". No viewer learns "how much". The payoff is qualitative, so the opening hook breaks its promise.

2. **A logic gap in the model description.** "واللي تعلّمه بيضل محفوظ جوّا الموديل" is followed by the claim that RAG's Wikipedia index "زبطت". Then comes "وجوّا الموديل، ولا إشي تغيّر". A viewer who missed one line will not know whether RAG fixes the model's knowledge or bypasses it.

3. **A contradiction in the argument.** The script says fine-tuning is "أشطر بتعليم العادات". The hook framed the choice as "RAG vs fine-tuning" for answering the leave question. Then the OpenAI example ("سبعة وتمانين… نزل لتلاتة وتمانين") shows RAG making things worse. That undercuts the "use RAG for knowledge" rule just before it is restated.

4. **Pacing.** The script is 25+ minutes of spoken text. The Dubai bank walkthrough (seven steps) repeats the earlier sections on hybrid search, permissions and fine-tuning. Then "أين يقع الخلل" returns to failures already half-covered. A viewer loses the thread.

5. **The regional section is a list, not a lens.** Aramco, DEWA, TAMM, Capitec and Fanar come in rapid succession with no transition. Aramco trained a model, which is not the RAG-vs-fine-tuning choice the episode frames, and the script does not say so. DEWA's "رضا الزباين وصل خمسة وتسعين بالمية" has no stated link to RAG, so the claim does not follow from the point being made.

6. **Credibility risk.** "بآخر 2026" for OpenAI statements, and "بتسكّر منصّة التدريب الإضافي" with no date, sound shaky. Also "الإمبيدينغ… ولا رقم فيهم يعني إشي" is fine, but "وهاي مشكلة التحديث… محلولة" overclaims.

7. **Weak ending.** "تلات شغلات" repeats earlier points. The third point, "أغلب الفشل جاي من شو بينجاب، ومين بيقدر يشوفه", has no support in the script, which never says "most".

</details>

<details><summary>The First Principles Thinker: response F</summary>

**First-principles read: the episode answers a different question than the one it opens with.**

The hook promises a decision: "وبآخر الحلقة رح تعرفوا قدّيش بيكلّف كل واحد، وإيمتى بتختاروا هاد أو هاد." The decision-maker's real question is "which should we do, and what will it cost?" But the script never gives a cost comparison. It gives only qualitative claims ("الراغ أوفر من إعادة التدريب", "ولا طريق ببلاش"). The "how much" promise is broken, and the viewer notices at the close.

**Order and emphasis.** About two-thirds of the runtime explains RAG mechanics: chunks, embeddings, the 1,536/3,072 dimensions, the supermarket analogy, hybrid search. Fine-tuning gets a fraction. For a Gulf executive, the dimension counts are noise. The decision rule ("المشكلة نقص معرفة... المشكلة سلوك") arrives late, under "أيّ طريقة، بكم، ومن يرى", when it should anchor the episode.

**Flow problems:**
- The "Lost in the Middle" paper is introduced as a clean win for retrieval, but the script's own later example (87 falling to 83 after adding RAG) undercuts the "RAG is the answer" framing. That nuance sits in a distant section.
- The "وهون بتنحلّ غلطة كتير منتشرة" correction appears before the viewer has been told the misconception exists.
- The Dubai bank walk-through partly repeats earlier sections, and "الخطوة السابعة" detours into a Turkish bank. The regional lens gets split between that detour and the final section, which becomes a rapid list of Aramco, DEWA, TAMM, Capitec and Fanar, with little connecting logic between them.
- The Aramco item matters most: it is the one fine-tuning example, yet it is not framed as the answer to "when do I choose training?"

**Closing.** "وين هالأنظمة بتفشل" arrives after the regional section has been introduced, so the viewer gets risks, then celebration, then an opinion. The host's question about permissions is the strongest idea in the episode, but it is buried as an afterthought.

**Fix:** Lead with the decision rule, deliver or drop the cost promise, cut the embedding detail, and let permissions be the through-line from start to finish.

</details>

<details><summary>The Expansionist: response H</summary>

**The Expansionist: the upside left on the table**

**1. The hook promises a payoff the ending never delivers.** The opening says "وبآخر الحلقة رح تعرفوا قدّيش بيكلّف كل واحد". The cost section never gives a figure. It says "الراغ أوفر من إعادة التدريب" and "وولا طريق ببلاش". A viewer who stayed for the price gets none and may not share. Reframe the hook around what the script does deliver: the permissions question, "مين بيقرّر شو بيشوف كل موظف؟" That is the strongest idea in the script and it is buried near the end.

**2. The best regional moment is underused.** The RAKBANK line, "قوانين سيادة البيانات 'يمكن كانت منعتنا نستفيد من الذكاء الاصطناعي أصلاً'", is a decision-maker's fear in a CEO's own words. Today it sits in the middle of the privacy section. Moving it up to frame the whole RAG-versus-fine-tuning choice as a sovereignty question would make the episode distinctly Gulf, not generic.

**3. The Aramco/DEWA/TAMM/Capitec run is a list.** The on-screen text "أرامكو · ديوا · تمّ · كابيتيك · فنار" is five logos in a row. The real contrast is Aramco choosing training and the others choosing retrieval. Say that out loud as the regional lens, so the viewer takes away a pattern instead of a roll call.

**4. Fanar is the shareable gem.** "أربعمية مليون… والعربي حوالي نص بالمية بس" explains why Arabic RAG is different, and it comes late. Pair it with the AbjadNLP result and make "Arabic needs its own retrieval testing" a clear mid-episode turn.

**5. The Dubai bank walkthrough is the natural clip.** It is clearly labeled "مثال مش حقيقي", but the seven steps are long. Trim it so "الصلاحيات هي الأصعب" lands harder, then close on the comment prompt about who decides access.

</details>

<details><summary>The Outsider: response C</summary>

**Where I got lost, in order:**

1. **The hook promises something the script never delivers.** The opening says "وبآخر الحلقة رح تعرفوا قدّيش بيكلّف كل واحد". The cost section says only "الراغ أوفر من إعادة التدريب" and then lists billing mechanics. I never got a "how much." I felt cheated.

2. **Undefined terms arrive in a pile.** "البرومبت" is explained only after it has been used. "قاعدة بيانات متّجهات" is defined as "مخزن معمول عشان ندوّر فيه بالمعنى", which tells me nothing. "إعادة ترتيب" and "حقن الأوامر" come late, and "الباراميترات" is never tied to what I would actually see.

3. **The numbers are meaningless to me.** "1,536 أو 3,072 رقماً" is followed by "ولا رقم فيهم لحاله بيعني إشي". Why am I being told this? The Arabic test result "صفر فاصلة تمانية وتمانين" gets a metric explanation, but nothing says whether that is good.

4. **A logic jump in the RAG-versus-fine-tuning story.** The script says RAG is "الامتحان والكتاب مفتوح" and then "الموديل أخد تدريب إضافي جاب 87... ضافوا عليه الراغ، ونزل لتلاتة وتمانين." That contradicts the "use both" line, "وأحياناً بدكم الاتنين", with no bridge between them.

5. **The order sags in the middle.** The Dubai bank walkthrough is labeled "مثال مش حقيقي", and then straight after it comes a real Turkish bank. I lost track of which is which. The step-5 line on DIFC regulation arrives with no setup for why a Dubai bank would care.

6. **The regional section feels like a list.** After "أرامكو · ديوا · تمّ · كابيتيك · فنار", the Aramco example is about training, DEWA is about satisfaction scores, and Capitec is about build time. Nothing ties them back to the RAG-versus-fine-tuning question. Aramco's "7 trillion data points" and "250 billion parameters" sit there unexplained.

7. **The ending doesn't match the setup.** The Wesam opinion asks "مين بيقرّر شو بيشوف كل موظف؟", which is a permissions question. The hook was about vacation days and cost, so the close feels like a different episode.

</details>

<details><summary>The Executor: response A</summary>

**Executor's cut list, in order of impact**

1. **Fix the broken hook promise.** The opening says "وبآخر الحلقة رح تعرفوا قدّيش بيكلّف كل واحد". The cost section never gives a figure. It only says "الراغ أوفر من إعادة التدريب" and lists billing mechanics. Rewrite the hook to "مين بيشوف شو، وإيمتى بتختاروا هاد أو هاد", or the ending breaks the promise.

2. **Cut the Aramco/Metabrain block.** "ميتين وخمسين مليار باراميتر… سبع تريليون نقطة بيانات… تسعين سنة" is a regional spectacle, not part of the RAG-vs-fine-tuning logic. Keep one line: Aramco chose training. Then move straight to DEWA.

3. **Move the DEWA, TAMM and Capitec lines.** They are stat-drops with no beat linking them to the decision framework. Cut each to one sentence, or cut TAMM. The reader loses the thread at "مليون وأربعمية ألف حالة".

4. **Move the OpenAI "87 → 83" example.** It sits inside the cost section and interrupts it. Put it right after "وأحياناً بدكم الاتنين", where it belongs logically, and before the cost paragraphs.

5. **Move RAKBANK.** It lands between data-commitments and the Dubai walkthrough with the transition "والمكان كمان بيفرق", and the walkthrough then repeats the same regulatory ground. Put RAKBANK immediately before the DIFC step (step 5).

6. **Trim the embedding explanation.** The supermarket analogy runs after the 1,536/3,072 numbers. Reverse the order: analogy first, numbers after, or drop the numbers. Also cut "ولا رقم فيهم لحاله بيعني إشي لإنسان", which repeats the analogy.

7. **Cut the Fanar Recency RAG paragraph or one of the two Fanar paragraphs.** The Fanar-Sadiq "1.9 million opens" figure is a vanity metric. Keep "خطوة وحدة… مش كافية".

8. **Fix the Akbank transition.** "بس شو نعدّ بالزبط؟ بنك تركي بيورجينا" is clumsy. Rewrite it as "وكيف بنقيس؟ آك بنك…".

9. **Sharpen the close.** "وهاي مشكلة التحديث من ورقة 2020" is good because it calls back to the opening. Add one more callback to the "قدّيش إلي إجازة سنوية؟" question in the summary, so the opening example is resolved.

</details>

<details><summary>openai (outside model): response B</summary>

The script is informative and well sourced in structure, but it reads more like a technical masterclass than a weekly AI-news episode for Gulf decision-makers. The central argument is sound; the editorial hierarchy needs tightening.

### Ranked by impact

1. **The opening promises a cost comparison it never delivers.**  
   “وبآخر الحلقة رح تعرفوا قديش بيكلف كل واحد” promises actual costs, while “وولا طريق ببلاش” concludes with qualitative pricing considerations. Either provide sourced, comparable cost examples or rewrite the hook to promise an explanation of **what drives each approach’s cost**.

2. **The regional relevance arrives too late.**  
   “وخلينا نروح للمنطقة” introduces regional developments after extensive technical explanation. Move the RAKBANK example—“من تمانين دقيقة… صارت تاخد عشرين”—immediately after the opening. Establish business impact before explaining the technology.

3. **The decision framework is buried.**  
   “المشكلة نقص معرفة… هاي شغلة الراغ” and “المشكلة سلوك مش ثابت… هون التدريب الإضافي” provide the clearest takeaway. Move these lines before the technical sections, giving viewers a framework for everything that follows.

4. **Technical detail interrupts momentum.**  
   “ألف وخمسمية وستة وتلاتين رقم” and “تلات آلاف واتنين وسبعين” add little decision-making value. Cut the spoken dimensions; retain the supermarket analogy and optional on-screen figures.

5. **Regional examples become a disconnected catalogue.**  
   “أرامكو… ديوا… تم… كابيتيك… فنار” introduces several cases without consistently connecting outcomes to the central comparison. Group them by demonstrated approach, distinguish confirmed architectures from general AI deployments, and explain why each matters locally.

6. **The conclusion overstates the evidence.**  
   “أغلب الفشل جاي من شو بينجاب” implies a quantified majority not established earlier. Rewrite as “من أهم أسباب الفشل شو بينجاب، ومين بيقدر يشوفه.”

</details>

<details><summary>gemini (outside model): response D</summary>

**1. Regional Stories Break Deductive Logic (Highest Impact)**
After framing the episode around RAG versus fine-tuning, the regional transition ("وخلينا نروح للمنطقة") drops that logic. "أرامكو السعودية مشيت بطريق التدريب" conflates massive model training ("سبع تريليون نقطة بيانات") with enterprise fine-tuning, while DEWA ("مساعدها رماس") and TAMM ("تطبيق الخدمات الحكومية بأبوظبي، تم") never state which architecture they use—so claims stop following from one another.
*Action:* **Rewrite** the Aramco line to distinguish pre-training from fine-tuning, **cut** the DEWA and TAMM blocks (unless sources confirm their method), and **move** regional stories like "فنار" directly into the RAG section so the regional lens arrives alongside the core concept.

**2. Inverted Order: Walkthrough Before Failure Modes**
Placing "[Section: أين يقع الخلل، وماذا يجري في المنطقة]" after the bank walkthrough ("خلينا نجمع كل إشي، خطوة خطوة") reverses cause and effect: viewers design a bank system before learning about lost chunk context ("القطع ممكن تضيع سياقها") or prompt injection ("حقن الأوامر").
*Action:* **Move** the failure block ("أوبن إيه آي بتقول إنه البحث ممكن يجيب الكلام الغلط" through "تبعت المستندات اللي إجا منها") before "[Section: مثال خطوة بخطوة: بنك في دبي]".

**3. Overpromised Opening Hook**
The hook opens sharply ("عمره ما قرأ سياسات الشركة"), but "رح تعرفوا قديش بيكلف كل واحد" promises price figures, whereas the script only explains billing models ("بينحسب حسب حجم كلام التدريب").
*Action:* **Rewrite** "قديش بيكلف كل واحد" to promise *how* costs are calculated.

**4. Competing Endings and Broken Signpost**
Two audience prompts compete at the close: "وهالقاعدة مكتوبة، ولا لسا؟" and "كيف فريقكم بيستعمل بياناته؟". Earlier, "زي ما رح نشوف بالجزء الجاي" trips up viewers because the explanation follows immediately ("ارجعوا لسياسة الإجازات").
*Action:* **Cut** "زي ما رح نشوف بالجزء الجاي", **move** "[Section: الخلاصة]" before "[On-Screen Text: رأي the host]", and **cut** "واكتبولي بالتعليقات: كيف فريقكم بيستعمل بياناته؟".

</details>

<details><summary>deepseek (outside model): response E</summary>

The hook and RAG-to-fine-tuning arc work, but three logic issues stand out.

**1. The opening promise is not fulfilled.**  
The script says, “بآخر الحلقة رح تعرفوا قديش بيكلف كل واحد” — but it never gives a concrete per-method cost. It only says, “إيه دبليو إس بتقول إنه الراغ أوفر من إعادة التدريب” and “أوبن إيه آي مثلا بتحاسب على الإمبيدينغ حسب عدد التوكنات اللي داخلة.” Rewrite the hook to “قديش العوامل اللي بتحدد الكلفة” or add a clear relative-cost line.

**2. The two-solution frame contradicts a later third path.**  
The opener says, “في حلين: الراغ{RAG}، والتدريب الإضافي,” but later: “وفي طريق تالت، اسمه التقطير.” Reposition distillation as a cheaper fine-tuning variant, not a separate path.

**3. The regional block overloads the ending.**  
“أرامكو · ديوا · تم · كابيتيك · فنار” plus RAKBANK and Akbank reads as a list, weakens the Gulf payoff. Cut “وبجنوب أفريقيا، بنك كابيتيك{Capitec}…” and move RAKBANK’s 80→20 minutes next to the Dubai bank example for a sharper regional close.

**4. Minor timing confusion.**  
“بآخر 2026” appears for both embedding sizes and OpenAI’s fine-tuning shutdown. Add source dates to keep the viewer oriented.

Overall, because claims are sourced, a viewer who misses one sentence can still follow, but these specific lines should be cut, moved, or rewritten.

</details>

<details><summary>Peer review 1</summary>

1. **Strongest: Response E, narrowly, with C close behind.** Nearly every response flags the broken cost hook. E adds the "two solutions" versus "third path" (distillation) contradiction, which none of the others catch. It also gives concrete fixes and notes the date ambiguity. Response A is the most actionable on ordering, but it has weak spots, such as an invented fix for the "1,536" numbers.

2. **Biggest blind spot: Response H.** It treats the script as a promotional opportunity. It never questions whether the claims hold up, and it recommends making sovereignty the central framing, which would distort the episode's argument. Response D is also flawed. It proposes moving the failure-modes section before a walkthrough that is itself the synthesis, and it wants to cut the comment prompt, which is standard channel practice.

3. **Missed by all:**
- Fact-check risk in the numbers. "بآخر 2026" for OpenAI statements is a possible date error that only G and E touch, and none verify it. The Aramco "7 trillion data points" and "90 years" figures sit as Gulf News claims with no hedging.
- Spoken-delivery problems. The script is dense with English terms and numbers read aloud in dialect, with no recap markers for audio-only listeners.
- Length. No one estimates runtime, which is clearly well past a typical episode.
- Tone. The Arabic is Levantine, while the stated audience is Gulf decision-makers. None question whether the dialect fits.
- The "Lost in the Middle" paper only partly supports the retrieval argument, since it concerns long contexts in general, not retrieval specifically.

</details>

<details><summary>Peer review 2</summary>

1. **Strongest: Response E, with C close behind.** E is concise and prioritized. It catches the unkept cost promise that nearly every reviewer found. It also finds a unique structural contradiction: the hook says "two solutions", but distillation is later called "a third path". The "بآخر 2026" date ambiguity is a real, checkable catch. C is strong on viewer confusion, notably the real vs. fictional bank and the undefined terms. A and G are solid too, but E gives the most precise and actionable list.

2. **Biggest blind spot: Response D.** It never mentions the unkept cost promise as its top issue, and it ranks regional-story logic first. Its proposed reordering, moving failure modes before the walkthrough, is questionable, and it wants to cut the comment prompt. Response H is also weak: it is expansionist, not a logic review. It suggests reframing the hook around permissions, which sidesteps the real fix.

3. **What all responses missed:**
- Several claims are unverifiable or likely wrong, for example "بآخر 2026" for OpenAI statements and Gulf News figures. No one proposed a fact-check pass.
- The "RAG isn't learning" claim is mixed with the Wikipedia index. It is also unclear that OpenAI's 87→83 example involved RAG hurting.
- The script is likely too long for spoken delivery. No one estimated runtime or checked the Levantine dialect for consistency.
- The CTA is stacked at the end: three summary points, the series plug, then like/subscribe.
- Nobody noted that the hook's "عمره ما قرأ" example is never resolved with the vacation answer.

</details>

<details><summary>Peer review 3</summary>

1. **Strongest: Response C.** It reads like a real viewer and finds specific problems: terms used before they are defined (البرومبت), the unexplained numbers, the "real vs. not real" bank confusion, and a close that doesn't match the hook. Response G is a close second. Response A is a good fix list, but its "move" suggestions are sometimes arbitrary.

**Credit where due:** all of them caught the broken cost promise, but C and G add logic gaps that matter.

2. **Biggest blind spot: Response E.** It is thin, and its point 2 (distillation vs. "two solutions") is minor. It also misses the Aramco and DEWA mismatch in depth. Response D is also weak: it recommends cutting DEWA and TAMM without checking the sources, and it wants the failure section moved before the walkthrough, which would break the narrative arc. Response H is the most off-brief, because it proposes expansion when the task is to find problems.

3. **What all missed:**
   - **Script-level factual and verification risk.** Statements like "بآخر 2026", "إلكم لحالكم", and "التزام أوبن إيه آي… كانون التاني 2026" are future-dated or hard to check. Only G half-flagged this.
   - **Spoken delivery.** Long number strings, English acronyms, and the `{}` pronunciation tags will strain a voiceover.
   - **Length.** Nobody timed it or suggested a split into two episodes.
   - **Dialect consistency.** The script is mostly Levantine, with sections in Modern Standard Arabic mixed in.
   - **Attribution clarity.** Vendor claims (AWS, Microsoft) are presented as neutral advice, and no one questioned that bias.

</details>

<details><summary>Peer review 4</summary>

1. **Strongest: Response E, narrowly, with C close behind.** E is concise and finds the cost-hook gap, which nearly every response catches. It also finds the "two solutions" versus "third path (distillation)" framing contradiction that nobody else sees, and it flags the "بآخر 2026" date ambiguity. C earns credit for its viewer-confusion lens: undefined terms, real versus hypothetical examples, and the 87→83 versus "use both" tension. G also catches the unsupported "أغلب الفشل" claim.

2. **Biggest blind spot: Response A.** It treats the script as a trim job. It cuts regional stats and moves blocks, but it never checks whether claims are supported, and it misses the contradictions. Its suggestion to cut or compress most of the regional material also risks gutting the episode's Gulf value. Response H is weak too: it proposes expanding rather than fixing logic, and it adds a sovereignty reframe the script doesn't support.

3. **Missed by all:**
- Fact and claim integrity. For example, "بآخر 2026" is used for sourced claims, and the OpenAI fine-tuning shutdown is undated. Only E and G touch this, and only lightly.
- Spoken-delivery problems: the script is very long, dense with numbers, and full of English terms embedded in Arabic and Levantine dialect. The target audience is Gulf decision-makers, so the dialect and register fit is unexamined.
- No one flags that the "Lost in the Middle" argument and the "paste everything into the prompt" argument could be framed more carefully.
- No one questions whether the Akbank "9 out of 10" figure, which is employee-reported, is weak evidence for a measurement step.
- The 25+ minute runtime versus likely format constraints.

</details>

<details><summary>Peer review 5</summary>

1. **Strongest: Response E, narrowly, with C close behind.** E is the only one that catches the "two solutions" versus "a third path" (distillation) contradiction. It also flags the ambiguous "بآخر 2026" dating. Its cost-hook point is concrete and its fixes are specific. A is also practical, with ordered cut lists. Almost every response catches the cost-hook problem, so that point doesn't separate them.

2. **Biggest blind spot: Response H.** It is an "expansionist" take that adds material (sovereignty framing, Fanar mid-episode) and never examines logic or flow. It misses the 87→83 contradiction, the undefined terms, and the overclaims. Response D is a runner-up: it proposes moving the failure-modes section ahead of the walkthrough, and it cuts the comment prompt, which is questionable.

3. **What ALL missed:**
- **Verifiability and dating:** Several claims are stated as fact with weak or odd dating. Examples are "بآخر 2026", the Gulf News figures for Metabrain, and the vendor-sourced stats (AWS, Microsoft, DEWA's 95%). The script never separates vendor self-reports from independent evidence. G touches dating only partly.
- **Length and listening load:** About 25 minutes of spoken Arabic is very long. Nobody quantified it or proposed a structural cut, and the heavy use of numbers is hard to take in by ear.
- **Dialect and language consistency:** The mix of Levantine speech with English tokens in braces and MSA section headers goes unexamined.
- **Spoken-delivery problems:** Numbers like "صفر فاصلة تمانية وتمانين" and "TS-999" are awkward to say aloud.
- **A missing recap or sign-post** for the "cost" promise inside the summary.

</details>
