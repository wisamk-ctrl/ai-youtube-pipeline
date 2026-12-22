# Council (ar)

Advisory: the presenter decides what changes. Nothing here edits the script.

## Council verdict

## Where the Council Agrees

**1. The hook overclaims.** Every advisor, all three outside reviews and all five peer reviews flagged this. The cold open asks "ليش نفس الكلام ممكن يكلّف لحد خمسطعش مرة أكتر بلغة معيّنة؟" and the visual says "أقصى فرق بالكلفة". The source the script cites measured something else: "عدد التوكنات اختلف لحد خمسطعش ضعف". Cost follows from token count, but it is not the same claim. The script also deflates its own hook roughly a third of the way in with "مش رقم خاص بالعربي". A viewer who leaves early walks away believing Arabic costs 15x more, which the script never says.

**2. "دايماً" contradicts the rest of the section.** "الموديلات اللي فيها باراميترات أكتر، بتغلب دايماً اللي فيها أقل" is stated flatly. Then come Chinchilla, phi-3, InkubaLM

<details><summary>The Contrarian: response B</summary>

**Contrarian review: logic and flow**

1. **The hook promises a payoff that arrives late and thin.** "ليش نفس الكلام ممكن يكلّف لحد خمسطعش مرة أكتر بلغة معيّنة؟" is answered only about 40% of the way in, and the paper's finding is token *counts*, not cost. The script then says "أوسع فرق، وليس خاصاً بالعربية," which deflates the hook for a Gulf audience. The hook also stacks two promises: the 15x question and "بآخر الحلقة رح تعرفوا شو يعني توكنات، وباراميترات". A viewer can't tell which is the real hook.

2. **No news peg, and the structure is a lecture.** This is "أسبوع الذكاء الاصطناعي," yet it opens with an explainer and the only dated "news" (Emirates NBD) arrives near the end. Nothing says what happened this week. The tutorial format fights the show's what-happened/why-it-matters/regional-lens beats.

3. **Contradictory or confusing claims.**
   - Google "بتقول... الموديلات اللي فيها باراميترات أكتر، بتغلب دايماً اللي فيها أقل," followed by "الحجم نص القصة". That's a flat contradiction with only a soft "but" to bridge it.
   - "وبيدخل من كلامهم أقل على الموديل بالمرة الوحدة" is garbled and unsupported by the preceding sentence.
   - Late 2026 pricing is presented as current while "الأسعار بتتحرّك". A viewer can't tell whether the numbers will still hold.
   - The ×2 and ×1.1 price items give no baseline, so they are unusable.

4. **Pacing and order.** Quantization, NPUs, Mixture-of-Experts, phi-3, InkubaLM, Zindi and Falcon pile up in the parameters section with no signposting. Someone who misses one sentence loses the thread, and the MoE pivot ("وفي تقنية بتخلّي...") is abrupt.

5. **The opinion segment undercuts credibility.** "أنا فخور بهالقايمة" is cheerleading. The list also leaves out Jais and METABRAIN, which the script highlighted earlier, so it feels arbitrary.

6. **Weak close.** The recap gives three takeaways but no answer to the opening 15x question.

</details>

<details><summary>The First Principles Thinker: response F</summary>

**The core problem: the episode promises a news show and delivers a glossary course.** The brief is a weekly AI-news episode, with each story giving what happened, why it matters, and the regional lens. This script has no single news event except Emirates NBD/OpenAI, which arrives near the end, after roughly 90% of the runtime. The decision-maker is never told why this week is the week to hear about tokens.

**The hook asks the wrong question.** It opens with Google's quote ("إكمال تلقائي، بالأساس"), then "ليش نفس الكلام ممكن يكلّف لحد خمسطعش مرة أكتر بلغة معيّنة؟" Then it promises "بآخر الحلقة رح تعرفوا شو يعني توكنات، وباراميترات، وحجم موديل". The 15x question is the sharp, regional one, yet the promise on offer is a vocabulary lesson. The viewer is also made to wait about 20 minutes for the answer.

