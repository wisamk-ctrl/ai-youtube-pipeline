[Face]
Arabic is a whole region's language.
[Visual: number half a per cent | of web data is Arabic, per QCRI]
Yet Qatar's research institute QCRI says it's half a per cent of web data. [Pause]
[Visual: stock people typing Arabic on a laptop keyboard]
So the region builds its own models, and almost every maker claims first place.
[Visual: stock programmer reviewing code on two monitors]
By the end, you'll know how to judge them.

[On-Screen Text: ~0.5% of web data is Arabic (Fanar 2.0 paper, QCRI)]

[Face]
Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Visual: title The series: AI in the Gulf]
This episode is part of the series AI in the Gulf: episodes on who is building AI in our region, and with what money, chips, models and rules.
[Visual: list The series so far | Sovereign AI and data centres | The rules | The UAE and Saudi Arabia | Today: Arabic AI models]
We've already covered sovereign AI and data centres, the rules, and the UAE and Saudi Arabia. Today: Arabic AI models.
[Visual: stock low glide down desert highway into a shimmering mirage]
Links to the earlier episodes are in the description below, one by one, along with a link to our weekly AI news episodes.

[Pause]

[Section: Why Arabic breaks AI]

[Visual: title Part 1 of 6: Why Arabic breaks AI]
Part one: why Arabic breaks AI.

[Visual: title Five problems]
Every model in this episode tries to solve five problems. Here they are. [Pause]

The first problem is data.
[Visual: stock neural network animation, glowing nodes]
Large language models, the systems behind chatbots, learn by reading huge amounts of text. [Pause]
[Visual: number more than 400 million | people speak Arabic, per the model makers]
The model makers say more than 400 million people speak Arabic.
[Visual: stock Arabic text on a laptop screen]
Yet the web offers little Arabic text to learn from. [Pause]
[Visual: photo Preslav Nakov | Preslav Nakov, MBZUAI]
Preslav Nakov of MBZUAI, Abu Dhabi's AI university, says Arabic "has long been underserved in AI development due to limited high-quality data."
[Visual: stock robot hand typing on a laptop keyboard]
A common belief is that a big global model will simply pick up Arabic along the way. [Pause]
[Visual: title The Jais team: Arabic adapted afterward]
The team behind Jais, an Arabic model we'll meet shortly, puts the problem differently. Its own page says most leading models are designed around English, with Arabic adapted afterward.
[Visual: title Built for English, adapted for Arabic]
That gap, between a model built for a language and one adapted to it, runs through this whole episode.

[Pause]

[Visual: stock Arabic street signs in a busy city]
The second problem is that there is no single Arabic.
[Visual: title Modern Standard Arabic (MSA): the formal language]
Modern Standard Arabic, or MSA, is the formal language.
[Visual: stock students writing in a classroom]
TII, Abu Dhabi's Technology Innovation Institute, says it is used mainly in writing, education and news. [Pause]
[Visual: title Everyday speech: regional dialects]
Everyday conversation happens in regional dialects.
[Visual: stock binary data stream animation]
They are underrepresented in training data. [Pause]
[Visual: stock gold Arabic letters dissolving into a point-cloud embedding space]
In TII's words, a model trained mainly on MSA "may understand every word of an Emirati sentence while still missing its intended meaning."

[On-Screen Text: MSA at the centre | Gulf · Levantine · Egyptian · North African]

[Visual: stock two colleagues talking in an office]
Third, people mix languages. That's called code-switching.
[Visual: photo Haonan Li | Haonan Li, MBZUAI]
MBZUAI's Haonan Li says Arabic speakers slip "into English or French mid-sentence and back again." [Pause]
[Visual: stock person texting on a smartphone close-up]
Egyptian Arabic is often typed in Latin letters, called Arabizi.

[Visual: title An illustration: a bank chatbot in Dubai]
Put those two problems together: picture a made-up bank in Dubai with a customer-service chatbot.
[Visual: stock hands typing smartphone]
A customer writes the way she speaks: Emirati dialect, with a few English words dropped in. [Pause]
[Visual: stock glowing sphere of connections, AI model]
A model trained mostly on formal Arabic may read every word, and still miss what she is asking for.
[Visual: title Not a translation problem: a meaning problem]
That is not a translation problem. It's a meaning problem, and it's the one TII describes.

