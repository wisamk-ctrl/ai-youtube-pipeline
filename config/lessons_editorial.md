# Lessons from past episodes (read with the style guide; every writer, reviewer and critic pass sees this)

Each lesson comes from a real fault heard or caught in a past episode. Treat a repeat as a MAJOR defect.

1. **A name is said once.** W45 voiced «أوبن إيه آي OpenAI» as two names, eleven times. Write the Arabic
   spoken form with the Latin in braces: «أوبن إيه آي{OpenAI}». Never Arabic + bare Latin.
2. **No English in brackets.** «(AI agents)», «(on-behalf-of)», «(sovereign AI)» were all read aloud in W45.
   If a term needs explaining, explain it in Ammani words or put it on screen.
3. **Letters-and-digits names need a spoken form.** G42 was read «جي اتنان وأربعون»; write «جي فورتي تو».
   Claude was read "cloud": write «كلود». HUMAIN was spelled letter by letter: write «هيوماين».
4. **No vowel marks, and no ambiguous words.** «عن بُعد» was read «عم بوعد», and without marks «بعد» reads
   as "after". Say «من بعيد».
5. **Never say anything about this channel's own tools or lists unless it is checked.** W45 said Tencent was
   not on our watchlist; it was (as "Tencent Hunyuan"). The radar is a lead, not a source: cite the reports
   behind it, never «الرادار» as evidence, and make no claim about what we do or do not track.
6. **One product name per idea.** «صلاحيات IAM… PrivateLink… CloudTrail» in one sentence is a list of
   foreign sounds to the ear. Name the one that matters; describe the rest.
7. **Version numbers are not spoken.** «2.1.317» goes on screen; say «آخر إصدار».
8. **One figure per breath.** «عشرة فاصلة تمانية ثانية مقابل تمانية وتمانين فاصلة أربعة» lost listeners;
   give the comparison in words («أسرع بحوالي تمن مرات») and put both numbers on screen.
9. **Vendor figures are the vendor's.** Six NVIDIA numbers in a row read as an advert. Say whose number it is
   in the same sentence, and keep to four vendor figures a segment.
10. **One story in the cold open.** W45 opened with three headlines in 20 seconds. One story, one number,
    one question to the viewer, then the promise of what's coming.
11. **Vary «ليش بيهمّنا».** W45 used it seven times. At most three, in different words.
12. **The region is the edge.** Regional stories (TII, BAREC, SDAIA) got one line each while vendor blogs got
    minutes. Lead with what changes something for people here.
13. **Formal Arabic leaks in.** «بالمقابل», «مقارنة بـ», «الماء», «بشكل متوافق مع» were flagged in W45.
    Use the Ammani table in the style guide.

- **Explain every unfamiliar name the moment it appears (first viewers, 2026-11-15).** A technical friend could not
  follow «Rubin» or «Daytona». Any product, company or term a non-specialist would not know gets a few plain words
  right there: «Daytona, a company that runs code sandboxes for AI agents». One short clause, not a lecture; names
  everyone knows (OpenAI, Google, NVIDIA) need none. If a story needs more than three such names, drop the least
  important ones instead of explaining them all.

- **The first minute decides the episode (YouTube retention, W45-en, 2026-11-19).** Half the viewers had left by
  0:55 and the steepest drop came at 0:11, inside the opening. So: the first words are the lead story and why it
  matters to someone here, said in the first 20 seconds; no greeting, no channel introduction and no list of
  what's coming before it. The host's one-line introduction comes right after the hook (2026-11-29); after
  the first story comes the episode's theme in one sentence, with no second welcome. Never open with the show's name, the date or "in this episode". The Monday report's "Where viewers
  leave" section checks whether this works; revise this lesson from those numbers.
- **The opening is checked in code (2026-11-26).** W47-en broke the rule above anyway: four stories and two title
  cards in a 75-word cold open, then a welcome with the host's career before the first story, which restated the
  hook. Steepest drop 0:13-0:18; half gone by 1:37. `lint_opening` (pipeline/script_format.py) now flags all four
  for the critic in both languages, and the writer's structure no longer puts the channel intro before the first story.

