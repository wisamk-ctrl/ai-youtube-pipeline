Arabic is a whole region's language. Yet Qatar's research institute QCRI says it's half a percent of web data. [Pause] So the region builds its own models, and almost every maker claims first place. By the end, you'll know how to judge them.

[On-Screen Text: ~0.5% of web data is Arabic (Fanar 2.0 paper, QCRI)]

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Pause]

[Section: Why Arabic breaks AI]

Every model you'll meet today tries to solve five problems. Here they are. [Pause]

The first problem is data. Large language models, the systems behind chatbots, learn by reading huge amounts of text. [Pause] The model makers say more than 400 million people speak Arabic. Yet the web offers little Arabic text to learn from. [Pause] Preslav Nakov of MBZUAI, Abu Dhabi's AI university, says Arabic "has long been underserved in AI development due to limited high-quality data."

[Pause]

The second problem is that there is no single Arabic. Modern Standard Arabic, or MSA, is the formal language. TII, Abu Dhabi's Technology Innovation Institute, says it is used mainly in writing, education and news. [Pause] Everyday conversation happens in regional dialects. They are underrepresented in training data. [Pause] In TII's words, a model trained mainly on MSA "may understand every word of an Emirati sentence while still missing its intended meaning."

[On-Screen Text: MSA at the centre | Gulf · Levantine · Egyptian · North African]

Third, people mix languages. That's called code-switching. MBZUAI's Haonan Li says Arabic speakers slip "into English or French mid-sentence and back again." [Pause] Egyptian Arabic is often typed in Latin letters, called Arabizi.

Fourth, and hardest, is tokenisation. A token is a small piece of text: a word, or part of a word. A tokeniser chops text into those pieces before the model reads them. [Pause] The AraToken paper says general-purpose tokenisers are trained mostly on English and Latin-script languages. With Arabic, they produce "inflated token sequences."

An illustration, not a measurement. Picture a cashier who only stocks big banknotes in one currency. Pay in English, and the bill is settled in a few big notes. [Pause] Pay in Arabic, and the cashier counts it out in small coins. More pieces, more time, more cost. [Pause] And less fits in the till. That till is the context window, meaning how much text a model can hold at once.

Spelling and diacritics, the small marks that show pronunciation, add more pieces. [Pause] One study cut tokens per word by 18 percent just by normalising spelling, such as the different ways of writing Alif, the first letter of the alphabet.

[On-Screen Text: Normalising spelling: 1.35 → 1.199 tokens per word (AraToken)]

[Pause] A 2026 study found models cope with the light marks of everyday text, but fully marked text "leads to substantially increased token fragmentation and degraded performance."

Last, measurement. A benchmark is a standard test for models. [Pause] The organisers of the Open Arabic LLM Leaderboard say many early Arabic benchmarks "were direct translations from English." So their second version removed machine-translated tasks.