[Visual: title Problem four: tokenisation]
Fourth, and hardest, is tokenisation.
[Visual: generated stream of small glowing blocks flowing into a neural network, dark blue]
A token is a small piece of text: a word, or part of a word.
[Visual: stock code scrolling on a dark computer screen]
A tokeniser chops text into those pieces before the model reads them. [Pause]
[Visual: source a5410441c5]
The AraToken paper says general-purpose tokenisers are trained mostly on English and Latin-script languages. With Arabic, they produce "inflated token sequences."
[Visual: title Morphology: how words are built]
The paper calls Arabic "morphologically rich". Morphology simply means how words are built from smaller parts.
[Visual: title One Arabic word, many fragments]
One Arabic word can carry what English spreads across several words, so a tokeniser built for English breaks it into many fragments.

[Visual: title An illustration, not a measurement]
An illustration, not a measurement. Picture a cashier who only stocks big banknotes in one currency.
[Visual: generated a few large glowing blocks entering a neural network, slow push-in]
Pay in English, and the bill is settled in a few big notes. [Pause]
[Visual: generated a long line of many tiny glowing blocks entering a neural network]
Pay in Arabic, and the cashier counts it out in small coins. More pieces, more time, more cost. [Pause]
[Visual: stock computer memory chips close-up]
And less fits in the till.
[Visual: title The context window]
That till is the context window, meaning how much text a model can hold at once.

[Visual: stock hand writing pen paper]
Spelling and diacritics, the small marks that show pronunciation, add more pieces. [Pause]
[Visual: number 18 per cent | fewer tokens per word from normalising spelling]
One study cut tokens per word by 18 per cent just by normalising spelling, such as the different ways of writing Alif, the first letter of the alphabet.

[On-Screen Text: Normalising spelling: 1.35 → 1.199 tokens per word (AraToken)]

[Visual: stock hands typing keyboard]
The same clean-up also covered Arabic-Indic numerals, the second way digits are written in Arabic text.

[Pause]
[Visual: stock row of glyph tiles extended by gold-picked candidate tile]
A 2026 study found models cope with the light marks of everyday text, but fully marked text "leads to substantially increased token fragmentation and degraded performance."

[Visual: stock programmer running software tests on a laptop]
Last, measurement. A benchmark is a standard test for models. [Pause]
[Visual: source b31387e14d]
The organisers of the Open Arabic LLM Leaderboard say many early Arabic benchmarks "were direct translations from English."
[Visual: title Version two: machine-translated tasks removed]
So their second version removed machine-translated tasks.
[Visual: stock exam paper with multiple choice questions]
Why does that matter? A translated test checks whether a model understands a translation of an English question.
[Visual: stock students sitting a written exam in a hall]
It does not check Arabic as people really write it. [Pause]
[Visual: number about 15,000 | questions from school exams, in Arabic MMLU]
In its place, version two added tests written in Arabic, including Arabic MMLU, about 15,000 questions taken from school exams.
[Visual: title Saturated tests: too easy to tell models apart]
It also dropped "saturated" tests: ones so easy that most models already scored near the top, so they no longer told models apart.