- **Foreign names: Arabic letters in the script, English in the voice (founder 2026-12-06).** Write the name in Arabic
  letters with the Latin in braces at first mention («أوبن إيه آي{OpenAI}»), then the Arabic alone. The software gives
  the voice the Latin spelling every time. Names the voice still gets wrong go in config/pronunciation.yaml.

- **Thumbnail words: a plain fact of scale, not a metaphor (YouTube's own suggestions on W47-en, founder
  2026-11-23).** W47's thumbnail said "Microsoft Goes Dark". YouTube's suggested wordings for the same episode
  were "Multi-Day Outage", "Days Offline", "Record IPO": each names how long, how big or a record, which makes a
  viewer ask how that happened, and each reads in under half a second on a phone. So: two words where two will
  do; a duration, a size or a record that the script actually states; no metaphor, no figure that is not in the
  script. When the episode has two lead stories, the first thumbnail (A) pairs them with a slash, two words
  each ("Days Offline / Record IPO"): it is drawn on two lines, the second in gold. The second thumbnail (B)
  takes the lead story alone, so YouTube's Test & Compare measures pairing against one story. The colours and
  layout stay as they are (founder).

- **An outage needs a measured impact (founder, 2026-11-24).** Outages are worth covering, but not every one, and
  never by reflex. Before an outage goes in the episode or a Short, the script says who was hit and how many, as a
  source measures it (users, customers, flights, Downdetector reports, hours down for a named service). If no
  source measures it, it is at most one line inside a bigger story, or it is left out. An outage that is days old
  is not breaking. One outage story a week is the default; a second needs a count that makes it bigger than the
  first.

- **One introduction, right after the hook, in the words of the earlier episodes (founder, 2026-11-29).** On
  one day the founder cut a welcome that came after the first story, then a new line («Hi, I'm Wissam Kishek… and
  this is AI This Week») went out in W48-en and he rejected it: "use the one we previously used". So: right after
  the cold-open hook, on camera, the host says «Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've
  spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.» (Arabic: «أهلاً فيكم بـ«أسبوع
  الذكاء الاصطناعي». معكم وسام كِشِّك. صرلي خمسة وعشرين سنة بالبرمجيات المؤسسية، بالشرق الأوسط وتركيا وأفريقيا.»).
  Those words, once. No other greeting and no second introduction anywhere later, the sign-off included.
- **The English edition speaks to the region, not to one country (founder, W48-en, 2026-11-29).** "Any Jordanian
  company selling to Gulf governments" became "any system integrator selling to Gulf governments", and "Jordan
  included" was cut. In English, name the role the viewer holds (system integrator, CIO, bank, telco, regulator),
  and name a country only when the story is about that country.
- **Ask for a like, not a Hype (founder, W48-en, 2026-11-29).** The sign-off asks viewers to like, subscribe and
  comment. The word "Hype" is not used.
- **"First", "biggest", "only": say who says so (founder, W48-en, 2026-11-29).** "The first government assistant
  for all citizens and residents" is the minister's claim, so the script says the minister calls it that. A
  superlative is attributed in the same sentence, or it is left out.