**Order is backwards for this audience.** The first section ("خلّينا نبلّش من الأساس") covers transformers, attention, and a pronoun-resolution example. That is the least decision-relevant material, and it comes first. The cost and language material, which is the real hook, should lead. Transformer history and "الحيوان ما قطع الشارع" could go, because nothing later depends on them.

**Flow breaks:**
- "ورقة بحثية... جرّبت نفس الكلام بلغات كتير" is never tied to Arabic specifically. The script itself later admits "مش رقم خاص بالعربي", which deflates the hook.
- The parameters section wanders through GPT-3, Chinchilla, Llama 3, Jais, METABRAIN, Falcon, phi-3, InkubaLM, and DeepSeek. Each pivot ("وبعدين التفكير تغيّر مرة تانية") adds a name, not an argument. A viewer who missed one sentence is lost.
- The Emirates NBD item is introduced with "وهون بنوصل للمنطقة", as though the region were an afterthought. The regional lens is meant to run through every story, not arrive at the end.
- "رأي وسام" lists Falcon, Turkcell, and InkubaLM, which has no connection to the closing question about counting tokens.

**Fix:** open with the Emirates NBD news, ask why token cost depends on language, then teach only the concepts that answer that.

</details>

<details><summary>The Expansionist: response D</summary>

**The Expansionist: the upside this script leaves on the table**

**1. The hook promises the best moment, then buries it.** The cold open asks "ليش نفس الكلام ممكن يكلّف لحد خمسطعش مرة أكتر بلغة معيّنة؟" That is the most shareable line in the episode. The payoff comes about halfway through, and it is softened to "مش رقم خاص بالعربي". The "Google calls it autocomplete" opener is a weaker hook and is not what the viewer stays for. Lead with the language-cost question, and make the Gulf call-centre example ("نفس الخدمة، وفاتورة غير، حسب اللغة") the spine of the episode.

**2. The regional lens is a menu, not a stance.** Jais, METABRAIN, Falcon 3, Turkcell, Trendyol and InkubaLM each get one beat, but nothing connects them. Wissam's opinion ("أنا فخور بهالقايمة") gestures at a thesis: regional builders are thinking about their own languages and costs. It arrives too late and too gently. Raise it earlier as a through-line, so each regional model reads as an answer to the token-cost problem from the hook. That gives viewers a reason to forward the episode.

**3. The Emirates NBD story is the strongest regional moment, and it is underused.** "أول بنك بالشرق الأوسط وشمال أفريقيا" running GPT models inside the UAE is a concrete decision-maker signal. Tie it back to the bill: the script itself says "مكان تشغيل الموديل سؤال كلفة كمان". Use that line to connect the data-residency story to the cost story.

**4. The ending wastes the best CTA.** The closing question, "حدا بفريقكم عدّ قديش مستنداتكم بتصير توكنات؟", is a strong call to action, but the real ask comes later: "اعملولها لايك". Turn the three-page test (Arabic, Turkish, English) into the share prompt. Ask viewers to run it and send back the result.

**5. The hook's promise is not delivered cleanly.** The viewer is told they will understand "حجم النموذج" by the end. A recap that lands exactly those three terms, in the order promised, would reward staying to the end.

</details>

<details><summary>The Outsider: response G</summary>

**Where I got lost, in order:**

1. **The hook promises one thing and the episode opens with another.** The opening question is "ليش نفس الكلام ممكن يكلّف لحد خمسطعش مرة أكتر بلغة معيّنة؟" The answer doesn't arrive until the very end of the tokens section, about a third of the way in. The "Google calls it autocomplete" line also gets no payoff in the hook. The viewer is asked to wait with no signpost.

2. **The 15x figure is stated twice in different ways.** The hook says "أقصى فرق بالكلفة", but the NeurIPS section says the *token count* differed "لحد خمسطعش ضعف". Count and cost are not the same thing. The script never states the link, so the hook overclaims and the viewer is left unsure what the number actually measures.

3. **"Parameters" is introduced and then abandoned.** "ورح نرجعلها بعد شوي" comes right after the term appears. The viewer then holds a loose thread through tokens, a Google-vs-OpenAI ratio comparison, and NeurIPS before it returns.