[Section: The UAE's two tracks: Jais and Falcon]

[Visual: title Part 2 of 6: The UAE's two tracks: Jais and Falcon]
Part two: The UAE's two tracks, Jais and Falcon.

[Visual: title Abu Dhabi: two teams, two roads]
Now to Abu Dhabi, where two teams took two different roads. [Pause]

Jais came first. [Pause]
[Visual: stock open source code on a laptop screen]
Inception, part of the Abu Dhabi AI group G42, released it as open source on 30 August 2023.
[Visual: stock silicon wafer close-up]
Inception built Jais with MBZUAI and with Cerebras, an American AI chipmaker. [Pause]
[Visual: title Named after the UAE's highest peak]
The name comes from the UAE's highest peak.
[Visual: title Condor Galaxy 1: G42 and Cerebras]
It was trained on Condor Galaxy 1, a supercomputer built by G42 and Cerebras for training models.
[Visual: number 13 billion | parameters in the first Jais]
Jais had 13 billion parameters, the internal settings a model learns, roughly a measure of its size. [Pause]
[Visual: number 116 billion | Arabic tokens in the first Jais's training data]
It learned from 116 billion Arabic tokens. [Pause]
[Visual: number 279 billion | English tokens in the same training data]
And from 279 billion English tokens, more than twice as many.
[Visual: title An Arabic-first model, still fed mostly English]
That is the data problem from the first chapter, in numbers: even an Arabic-first model needed English to fill its diet.
[Visual: list Early users named at launch | Ministry of Foreign Affairs | ADNOC | Etihad Airways | First Abu Dhabi Bank | e&]
Early users named at launch included the UAE Ministry of Foreign Affairs, ADNOC, Etihad Airways, First Abu Dhabi Bank and e&.

[On-Screen Text: Jais 13B, 30 August 2023 | trained on 116B Arabic + 279B English tokens]

[Visual: title Jais 30B: November 2023]
In November 2023 came Jais 30B, a bigger model.
[Visual: stock programming code on a monitor in a dark office]
This time it also learned from computer code: 50 billion tokens of it, alongside the Arabic and English. [Pause]

[Visual: title 20 open Jais models: 2024]
Then, in the second half of 2024, Inception released a family of 20 open Jais models, Middle East AI News reports. [Pause]
[Visual: number 590 million to 70 billion | parameters across the 2024 Jais family]
They ranged from 590 million to 70 billion parameters.
[Visual: list Why a family of sizes? | Small: cheaper and faster | Large: holds more]
Why so many sizes? A small model is cheaper and faster to run; a large one can hold more. A family lets each buyer pick the trade-off.

[Visual: title Jais 2: December 2025]
Jais 2 arrived in December 2025.
[Visual: number 8 billion and 70 billion | Jais 2 sizes, in parameters]
It came in two sizes, 8 billion and 70 billion parameters.
[Visual: stock GPU servers in a data center]
It was trained from scratch, built from zero rather than adapted from another company's model. [Pause]
[Visual: number more than 150,000 | tokens in Jais 2's Arabic-centric vocabulary]
It also has its own Arabic-centric vocabulary of more than 150,000 tokens.
[Visual: generated many small glowing blocks merging into fewer large blocks, dark blue]
That's our cashier, finally stocking the right denominations. [Pause]
[Visual: stock contract signing at an office desk]
Its licence permits commercial use.
[Visual: title Apache 2.0: a standard open licence]
The licence is Apache 2.0, a standard open licence.
[Visual: list What a company can do | Download the model | Run on its servers | Build products on it]
In practice, a company can download the model, run it on its own servers, and build products on top of it. [Pause]
[Visual: source ecdef8c287]
The makers say the 70-billion model is, to their knowledge, the largest open Arabic-centric model trained from scratch.
[Visual: number up to 2,000 | tokens per second in the Jais chat app]
In their own chat app, on Cerebras hardware, it answers at up to 2,000 tokens per second.

[Pause]
[Visual: number about 71 per cent | large Jais 2 on AraGen, self-reported]
On AraGen, an Arabic benchmark, the large Jais 2 scores about 71 per cent, its model card reports.
[Visual: number about 63 | Qwen on AraGen, per the Jais 2 card]
Qwen, a rival open model of similar size, scores about 63. [Pause]
[Visual: number about 61 | Llama on AraGen, per the Jais 2 card]
Llama, another rival open model, scores about 61.
[Visual: source df5aff1c37]
The same card shows Jais 2 trailing both on English instruction-following.

[On-Screen Text: AraGen (self-reported): Jais-2-70B 70.71% | Qwen2.5-72B 62.58% | Llama-3.3-70B 61.29%]

[Visual: stock open model library, glowing data cubes]
Jais 3 arrived in October 2026, as a fleet of six open models.
[Visual: number 900 million | parameters, smallest Jais 3]
The smallest has 900 million parameters. [Pause]
[Visual: number 375 billion | parameters, largest Jais 3]
The largest has 375 billion. [Pause]
[Visual: number 512,000 tokens | Jais 3 context window]
Every Jais 3 model has a context window of 512,000 tokens, which MBZUAI calls the longest of any Arabic-native model.
[Visual: number 8,192 tokens | Jais 2's context window, per its model card]
For comparison, Jais 2's model card gives it a context window of 8,192 tokens. [Pause]
[Visual: title What changed in Jais 3]
The road changed too.
[Visual: title Jais 3 is built on K2 Horizon]
Jais 3 is not built from zero. It starts from K2 Horizon, a fully open family of models MBZUAI released in September 2026.
[Visual: number 56.4 to 79.6 | average Arabic score at 7B, makers' own tests]
The makers tested the Arabic adaptation on their own set of 24 benchmarks. [Pause] At the seven-billion-parameter size, the average Arabic score rose from 56.4 to 79.6.
[Visual: stock people speaking into a phone in a busy street]
Alongside it comes Jais Speech, which turns spoken Arabic into text, across dialects from 19 Arab countries.

[Visual: stock modern research institute building]
Falcon took a different road.
[Visual: source 50d28daf96]
TII launched Falcon Arabic in May 2025.
[Visual: number seven billion | parameters, the Falcon 3 base]
It is built on the seven-billion-parameter version of Falcon 3. [Pause]
[Visual: title Native Arabic data, not translations]
It was trained on native Arabic data, not translations.
[Visual: number up to 10 times | its size, per TII]
TII says it matches models up to 10 times its size.
[Visual: stock small server rack in an office IT room]
Why chase small? A smaller model needs fewer chips to run, so an organisation can more easily host it on its own machines.
[Visual: title TII Falcon License, based on Apache 2.0]
Falcon's models use TII's own licence, which TII says is based on Apache 2.0, the same open licence family as Jais 2.

[Visual: title Falcon-H1 Arabic: January 2026]
Falcon-H1 Arabic followed in January 2026, with up to 34 billion parameters. [Pause]
[Visual: number 256,000 tokens | roughly 100,000 words]
TII says its context of 256,000 tokens equals roughly 100,000 words. [Pause]
[Visual: stock thick open law book on a walnut lectern, lattice sunlight across pages]
TII says that is enough to take in long legal documents or medical records in one go.
[Visual: title An illustration: a long Arabic contract]
Picture a made-up law firm in Abu Dhabi checking a long Arabic contract: the model can read it whole, rather than in slices.
[Visual: title Hybrid design: Mamba plus Transformer]
TII calls it the first Arabic model with a hybrid design, mixing two model architectures, known as Mamba and Transformer.
[Visual: generated two different glowing circuit structures joining into one, dark blue]
Architecture here means the model's internal blueprint. Falcon-H1 Arabic combines two blueprints in one model.
[Visual: title Gulf · Levantine · North African · Egyptian]
It covers Gulf, Levantine, North African and Egyptian dialects, and TII says it supports 18 languages.
[Visual: title Falcon-H1 Arabic 7B vs Fanar-1-9B and ALLaM 7B]
TII also says its seven-billion model beats Qatar's Fanar-1-9B and ALLaM 7B, two models we'll meet shortly.
[Visual: stock small edge box, 2U server and big GPU chassis on bench]
On the Open Arabic LLM Leaderboard, TII says its largest model beats bigger rival open models, including Qwen and Llama.

[On-Screen Text: Falcon-H1 Arabic 34B: 75.36% OALL average (TII, January 2026)]

[Visual: source 77365a6097]
Then in October 2026 came Falcon-Emirati, a seven-billion-parameter model for the Emirati dialect. [Pause]
[Visual: number 84.83 per cent | Falcon-Emirati on Alyah, per TII]
TII says it scored 84.83 per cent on Alyah, an Emirati benchmark.

[On-Screen Text: Falcon-Emirati: 84.83% on Alyah (TII, October 2026)]

[Visual: title Falcon-ASR and Falcon-OCR-Arabic]
It came with two helpers. Falcon-ASR turns speech into text. Falcon-OCR-Arabic reads Arabic text from images and documents.
[Visual: stock endless archive hall, cyan pulses run toward gold]
Think of a government office with shelves of scanned Arabic forms. Reading the text is the step before any chatbot can use it.

[Visual: title Large versus efficient]
So, broadly, Jais's flagships have been large, while Falcon's Arabic line has focused on efficient sizes.
[Visual: number over 55 million | Falcon downloads, May 2025]
TII said in May 2025 that Falcon had over 55 million downloads.

[Section: Saudi Arabia: ALLaM and HUMAIN Chat]

[Visual: title Part 3 of 6: Saudi Arabia: ALLaM and HUMAIN Chat]
Part three: Saudi Arabia, ALLaM and HUMAIN Chat.

[Visual: title Riyadh: from a research lab to a consumer app]
Next, Riyadh: from a research lab to a consumer app. [Pause]

[Visual: stock research team computers]
ALLaM is developed by the National Center for AI at SDAIA, the Saudi Data and AI Authority.
[Visual: source 14e0232f94]
Its paper appeared in July 2024. [Pause]
[Visual: generated two streams of glowing particles merging into one neural network, dark blue]
The idea is to teach a model Arabic as a "second language", training on mixed Arabic and English so it doesn't forget its English.

[On-Screen Text: ALLaM-7B: 4T English + 1.2T Arabic/English tokens = 5.2T]

[Visual: source 0fbaf8ce67]
The 7B model shows the order. It first learned from 4 trillion English tokens. [Pause]
[Visual: number 1.2 trillion | mixed Arabic and English tokens, ALLaM-7B]
Then it learned from 1.2 trillion tokens of mixed Arabic and English.
[Visual: title Learns Arabic, keeps its English]
Think of a fluent English speaker who moves to Riyadh and learns Arabic on the job, without losing the English.
[Visual: generated small glowing blocks joining a larger set of blocks, dark blue]
The paper calls it vocabulary expansion: adding Arabic tokens to the model's vocabulary. It's the cashier fix again, done a different way.
[Visual: title Preference pairs: two answers, one marked better]
Then came tuning on 260,000 preference pairs. A preference pair is two answers to one question, with a person marking the better one.
[Visual: source 14e0232f94]
The ALLaM paper reports that this kind of careful tuning can beat larger models that had less of it.

[Visual: source b439e14e66]
According to the Saudi Press Agency, ALLaM reached businesses through IBM, Microsoft Azure and Qualcomm. [Pause]
[Visual: stock cloud data center corridor with blue lights]
IBM's watsonx platform came first, then Microsoft's Azure cloud, then Qualcomm's AI Cloud, announced at the LEAP25 technology conference.
[Visual: stock person working laptop office]
For a business, that route matters: it can reach the model through a cloud it already buys from.
[Visual: source b439e14e66]
In March 2025, SDAIA put the 7B model on Hugging Face, the public hub where AI models are shared.

[Visual: source 7cd6885b57]
Then, in August 2025, HUMAIN, Saudi Arabia's national AI company, launched HUMAIN Chat.
[Visual: stock hands holding smartphone]
It runs on ALLaM 34B, which builds on SDAIA's earlier models.
[Visual: stock person speaking to a voice assistant on a smartphone]
It takes Arabic speech across dialects, and switches between Arabic and English.
[Visual: number over 600 | domain experts, per HUMAIN]
HUMAIN says ALLaM 34B was refined with input from over 600 domain experts and 250 evaluators. [Pause]
[Visual: title August 2025: web, iPhone and Android]
At launch in August 2025, it came on the web, iPhone and Android, first in Saudi Arabia, with a regional rollout to follow.

[Pause]

[Visual: stock bank employees working at computers]
And for a bank or a ministry, this is the line to notice.
[Visual: stock data center server racks]
HUMAIN says the service runs entirely on its own infrastructure inside the Kingdom of Saudi Arabia. [Pause]
[Visual: stock data protection padlock animation]
It says it operates under the PDPL, the Saudi personal data protection law. [Pause]
[Visual: stock bead lattice in glass vault beside open lattice sharing gold beads]
One difference from the 7B: HUMAIN Chat is a service.
[Visual: title No open weights for ALLaM 34B]
The sources we checked show no open release of the 34B weights, the trained files anyone can download and run.

[Visual: title An illustration: a ministry in Riyadh]
What does that mean for a ministry in Riyadh? [Pause]
[Visual: stock concrete vault blast door opens onto caged server racks]
With open weights, its own IT team runs the model on its own servers, and decides when it changes.
[Visual: stock person typing a question into a chatbot on a laptop]
With a service, it sends its questions to the provider, who runs the model and updates it.
[Visual: stock secure data center entrance with access card]
HUMAIN's answer to the data question is location: the servers sit inside the Kingdom.

[Section: Qatar's Fanar and the rest of the field]

[Visual: title Part 4 of 6: Qatar's Fanar and the rest of the field]
Part four: Qatar's Fanar and the rest of the field.

[Visual: stock Doha skyline at night]
Now to Doha, and then the rest of the field, from Abu Dhabi and beyond. [Pause]

[Visual: stock university research lab with computers]
Fanar is built by QCRI, Qatar Computing Research Institute, at Hamad Bin Khalifa University. [Pause]
[Visual: source 73a0036d7e]
The first version, released in December 2024 and described in a January 2025 paper, had two models:
[Visual: list Two models | Trained from scratch | Started from Gemma 2]
one trained from scratch, and one that started from Google's open Gemma 2 and kept learning.
[Visual: title Continual training]
That second path is called continual training: taking a finished model and teaching it more, rather than starting from zero.
[Visual: generated a traffic controller of light routing glowing particles into two neural networks, dark blue]
A piece of software called an orchestrator then sends each question to one model or the other.

[Visual: title From scratch, or adapted?]
This is the trade-off behind every model in this episode. [Pause]
[Visual: title From scratch: full control over what it learned]
Building from scratch gives the builder full control over everything the model learned.
[Visual: title Adapting: saves time and computing power]
Adapting a strong open model saves time and computing power, but starts from someone else's choices.
[Visual: title Jais 2, ALLaM 7B: scratch | Fanar 2, Jais 3: adapted]
Jais 2 and ALLaM 7B were built from scratch. Fanar 2 and Jais 3 were adapted from open models.

[Pause]

Fanar is a platform, not just a model.
[Visual: stock curved archive, gold-edged pages fan beside faceted core]
It includes an Islamic retrieval system for religious questions, meaning it looks things up in trusted sources before answering.
[Visual: stock robot shuttle pulls glowing gold bin from storage aisle]
A second retrieval system handles recent events, because a model only knows what it read before its training ended.
[Visual: title Sponsored by Qatar's Ministry of Communications and IT]
The project was sponsored by Qatar's Ministry of Communications and Information Technology, with Google Cloud as technology provider.

[Visual: title World Summit AI, Doha: 9 December 2025]
QCRI unveiled Fanar 2.0 at the World Summit AI in Doha, on 9 December 2025.
[Visual: source 3789e34323]
Its technical paper followed in March 2026.
[Visual: stock neural network layers animation]
Its core model builds on Gemma 3, Google's open model. [Pause]
[Visual: number 256 | NVIDIA H100 chips used to build Fanar 2.0]
The paper says QCRI built it on 256 NVIDIA H100 chips, graphics processors used to train AI models.
[Visual: number eight times less | text than Fanar 1.0, per QCRI]
QCRI says it was trained on eight times less text than Fanar 1.0. [Pause]
[Visual: source ce36e6f326]
Yet on Arabic MMLU, the school-exam test from the first chapter, the model card reports a jump of more than seven points. [Pause]
[Visual: number 67.35 to 74.67 per cent | Fanar 2.0 on an Arabic knowledge test]
The score went from 67.35 to 74.67 per cent. [Pause]
[Visual: title Fanar-Diwan, Fanar-Sadiq, FanarGuard]
The stack adds Fanar-Diwan for classical poetry, Fanar-Sadiq for Islamic content, and FanarGuard, a safety filter.

[On-Screen Text: Fanar-2-27B (from Gemma-3-27B): ArabicMMLU 67.35% → 74.67% | Apache 2.0]

[Visual: number 4,096 to 32,768 tokens | Fanar's context window, version 1 to 2]
Fanar's context window grew eightfold, from 4,096 to 32,768 tokens. [Pause]
[Visual: stock engineers and sales team at a long table, laptops, wall screen of node diagrams, dusk]
And in December 2025, QCRI's executive director said work had begun on Fanar 3.0, due a year later. [Pause]
[Visual: title Fanar 3.0: in progress, some parts live]
As of early December 2026, Fanar's own website lists Fanar 3.0 as in progress, with some parts already live.

[Visual: source f92a739fef]
Back in Abu Dhabi, MBZUAI and G42 released K2 Think in September 2025, a reasoning model that is not Arabic-specific.
[Visual: title K2 Think: strongest in maths, per its paper]
A reasoning model works through a problem step by step before it answers. K2 Think's paper says it is strongest in maths.
[Visual: number 32 billion | parameters in K2 Think, built on Qwen2.5]
It has 32 billion parameters, built on Qwen2.5, and its makers say it matches or beats much larger models.
[Visual: title K2 Think V2: 70 billion parameters]
Its second version, K2 Think V2, has 70 billion parameters. MBZUAI says it is open from start to finish, trained only on data its own institute curated.

[Pause]

[Visual: stock global network connections animation]
Global companies compete too.
[Visual: title Command R7B Arabic: February 2025]
In February 2025, Cohere, a Canadian AI company, released Command R7B Arabic, a small model.
[Visual: source 61867fe2d5]
It has about 8 billion parameters and a context window of 128,000 tokens.
[Visual: stock laptop on a desk running code]
Cohere says it can run on a MacBook, or even on ordinary processors.
[Visual: stock locked server cabinet in a data center]
For a bank that can't send data out, that matters. [Pause]
[Visual: title Not for commercial use]
But its licence does not allow commercial use.
[Visual: title CC-BY-NC: NC means non-commercial]
The licence is CC-BY-NC, and the NC stands for non-commercial.

[Visual: source 5e1013ff79]
And for Egypt, MBZUAI Paris built Nile-Chat, which reads and writes both Arabic script and Arabizi.
[Visual: number 14.4 per cent | Nile-Chat 12B gain on Latin-script tests, per its authors]
Its authors say the largest version, at 12 billion parameters, shows a 14.4 per cent gain over a similar Qwen model on Latin-script tests.
[Visual: stock young people texting on smartphones in Cairo]
It's a reminder that, in practice, "Arabic" means many markets, each with its own way of writing.

[Section: Who is best? Reading the leaderboards]

[Visual: title Part 5 of 6: Who is best? Reading the leaderboards]
Part five: who is best? Reading the leaderboards.

[Visual: title Who is actually best?]
Now the question from the start. If almost every maker claims number one, who is actually best? [Pause]

[Visual: title Leaderboard: models ranked on shared tests]
Leaderboards rank models on shared tests.
[Visual: list Open Arabic LLM Leaderboard | Launched May 2024 | By 2A2I | With TII, Hugging Face]
The Open Arabic LLM Leaderboard launched in May 2024, from 2A2I, an Arabic AI research initiative, with TII and Hugging Face. [Pause]
[Visual: number more than 700 | models submitted in under seven months]
Within seven months, its organisers say, it received more than 700 models from over 180 organisations.
[Visual: title BALSAM Index: SDAIA and the King Salman Global Academy]
In September 2024, SDAIA and the King Salman Global Academy for Arabic Language launched the BALSAM Index.
[Visual: number about 50,000 | questions in the BALSAM Index]
It holds about 1,400 datasets and 50,000 questions.
[Visual: stock AI text generation on a computer screen]
In December 2024, Inception and MBZUAI launched AraGen, which its makers call the first leaderboard for generative tasks in Arabic.
[Visual: stock person writing a long answer by hand on paper]
The difference matters. Many tests are multiple choice. A generative test asks the model to write its own answer, closer to how a chatbot is used.

[On-Screen Text: OALL (May 2024) · BALSAM (SDAIA, Sep 2024) · AraGen (Dec 2024)]

Ask the makers, and several of them are number one.
[Visual: source 0712a1d3a3]
In January 2026, TII said Falcon-H1 Arabic leads the Open Arabic LLM Leaderboard across sizes. [Pause]
[Visual: source ecdef8c287]
The Jais 2 report claims leading results among the models it evaluated.
[Visual: title Jais 3: MBZUAI's own table, October 2026]
In October 2026, MBZUAI's Institute of Foundation Models published its own table, with a small Jais 3 ahead of similar-sized open rivals on Arabic. [Pause]
[Visual: title Most scores are self-reported]
Most of these scores are self-reported, so who measured them, and against what, matters.

[Visual: title How a ranking ages]
Dates matter too, because rankings age fast. [Pause]
[Visual: title TII's comparison: January 2026]
TII's January 2026 comparison put its seven-billion model ahead of Fanar's first version.
[Visual: source ce36e6f326]
Fanar 2.0's model card came out in March 2026, after that comparison was made.
[Visual: title True only against that day's version]
So a "we beat them" claim is only true against the version that existed on the day it was measured.
[Visual: title A ranking answers one narrow question]
A ranking answers one narrow question. Your question as a buyer is usually a different one.

[On-Screen Text: Open: Jais 2, Fanar 2 | Non-commercial: Command R7B Arabic | Service only: HUMAIN Chat]

[On-Screen Text: Wissam's view]

[Visual: stock person working laptop desk]
This next part is my personal view, and nothing in it is legal or investment advice.

[Visual: stock Middle East at night seen from orbit, dawn limb]
I'll say this once, as an Arabic speaker: I'm proud to see models built in this region that try to understand how we actually talk. [Pause]
[Visual: title Fit decides the deal, not the ranking]
But in my years selling software here, I've learned that a headline ranking rarely decides a deal. Fit decides it. [Pause]
[Visual: stock customer service agent with a headset]
Does the model understand the dialect your customers speak?
[Visual: stock tabbed contract under lamp, vendor laptop, Gulf boardroom night]
Does the licence allow what you plan to do?
[Visual: stock rows of servers with blinking lights]
And where does your data live? [Pause]
[Visual: stock IT team meeting in an office]
A model that tops a leaderboard but doesn't fit your data rules or your contract terms isn't the best model for you.
[Visual: stock team testing software on laptops]
I'd rather see a team run five candidates on its own documents than read five press releases. [Pause] So here's the question I'll be watching.
[Visual: stock empty Gulf council chamber, mashrabiya sunlight, glowing display wall]
When a Gulf government or bank chooses its AI, will it pick a home-grown Arabic model? [Pause]
[Visual: stock digital globe with network connections]
Or a global model that has simply got better at Arabic?
[Visual: stock museum relief model of Arabian Peninsula, Gulf capitals linked by light]
I don't think the answer will be the same everywhere.

[Section: The bottom line]

[Visual: title Part 6 of 6: The bottom line]
Part six: the bottom line.

[Visual: title Three things to remember]
Three things to remember.

[Visual: title 1. Arabic is hard for AI]
First, Arabic is hard for AI.
[Visual: stock lines of code on a dark screen]
There's little data, many dialects, mixed languages, and tokenisers built for English. [Pause]

[Visual: title 2. Different roads]
Second, the region's builders take different roads.
[Visual: stock large GPU cluster in a data center]
Jais's flagships are large. Falcon focuses on efficient models and dialects.
[Visual: title ALLaM: Arabic as a second language]
ALLaM teaches Arabic as a second language, and powers HUMAIN Chat.
[Visual: stock cloud platform network animation]
Fanar adapts strong open models and wraps them in a platform. [Pause]

[Visual: title 3. Read every claim carefully]
Third, read every "number one" claim carefully.
[Visual: list Ask of every claim | Who measured it? | When? | Against whom? | What the licence allows]
The useful questions are who measured it, when, against whom, and what the licence allows. [Pause]

[Pause 2s]

[Visual: list From Abu Dhabi | Jais | Falcon | K2]
Jais, Falcon and K2 all come from Abu Dhabi.
[Face]
This episode is part of our series, AI in the Gulf. You'll find the whole series on the channel.
If this helped, give the video a like, then subscribe and tell me in the comments which model you'd test first.