## 2026-11-29 (founder, after W48-en): the host introduction and more of the host
- Supersedes the same day's "no welcome anywhere": the host introduces himself ONCE, right after the cold-open hook,
  on camera ([Face]): «Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise
  software, across the Middle East, Türkiye and Africa.» Never again later, the sign-off included. (The same evening
  he rejected «Hi, I'm Wissam Kishek… and this is AI This Week», which this line said first: the wording is the
  earlier episodes'.)
- Show more of the host: his view («Wissam's take») and the question beats ("So what changes for companies here?",
  the summary's thread) are [Face] shots, not cards or network animation.
- Generic, not national: "system integrators selling to Gulf governments", not "Jordanian companies".
- The call to action is "give it a like, subscribe", not "Hype".

## Official sources only on conflict and security (founder 2026-11-29)
- On war, attacks, defence or security of national infrastructure: say only what an official source said on the
  record (a government, a regulator, the company itself in its own statement). No anonymous-source reporting
  ("people familiar"), no "reportedly", no guesswork, even when a major outlet carries it. If nothing official exists,
  leave the subject out.
- A senior leader's several posts are stated plainly and respectfully (the institutions "share a chairman"), never as
  a hook built on one person ("one man, three seats").
- **Evergreen length and view wording (founder 2026-11-30).** Evergreen explainers have no word cap: the series
  target is a floor, so an episode runs longer when the subject needs it (never padding). In views, "our regulators"
  for the Gulf's regulators is approved wording.
- **The host's own experience (founder 2026-11-30).** Wissam sold software; he did not buy it. Never write views
  in which he buys from or questions vendors ("I ask the vendor…"); frame such checks as "a question worth asking".
- **Royal names (founder 2026-11-30).** Do not name royals (above all Abu Dhabi's) in explainers or charts unless it
  is truly essential to the story. Say what the institution did ("an Abu Dhabi law created…", "Saudi Arabia
  announced HUMAIN"); who chairs a company is rarely the point.
- **No opinion on our region's companies or people (founder 2026-12-24).** The host never praises or criticises a named
  company or person from the Gulf, the Levant or the wider region, in «رأي وسام» / "Wissam's view" either: say what
  they did and who reported it. An opinion on a global company or figure is fine, inside the view only. Pride in the
  region as a whole is fine.
- **No employer line (founder 2026-12-01).** The host is not employed at the moment, so a view opens "This next part
  is my personal view" with no "not my employer's" clause.

## Scripts and Shorts (W51 x10 and council, 2026-12-14)
- **Each story's first sentence after its numbered line is a hook on its own.** It is also the Short's first line. Open on the fact
  («أنثروبيك نشرت تحديث لتقرير المخاطر…»), never on a hand-over («خلّينا نبلّش بالخبر نفسه»، «طيب، والخبر التاني؟»،
  «وهلّأ نروح للاستثمارات»). Hand-overs may close the story before it instead.
- **The "why it matters" line comes within the first ~40 seconds of a story**, so a Short cut from it ends on meaning,
  not on a bare figure. W51's Miami Short ended on «6 تريليون دولار» with nothing after it.
- **A figure stays inside its sentence.** No [Pause] between a sentence and its number («مجموعها [Pause] 6 تريليون»).
  For emphasis, lead with the figure: «6 تريليون دولار: هاي أصول صناديق الخليج السيادية».
- **Two figures side by side need a stated link, or one goes.** The 5 trillion target and the 6 trillion in assets
  sat together, but the source never linked them, and viewers will compare them.
- **Every question the hook asks is answered.** «إذا خطط شركتك مبنية على الموديل الجاي، شو بتعمل؟» needs the plan in the
  body (what to do, in two or three steps), and the close pays it off.
- **Precise verbs.** Postponed is «أجّلت», not «وقّفت»; floated («طرح») is not demanded («طالب»). Say what the
  source says, no stronger (founder 2026-12-14).
- **Attribution travels with the claim, the hook included.** If the body says «بحسب فورتشن», the hook's version of
  the same claim says it too.
- **At most three unfamiliar names per story, each explained in the same sentence.** Drop the rest («الغرفة جابت
  كمان شركة أمريكية بتعمل وكيل برمجة» instead of naming Dealroom and Cognition).
- **The founder confirms the view section before the draft.** A `[DRAFT VIEW: founder to confirm]` block left in
  limits the council and holds the render.
- **Translate meaning, not the English metaphor (founder 2026-12-16).** «فرامل» for "brakes" in the sense of rules
  or guardrails is a literal translation, not Arabic («الثقة ميزة إلنا، مش فرامل علينا» was rejected). Say
  «ضوابط» (or «قيود») for rules on AI, and «عبء» for a burden. «فرامل» stays only for a real car or driving
  analogy («مصنّع السيارة مسؤول عن الفرامل»، «بنزين، بعدين فرامل»).

## Arabic wording (blind test against Jais, 2026-12-16)
- **Say it the way a Jordanian says it, not the way English says it.** An English idiom carried into Arabic loses to
  the plain spoken phrase: "writes big cheques" is «بتدفع مبالغ كبيرة», not «بتكتب شيكات كبيرة». Jais won the lines
  where Claude translated the image instead of the meaning.
- **The everyday word over the formal or accounting term.** "Equity is owners' money" is «رأس المال هو مصاري الملاك»,
  not «حقوق الملكية». Use the term the viewer uses at home; give the formal one only when the story needs it, and
  explain it in the same sentence.
- **Meaning first, in every line** (founder 2026-12-26, W52: "you always need to translate for the meaning, not for the
  literal words"). Before a script is handed over, read each line alone: would someone in Amman say this sentence? If it
  follows the English sentence, rewrite it from the meaning. Check quotes and research findings first; they drift most.
- **Words with a sound-alike.** «السعة» is heard as "the hour", «ماخد» as "did not take", «توقّع» as "expected", «عطى المهمة» as
  "disrupted". Pick another word when the wrong one would change the meaning.
- **No padding.** Cut fillers that add no fact: «باختصار»، «لحالك»، «تبعه» where the line reads without them.
  «بناء بيتك بياخد وقت أطول» beat «لمّا تبني بيتك لحالك، بياخد وقت أطول». The shorter line won every close call.

## Evergreen series (founder 2026-12-21, replaces the 17 December rule)
- **Say what the series is, right after the welcome.** Every evergreen episode, Arabic and English, carries a short
  segment after the host's welcome: the series by name and what it covers; what earlier episodes already covered;
  today's topic; and that the links to each earlier episode, and to the weekly news episodes, are in the description
  below. The founder: "very important for people to hear in the first few seconds". Keep it to about 15 seconds.
- **No episode count.** Never say or show how many episodes the series has ("seven episodes", "5 of 7"): the series
  may grow.
- **Footage inside it.** One on-topic clip among its cards, never three cards in a row.
- **The description keeps the promise.** `publish.series.<SERIES>.released` in `config/settings.yaml` lists the
  released episodes in order with their links; add each episode when it is uploaded. The description then lists the
  earlier ones one by one, with the weekly link (`earlier_lines` in `pipeline/publish/description.py`).
- The 17 December rule (the series named only at the sign-off, never at the start) no longer holds.

## Story handovers (founder 2026-12-19, every episode, Arabic and English)
- **Say out loud that a new story starts, and number it.** Each story opens with a line that names it and its
  number: «الخبر التالت: الاستثمارات، وصناديق الخليج بميامي» / "Story three: investment, and Gulf funds in Miami".
  A soft bridge («وهلّأ نروح للاستثمارات», "Now let's turn to investment") is not enough: watching W51's final, the
  founder could not always tell one story had ended and the next begun.
- **A numbered title card under that line.** `[Visual: title الخبر 3 من 7: صناديق الخليج في ميامي]` /
  `[Visual: title Story 3 of 7: Gulf funds in Miami]`, before any source card or footage.
- **The radar counts its items too:** «أول خبر من السعودية», «تاني خبر», «وتالت خبر» / "First", "Second", "And third".
- **Small words carry the meaning.** Prefer the plain verb the viewer cannot mishear: «بتتعطّل معه», not «بتوقع معه»
  (heard as "sign"); «اللي بيوقّع عقود الشراء», not «فِرَق المشتريات». Check agreement on adjectives after a plural
  («الموديلات السيادية», not «السيادي»).

- **Explain the meaning in simple terms, in every story** (founder 2027-01-01, on every video we produce). Three clip scripts
  said what happened and stopped. After the facts, each story says in everyday words what it means for an ordinary person: who
  is touched and what changes for them, with a small exact comparison when it helps. A term most people do not use gets its
  plain meaning in the same sentence. Someone outside tech should hear it once and be able to retell it.