[Section: The UAE's two tracks: Jais and Falcon]

Now to Abu Dhabi, where two teams took two different roads. [Pause]

Jais came first. [Pause] Inception, part of the Abu Dhabi AI group G42, released it as open source on 30 August 2023. Inception built Jais with MBZUAI and with Cerebras, an American AI chipmaker. [Pause] Jais had 13 billion parameters, the internal settings a model learns, roughly a measure of its size. [Pause] Early users named at launch included the UAE Ministry of Foreign Affairs, ADNOC, Etihad Airways, First Abu Dhabi Bank and e&.

[On-Screen Text: Jais 13B, 30 August 2023 | trained on 116B Arabic + 279B English tokens]

Jais 2 arrived in December 2025. It came in two sizes, 8 billion and 70 billion parameters. It was trained from scratch, built from zero rather than adapted from another company's model. [Pause] It also has its own Arabic-centric vocabulary of more than 150,000 tokens. That's our cashier, finally stocking the right denominations. [Pause] Its licence permits commercial use.

[Pause] On AraGen, an Arabic benchmark, the large Jais 2 scores about 71 percent, its model card reports. Qwen, a rival open model of similar size, scores about 63. [Pause] Llama, another rival open model, scores about 61. The same card shows Jais 2 trailing both on English instruction-following.

[On-Screen Text: AraGen (self-reported): Jais-2-70B 70.71% | Qwen2.5-72B 62.58% | Llama-3.3-70B 61.29%]

Jais 3 arrived in October 2026, as a fleet of six open models. The smallest has 900 million parameters. [Pause] The largest has 375 billion. [Pause] Every Jais 3 model has a context window of 512,000 tokens, which MBZUAI calls the longest of any Arabic-native model.

Falcon took a different road. TII launched Falcon Arabic in May 2025. It is built on the seven-billion-parameter version of Falcon 3. [Pause] It was trained on native Arabic data, not translations. TII says it matches models up to 10 times its size.

Falcon-H1 Arabic followed in January 2026, with up to 34 billion parameters. [Pause] TII says its context of 256,000 tokens equals roughly 100,000 words. [Pause] On the Open Arabic LLM Leaderboard, TII says its largest model beats bigger rival open models, including Qwen and Llama.

[On-Screen Text: Falcon-H1 Arabic 34B: 75.36% OALL average (TII, January 2026)]

Then in October 2026 came Falcon-Emirati, a seven-billion-parameter model for the Emirati dialect. [Pause] TII says it scored 84.83 percent on Alyah, an Emirati benchmark.

[On-Screen Text: Falcon-Emirati: 84.83% on Alyah (TII, October 2026)]

So, broadly, Jais's flagships have been large, while Falcon's Arabic line has focused on efficient sizes. TII said in May 2025 that Falcon had over 55 million downloads.

[Section: Saudi Arabia: ALLaM and HUMAIN Chat]

Next, Riyadh: from a research lab to a consumer app. [Pause]

ALLaM is developed by the National Center for AI at SDAIA, the Saudi Data and AI Authority. Its paper appeared in July 2024. [Pause] The idea is to teach a model Arabic as a "second language", training on mixed Arabic and English so it doesn't forget its English.

[On-Screen Text: ALLaM-7B: 4T English + 1.2T Arabic/English tokens = 5.2T]

According to the Saudi Press Agency, ALLaM reached businesses through IBM, Microsoft Azure and Qualcomm. [Pause] In March 2025, SDAIA put the 7B model on Hugging Face, the public hub where AI models are shared.

Then, in August 2025, HUMAIN, a Public Investment Fund company, launched HUMAIN Chat. It runs on ALLaM 34B, which builds on SDAIA's earlier models. It takes Arabic speech across dialects, and switches between Arabic and English.

[Pause]

And for a bank or a ministry, this is the line to notice. HUMAIN says the service runs entirely on its own infrastructure inside the Kingdom of Saudi Arabia. [Pause] It says it operates under the PDPL, the Saudi personal data protection law. [Pause] One difference from the 7B: HUMAIN Chat is a service. As of November 2026, our research found no open release of the 34B model's weights, the trained files anyone can download and run.

[Section: Qatar's Fanar and the rest of the field]

Now to Doha, and then a few players beyond the three hubs. [Pause]

Fanar is built by QCRI, Qatar's national computing research institute, at Hamad Bin Khalifa University. [Pause] The first version, described in January 2025, had two models: one trained from scratch, and one that started from Google's open Gemma-2 and kept learning.

[Pause]

Fanar is a platform, not just a model. It includes an Islamic retrieval system for religious questions, meaning it looks things up in trusted sources before answering.

Fanar 2.0 was announced in December 2025, with its technical paper in March 2026. Its core model builds on Gemma 3, Google's open model. [Pause] QCRI says it was trained on eight times less text than Fanar 1.0. [Pause] Yet on a standard Arabic knowledge test, the model card reports a jump of more than seven points. [Pause] The score went from 67.35 to 74.67 percent. [Pause] The stack adds Fanar-Diwan for classical poetry, Fanar-Sadiq for Islamic content, and FanarGuard, a safety filter.

[On-Screen Text: Fanar-2-27B (from Gemma-3-27B): ArabicMMLU 67.35% → 74.67% | Apache 2.0]

Back in Abu Dhabi, MBZUAI, with G42, released K2 Think in September 2025, a reasoning model that is not Arabic-specific.

[Pause]

Global companies compete too. In February 2025, Cohere, a Canadian AI company, released Command R7B Arabic, a small model. Cohere says it can run on a MacBook, or even on ordinary processors. For a bank that can't send data out, that matters. [Pause] But its licence does not allow commercial use.

And for Egypt, MBZUAI Paris built Nile-Chat, which reads and writes both Arabic script and Arabizi.

[Section: Who is best? Reading the leaderboards]

Now the question from the start. If almost every maker claims number one, who is actually best? [Pause]

Leaderboards rank models on shared tests. The Open Arabic LLM Leaderboard launched in May 2024, from 2A2I, an Arabic AI research initiative, with TII and Hugging Face. [Pause] In December 2024, Inception and MBZUAI launched AraGen, which its makers call the first leaderboard for generative tasks in Arabic.

[On-Screen Text: OALL (May 2024) · BALSAM (SDAIA, Sep 2024) · AraGen (Dec 2024)]

Ask the makers, and several of them are number one. In January 2026, TII said Falcon-H1 Arabic leads its leaderboard across sizes. [Pause] The Jais 2 report claims leading results among the models it evaluated. In October 2026, MBZUAI's large-model lab said Jais 3 leads open models on Arabic agentic tasks. Those are tasks where the AI carries out steps on its own. [Pause] Most of these scores are self-reported, so check who measured them, and against what.

[On-Screen Text: Licences: Jais 2 Apache 2.0 | Falcon: TII Falcon License (Apache-based) | Fanar 2 Apache 2.0 | Command R7B Arabic: non-commercial | HUMAIN Chat: a service, no open weights]

[On-Screen Text: Wissam's view]

This next part is my personal view, not my employer's, and nothing in it is legal or investment advice. [DRAFT VIEW: founder to confirm]

I'll say this once, as an Arabic speaker: I'm proud to see models built in this region that try to understand how we actually talk. [Pause] But in my years selling software here, I've learned that a headline ranking rarely decides a deal. Fit decides it. [Pause] Does the model understand the dialect your customers speak? Does the licence allow what you plan to do? And where does your data live? [Pause] A model that tops a leaderboard but doesn't fit your data rules or your contract terms isn't the best model for you. I'd rather see a team run five candidates on its own documents than read five press releases. [Pause] So here's the question I'll be watching. When a Gulf government or bank chooses its AI, will it pick a home-grown Arabic model? [Pause] Or a global model that has simply got better at Arabic? I don't think the answer will be the same everywhere.

[Section: The bottom line]

Three things to remember.

First, Arabic is hard for AI. There's little data, many dialects, mixed languages, and tokenisers built for English. [Pause]

Second, the region's builders take different roads. Jais's flagships are large. Falcon focuses on efficient models and dialects. ALLaM teaches Arabic as a second language, and powers HUMAIN Chat. Fanar adapts strong open models and wraps them in a platform. [Pause]

Third, read every "number one" claim carefully. Check who measured it, when, and against whom. And check the licence. [Pause]

[Pause 2s]

Jais, Falcon and K2 all come from Abu Dhabi. Next: the who's who of AI in the UAE, and how G42, TII and MBZUAI fit together. If this helped, give the video a like, then subscribe and tell me in the comments which model you'd test first.
