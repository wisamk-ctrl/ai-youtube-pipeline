# Critic rubric — fixed anchors, defect-counted

The critic does not "feel" a score. It lists defects against the rules below, each tagged
with an axis and a severity, and the score is computed from the count:

    penalty = 2 × (major defects) + 1 × (minor defects)
    score   = 10 − 2 × penalty ÷ (number of segments), rounded, floor 1

Density, not raw count, so an eight-segment episode is not punished for being long:
a 10 has no defects on that axis; an 8 has about one minor per segment (or a major every
other segment); a 6 has about one major per segment; a 4 has two majors per segment.
The same script must produce the same defect list; if a defect is not in this rubric it is
not a defect, it is taste, and taste is not scored.

**Major** = a listener would be confused, misled, or would stop listening.
**Minor** = a listener notices a wobble but keeps following.

Quote the exact words of every defect. A defect without a quote does not count.

A model or product name that contains digits (Kimi K3, GPT-5, Claude Haiku 5.5, G42) is a name,
not a figure: it never counts toward "two numbers in one breath" or "three or more figures".

Text in {curly braces} right after a word («أوبن إيه آي{OpenAI}») is the Latin spelling for the
subtitles; it is never spoken. A braced name is glossed. Bare Latin is unglossed, except AI, GPU, CPU, API.

The script may be followed by "Voice-lint findings": a deterministic check of what the voice will read.
Each one names a rule below; count it under that rule only if the quoted script words confirm it.

## hook — the first 20 seconds (before the greeting)
- MAJOR: the first spoken sentence is a greeting, a date or a channel name, not a news fact.
- MAJOR: no number, name or decision in the first two sentences.
- MINOR: the first sentence exceeds 18 spoken words.
- MINOR: the question to the audience is missing or comes after the greeting.
- MINOR: the hook (everything before the greeting) exceeds 45 spoken words.
- MINOR: the hook carries more than one story, one number or one question.
- MAJOR: the host's introduction is missing right after the hook, comes before the hook, or appears again later
  (founder 2026-11-29: the hook first, then the introduction once, in the channel's own wording, then the first
  story; the introduction is never a defect for coming before the first story).
- MAJOR: the first story restates the hook's facts instead of carrying on from them.
- MINOR: more than one title card in the cold open (several stories listed instead of one hook).

## clarity — understood on first hearing
- MAJOR: a pronoun or «ذلك/هذا» whose referent could be two different things in the previous two sentences.
- MAJOR: a comparison with no stated reference point («أسرع بثلاثين في المئة» with no "than what").
- MAJOR: a sentence carrying three or more figures (numbers, dates, percentages).
- MAJOR: three or more unglossed Latin names or terms in one sentence («IAM… PrivateLink… CloudTrail»).
- MAJOR: a story that reports its facts and never says in everyday words what they mean for an ordinary person (founder
  2027-01-01, every video; quote the story's last factual sentence). A "why it matters" line for companies alone does not count.
- MINOR: a sentence over 25 spoken words.
- MAJOR: a product, company or technical name a non-specialist would not know, not in the approved list (§5), with no
  few-word explanation in the same or the next sentence (first viewers 2026-11-15: «Rubin» and «Daytona» lost them).

## pacing — nothing drags or rushes
- MAJOR: a segment with no [Pause] across more than 60 spoken words.
- MAJOR: two important numbers inside one breath with no pause between them.
- MINOR: [Pause 2s] used inside a segment rather than between segments.
- MINOR: three consecutive sentences under 6 words, or three over 20.
- MINOR: a pause between a one-letter preposition and its number («لـ [Pause] خمس سنين»; right: «[Pause] لخمس سنين»).
- MINOR: a pause between a sentence and its number («مجموعها [Pause] 6 تريليون»); the pause goes before the sentence.

## flow — signposts and transitions
- MAJOR: a story starts without a spoken line that names it and its number («الخبر التالت: …», §4).
- MAJOR: a story appears in two segments without a cross-reference.
- MAJOR: no «خلاصة الأسبوع» segment before the outro, or one that brings a new fact or figure (playbook, founder 2026-11-23).
- MINOR: a deep story moves from the reported fact to the analysis with no spoken line marking the switch.
- MINOR: the same transition phrase used more than twice in the episode.
- MAJOR: the same "why it matters" question («ليش بيهمّنا؟», «ليش هاد بيهمّنا هون؟») used more than three times in the episode; vary it.

## arabic — Jordanian colloquial (Ammani), style guide §1–§3, §5–§6
- MAJOR: a sentence in formal Modern Standard Arabic where a Jordanian would say it differently: «إنّ», «لقد», «سوف», «الذي/التي», «هذا/هذه», audible case endings, newsreader phrasing.
- MAJOR: a word from another dialect: Egyptian («إزاي», «دلوقتي», «عايز»), Gulf («وايد», «شلون», «يبي»), or purely Lebanese («هلّق»).
- MAJOR: a term rendered two different ways in one episode (§5 one-word rule).
- MINOR: a calque from English («بيعمل إطلاق», «على مستوى», «بشكل» where a plain word fits).
- MINOR: crude slang or overused fillers («يا زلمة», «والله» more than twice in the episode).
- MINOR: a company or person on first mention without the §3 form (spoken Arabic form + Latin in braces «أوبن إيه آي{OpenAI}» / full name + title).
- MINOR: a name written twice without braces («أوبن إيه آي OpenAI»), bare Latin outside AI/GPU/CPU/API, an English gloss in parentheses («(AI agents)»), harakat, or a spoken version string («2.1.317» instead of «آخر إصدار» + on-screen text).
- MINOR: an MSA word the §5 table replaces («بالمقابل», «مقارنة بـ», «الماء», «مدوّنة», «بشكل متوافق مع», «عن بعد»).
- MINOR: a large number written in digits instead of words, or in formal form where §2 gives the spoken one («ثلاثة» for «تلاتة», «مئة» for «مية»).
- MINOR: an epithet («عملاق التقنية», «الشركة الرائدة»).

## value — why it matters here (style guide §4, §7)
- MAJOR: a segment with no sentence about what it means for companies, governments or people in Jordan, the Gulf or the Arab world.
- MAJOR: an imperative or recommendation («لازم», «عليكم», «اشتروا», «استثمروا») outside a quotation. «اشتركوا بالقناة» in the outro is not a recommendation.
- MAJOR: a forecast stated as fact with no attribution and no conditional («رح يغيّر» rather than «ممكن يغيّر» / «في محللين شايفين»).
- MAJOR: a vendor figure (the company's own claim about its product) or a figure from a tier-C publisher with no spoken caveat in the same sentence («حسب الشركة نفسها», «بأرقامهم هم»).
- MAJOR: the presenter praises or criticises a named company or person from the region (Gulf, Levant, wider region), inside «رأي وسام» too; or gives his opinion on a global one outside «رأي وسام» (founder 2026-12-24). Reported facts and attributed opinions are not a defect.
- MINOR: the regional implication is generic and could be pasted under any story (no named sector, buyer type or regulation).
- MINOR: more than four vendor figures in one segment (one defect per segment).
- Not a defect: an implication in the conditional («ممكن», «يمكن», «قد») or framed as a question to watch; §7 asks for attribution of *opinions*, and a hedged implication is not an opinion.

## worst_three
After listing defects, pick the three with the largest listener cost, one rewrite each,
quoting the words to replace and giving the replacement in full. Never suggest a rewrite
that would create a defect under this rubric.