4. **The Chinchilla beat is hard to follow.** "ناقصها تدريب كتير" and "ضاعف الحجم ← ضاعف البيانات" come first. Then Llama 3 trains the small model *far past* that rule and "ضل يتحسّن". The reasoning ("لأنه التدريب بتدفعه مرة وحدة") arrives only after the contradiction, so the viewer sits confused for several lines.

5. **The claim "الموديلات اللي فيها باراميترات أكتر، بتغلب دايماً اللي فيها أقل" contradicts "الحجم نص القصة".** The script then rebuts it, but "دايماً" is stated flatly and sets the viewer up to believe the wrong thing first.

6. **Jumps with no bridge.** "نافذة السياق" is introduced as "رادار" with no hint that it ties back to cost. "وهون بنوصل للمنطقة" turns into an Emirates NBD announcement that doesn't connect to the preceding pricing-changes beat. The sudden "×2 سعر في قايمة غوغل" gives no model name, so it means nothing.

7. **The closing opinion segment has no thread to the story.** The host lists Falcon, Turkcell, Trendyol and InkubaLM, then pivots to counting tokens, then to "where it runs". That is three separate points with no through-line.

</details>

<details><summary>The Executor: response E</summary>

**Executor's cut list, in order of impact:**

1. **Fix the hook's broken promise (lines 1–7).** The hook says "نفس الكلام ممكن يكلّف لحد خمسطعش مرة أكتر." The source says the *token count* varied up to 15x, and the script itself later says "مش رقم خاص بالعربي." Rewrite the hook line to "عدد التوكنات لنفس الكلام ممكن يختلف لحد خمسطعش ضعف." Cut the "Gemini, Claude, GPT" line or tie it to the payoff. The viewer currently waits 20+ minutes for the answer.

2. **Move the 15x payoff up.** The "15x" and "العربي" section sits mid-script. Move the NeurIPS segment to right after the token definition, and cut "الحجم نصف القصة" and the Chinchilla and Megatron detail down to one beat. The parameters section runs long and buries the promised answer.

3. **Cut the Llama 3 "+5%" beat** ("ميتا بتقول إنه أكتر من خمسة بالمية…"). It follows the 15x claim without supporting it and muddies the line. Keep only the tokenizer-vocabulary story (Turkcell, Llama's 128K).

4. **Fix the transition "وهون بنوصل للمنطقة."** The region has already appeared (Jais, METABRAIN, Falcon). Replace it with "ونرجع لبنك الإمارات دبي الوطني" or cut it. Also cut "وبالخليج، الرقم اللي عمل العناوين إجا من أرامكو." It is a claim without support and the wording is loose.

5. **Reorder the small-model run (Falcon → phi-3 → InkubaLM → DeepSeek MoE).** Four stories back to back with no recap. After InkubaLM, add one bridging line: "الصغير مش الحل الوحيد." Cut the Zindi challenge details (490 people, 61 countries); they don't serve the logic.

6. **Cut the "أنثروبيك... تعفّن السياق" and "×1.1 US-only" beats or compress them to one sentence each.** They are tangents inside the pricing section, and a viewer who missed one sentence loses the thread.

7. **Fix the ending.** "فاعرفوا عدد التوكنات تبعكم" appears in the Wissam opinion and again in the recap. Delete one. The Emirates NBD story ends on "أسئلة مدير المعلومات" and then jumps to opinion with no link; add "ولهيك…" before the opinion.

8. **Simplify "الحزرة"/"احتمالات" in the early explainer.** The Google "autocomplete" quote is repeated twice (the hook and the section). Cut the second.

</details>

<details><summary>openai (outside model): response C</summary>

**Overall verdict:** A strong educational explainer with a compelling commercial premise, but the narrative loses momentum before delivering its most valuable business insight.

### Ranked recommendations

1. **Fix the opening’s central inference.**  
   «ليش نفس الكلام ممكن يكلف لحد خمسطعش مرة أكتر» promises a cost comparison, while the research establishes «عدد التوكنات اختلف لحد خمسطعش ضعف». Token counts alone do not establish equivalent cost differences. Rewrite the hook around token counts and explain the pricing implications conditionally.

2. **Bring the Gulf business story forward.**  
   «بنك الإمارات دبي الوطني وأوبن إيه آي عملوا إعلان» arrives near the end. Move it immediately after the hook, subject to source and date verification. Establish what happened, why local deployment matters, and which purchasing decisions the episode will explain. This would better serve a weekly news audience.

3. **Resolve the apparent contradiction about model size.**  
   «الموديلات اللي فيها باراميترات أكتر، بتغلب دايما اللي فيها أقل» conflicts with «الموديلات الأزغر المدربة منيح ممكن تغلب العمالقة». Remove «دايما» and introduce training quality and data volume before presenting Chinchilla.

4. **Shorten the regional model catalogue.**  
   The sequence from «ومنطقتنا كمان بتبني موديلاتها» through «وسبب ليلابا عملي» interrupts the argument. Retain contrasting examples, but cut the competition participation figures and extended beneficiary list.

5. **Deliver the promised billing example.**  
   «خلينا نبني فاتورة وحدة بالكلام» leads to a description rather than a calculation. Replace it with a worked example using verified prices and explicitly hypothetical usage, or rewrite the promise.

6. **Strengthen the closing decision framework.**  
   «أي حجم؟ وين بيشتغل الموديل؟ وقديش بيكلف» omits task performance. Add it explicitly, reinforcing the earlier ministry example and giving executives a consistent purchasing checklist.

</details>

<details><summary>gemini (outside model): response A</summary>

The script builds concepts logically from prediction to billing, keeping viewers oriented even if they miss a sentence. Four fixes will tighten the narrative flow, ranked by impact:

1. **Broken causal bridge to the Gulf story (High):** You end Anthropic’s US pricing point with "فمكان تشغيل الموديل سؤال كلفة كمان," then transition via "وهون بنوصل للمنطقة" into Emirates NBD. Yet the bank story says nothing about cost, citing only "توطين البيانات، والخصوصية، واستمرارية الشغل." The regional payoff does not follow from the premise. **Rewrite** "وهون بنوصل للمنطقة" to pivot explicitly from hosting *cost* to hosting *compliance and sovereignty* so the beat lands logically.

2. **Mismatched opening roadmap (High):** The opening hook promises: "بآخر الحلقة رح تعرفوا شو يعني توكنات، وباراميترات، وحجم موديل، فعلا." In practice, parameters and model size merge into one section, while two major sections—"نافذة السياق: رادار النموذج" and "كيف يحسب سعر التوكن"—are omitted. **Rewrite** this hook line to preview tokens, parameters, context windows, and pricing.

3. **Duplicate definition and split billing arc (Medium):** Section 1 defines tokens ("والتوكنات هي القطع الزغيرة من الكلام اللي بيشتغل فيها الموديل"), and Section 2 re-introduces them as if new ("التوكن هو القطعة الزغيرة من الكلام المكتوب"). Section 2 also concludes on pricing ("فسعر التوكن ما إله معنى..."), before detouring through two other sections prior to Section 5’s billing breakdown. **Cut** the repeated definition in Section 2, and **move** "فسعر التوكن ما إله معنى، إلا لما تعرف مستنداتك قديش بتصير توكنات" into Section 5.

4. **Unanchored pricing claim (Low):** "سعر من قايمة غوغل صار الضعف بأول كانون الأول 2026" is too vague for decision-makers to follow without knowing what doubled. **Cut** this line, or **rewrite** it to specify the exact item from your source.

</details>

<details><summary>deepseek (outside model): response H</summary>

The script’s spine is logical: tokens are defined before billing, then parameters, then context window, then prices. But three points weaken flow.

**1. Highest impact: parameter contradiction.** The script says Google’s research shows models with more parameters “بتغلب دايما اللي فيها أقل” (always beat smaller ones). Then it immediately shows Chinchilla 70B “غلب جي بي تي ثري,” and the summary says “الموديلات الأزغر المدربة منيح ممكن تغلب العمالقة.” This contradicts “دايما.” Rewrite the first claim to “في أبحاث غوغل المبكرة، الأكبر كان يغلب الأصغر عادةً” so the later reversal follows logically.

**2. Opening hook misleads on 15x.** The hook asks why the same speech can cost “خمسطعش مرة أكتر بلغة معينة,” but later the script admits: “رقم الخمسطعش ضعف هو أوسع فرق بين لغات كتير، مش رقم خاص بالعربي.” That caveat arrives too late; a viewer who misses it may think Arabic is always 15x more expensive. Move the caveat into the hook or rewrite it as: “عدد التوكنات قد يختلف حتى 15 ضعفاً بين اللغات.”

**3. Emirates NBD transition is abrupt.** “وهون بنوصل للمنطقة” jumps after pricing; add one linking sentence before it: “لأن مكان التشغيل نفسه صار سؤال كلفة، هذا الإعلان مهم.” Otherwise regional lens feels inserted, not earned.

Minor: the repeated definition of tokens is helpful, but the absolute “دايما” is the line to cut first.

</details>

<details><summary>Peer review 1</summary>

1. **Strongest: Response H.** It is short, accurate, and tied to the script's text. It catches the "دايماً" contradiction with "الحجم نص القصة" and the Chinchilla section. It also catches the 15x hook overclaim, which is token count versus cost and is not specific to Arabic. And it flags the abrupt "وهون بنوصل للمنطقة" transition, giving concrete rewrites for each. Response E is a close runner-up for its granular fixes.

2. **Biggest blind spot: Response D.** It treats the hook as a strength and never notices the cost-versus-token-count overclaim. It also wants the script to be more promotional, and calls "nothing connects" the regional models when the script already frames them around language and cost. Response A is also weak. It claims the opening roadmap omits context windows and pricing, and it calls the Anthropic ×1.1 pricing line "unanchored" when the unanchored line is the Google ×2.

3. **Missed by all:**
   - The script's fixed "late 2026" pricing and dates are presented as fact, and nobody flags that they need verification.
   - Nobody questions the "ordinary viewer" load: the script is very long and dense with numbers, so it is a pacing and runtime problem.
   - Nobody notes the dialect and TTS issues, such as numbers, English terms, and tashkeel.
   - Nobody notes that the recap leaves out the context window's role in cost, or that the hook's "Gemini, Claude, GPT" line is a flat opener.
   - Nobody checks that claims like "Llama 3 +5% non-English" are mislabelled: the on-screen text says "+5%" while the script says "more than 5%".

</details>

<details><summary>Peer review 2</summary>

1. **Strongest: Response H.** It is short, accurate and anchored in the text. It catches the "دايماً" contradiction with Chinchilla and the summary, and the hook's overclaim of cost versus token count, which also hides the "not Arabic-specific" caveat. It also offers concrete rewrites for the abrupt "وهون بنوصل للمنطقة" transition. Response E is a close second because its cut list is specific and actionable, though it has a few weaker items.

2. **Biggest blind spot: Response D.** It praises the hook and the "ليش 15 مرة" framing and recommends doubling down, without noticing that the 15x figure is a token count, not a cost. It also misses the "دايماً" contradiction. It pushes marketing and CTA upside rather than logic and flow, and it suggests making Arabic the spine even though the script says the figure is not Arabic-specific. Response A is also weak. It claims the opening roadmap omits the context window and pricing, but the hook never promises those. That is partly valid but overstated.

3. **Missed by all:** Nobody flagged that the late-2026 dates and prices, such as "تشرين الثاني 2026" and the Emirates NBD announcement, may be unverifiable or future-dated relative to the viewer. Nobody noted that the script never gives the actual answer to why Arabic costs more, namely tokenizer vocabulary being English-centric. It only describes tokenizer fixes. Nobody mentioned that the spoken script is too long for one video, or the risk of reading dozens of numbers aloud. The "رأي وسام" disclaimer is placed after heavy product-promotion beats, and no one flagged that either.

</details>

<details><summary>Peer review 3</summary>

1. **Strongest: Response H.** It is short, accurate and verifiable. The "دايماً" contradiction is real and quoted exactly. It correctly notes that the hook's 15x claim is about token counts, not cost, and that the Arabic caveat comes too late. Its bridge fix for "وهون بنوصل للمنطقة" is concrete. Response C is a close second, because its fixes are well reasoned and tied to the source.

**2. Biggest blind spot: Response D.** It reads like a marketing brief and never checks the logic. It misses the "دايماً" contradiction, and it misses the cost-versus-count overclaim in the hook. It even tells the writer to build the episode around the "15x cost" line, which makes the overclaim worse. Response A has a similar problem: it says the opening promise omits the context-window and pricing sections, which is true, but it misses the hook's count/cost error and the "دايماً" contradiction. It also wrongly calls the repeated token definition a flaw.

**3. What all responses missed:**
- Whether the script's facts and dates hold up. It cites late-2026 pricing, a Google price that doubled, and Emirates NBD on 19 October 2026, with no way to verify any of it.
- The script's format is spoken Levantine Arabic, so the reviewers should have judged it as spoken delivery. Several lines are hard to say aloud, such as the long number lists and the parenthetical caveats.
- Runtime. The script looks too long for one episode, and nobody suggested splitting it into two.
- The "hallucination/verify" thread. It is set up in the first section but never returns to the pricing or region sections.

</details>

<details><summary>Peer review 4</summary>

1. **Strongest: Response H.** It is short and concentrates on the verifiable logic problems. It catches the "دايماً" contradiction with "الحجم نص القصة" and the Chinchilla reversal, and it flags the hook's 15x overclaim, which treats a token-count difference as a cost difference. It also notes the abrupt Emirates NBD transition. Each point comes with a concrete rewrite. Response E is a close second because its fixes are line-specific, but some of its cuts are arbitrary.

2. **Biggest blind spot: Response D.** It praises the hook and wants to build the whole episode on the 15x "cost" line. It never sees that the hook conflates token count with cost, and it misses the "دايماً" contradiction. It reads as growth advice, not logic and flow review. Response A is also weak. It claims the opening roadmap omits context windows and pricing, yet its own fixes treat those as real sections. Its "duplicate definition" point is also minor.

3. **What all responses missed:**
- The script contains unverifiable or odd claims that a council should check. These include the "late 2026" dates presented as fact, the "×2 Google price" with no baseline, and the "Anthropic 30% more tokens" claim.
- The Mixture-of-Experts beat arrives without setup.
- The "Gemini, Claude, GPT: Google calls these autocomplete" opener is odd. It has Google characterizing competitors' products, and the on-screen attribution is unclear.
- Nobody weighed the likely length. At 20+ minutes of dense material, the episode may be too long for the audience.
- The script never states the concrete link between token count and bill. Only Response G comes close to saying this.

</details>

<details><summary>Peer review 5</summary>

1. **Strongest: Response H.** It is concise and its claims are accurate. It catches the "دايماً" contradiction with Chinchilla and the summary, and the hook's 15x overclaim (token count vs cost, and not Arabic-specific). It also notes the abrupt Emirates NBD transition. Each point comes with a concrete rewrite. Response E is a close second because it is the most actionable, though some of its cuts are debatable.

2. **Biggest blind spot: Response D.** It is an "expansionist" take that never audits logic or flow. It misses the "دايماً" contradiction and the count-vs-cost overclaim, and it even praises the 15x line as the best hook. It treats the "مكان تشغيل الموديل سؤال كلفة" link as a strength, while A rightly flags the Emirates NBD story as having no cost content. Response A also makes a mistake: it claims the opening roadmap omits context windows and pricing, but the tokens, parameters and size terms it names are covered.

3. **Missed by all:**
- Dating inconsistencies: "late 2026" prices and events are presented as established facts, and "حتى أواخر 2026" labels sit beside "اليوم". Some details look unverifiable, such as the Claude Opus 4.1 pricing and the "+5%" Llama figure. The on-screen "+5%" is also likely a garbled "over 5%" and may be wrong.
- Arabic-specific token inflation is never actually evidenced. The script only implies it ("إذا الكلام العربي بيصير توكنات أكتر").
- Mixed-dialect and spelling inconsistencies in the script, such as "خمسطعش" and "غير".
- No mention of the pronoun-example mismatch on screen (the text says "متعب/عريض", while the narration says "تعبان").

</details>
