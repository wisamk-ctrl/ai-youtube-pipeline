# Voice-first pack · 2026-s2e01-arabic-ai-models-en

9 chunks · about 11.4 min of speech, 20 s of face · ≈ 44 credits (speech ≈ 3/min, 1 minimum per call; Avatar IV ≈ 21/min).

1. Every chunk: `create_speech` with voice `e1412c8894c9462eb3aa8bc8ad1f6e26`, the text exactly as below (keep the break tags).
2. Face chunks also: `create_video_from_avatar` with look `1df5311275d0482cbe916ab841005526` (Professional in blue shirt), `audioUrl` = that chunk's speech URL, Avatar IV, 1080p, landscape.
3. Commit `reviewed/2026-s2e01-arabic-ai-models-en/voice.yaml` (format: `pipeline/video/voicefirst.py`) with every chunk's
   `audio` (and `video` for face chunks), then run weekly-roundup with phase `assemble`, this week.

## 01-face (face, 36 chars)

```
Arabic is a whole region's language.
```

## 02-voice (voice, 196 chars)

```
Yet Qatar's research institute QCRI says it's half a percent of web data. So the region builds its own models, and almost every maker claims first place. By the end, you'll know how to judge them.
```

## 03-face (face, 144 chars)

```
Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.
```

## 04-voice (voice, 2356 chars)

```
Every model you'll meet today tries to solve five problems. Here they are. <break time="0.8s"/> The first problem is data. Large language models, the systems behind chatbots, learn by reading huge amounts of text. The model makers say more than 400 million people speak Arabic. Yet the web offers little Arabic text to learn from. Preslav Nakov of MBZUAI, Abu Dhabi's AI university, says Arabic "has long been underserved in AI development due to limited high-quality data." <break time="0.8s"/> The second problem is that there is no single Arabic. Modern Standard Arabic, or MSA, is the formal language. TII, Abu Dhabi's Technology Innovation Institute, says it is used mainly in writing, education and news. Everyday conversation happens in regional dialects. They are underrepresented in training data. In TII's words, a model trained mainly on MSA "may understand every word of an Emirati sentence while still missing its intended meaning." Third, people mix languages. That's called code-switching. MBZUAI's Haonan Li says Arabic speakers slip "into English or French mid-sentence and back again." <break time="0.8s"/> Egyptian Arabic is often typed in Latin letters, called Arabizi. Fourth, and hardest, is tokenisation. A token is a small piece of text: a word, or part of a word. A tokeniser chops text into those pieces before the model reads them. The AraToken paper says general-purpose tokenisers are trained mostly on English and Latin-script languages. With Arabic, they produce "inflated token sequences." An illustration, not a measurement. Picture a cashier who only stocks big banknotes in one currency. Pay in English, and the bill is settled in a few big notes. Pay in Arabic, and the cashier counts it out in small coins. More pieces, more time, more cost. And less fits in the till. That till is the context window, meaning how much text a model can hold at once. Spelling and diacritics, the small marks that show pronunciation, add more pieces. One study cut tokens per word by 18 percent just by normalising spelling, such as the different ways of writing Alif, the first letter of the alphabet. A 2026 study found models cope with the light marks of everyday text, but fully marked text "leads to substantially increased token fragmentation and degraded performance." Last, measurement. A benchmark is a standard test for models.
```

## 05-voice (voice, 2349 chars)

```
The organisers of the Open Arabic LLM Leaderboard say many early Arabic benchmarks "were direct translations from English." So their second version removed machine-translated tasks. Now to Abu Dhabi, where two teams took two different roads. <break time="0.8s"/> Jais came first. Inception, part of the Abu Dhabi AI group G42, released it as open source on 30 August 2023. Inception built Jais with MBZUAI and with Cerebras, an American AI chipmaker. Jais had 13 billion parameters, the internal settings a model learns, roughly a measure of its size. Early users named at launch included the UAE Ministry of Foreign Affairs, ADNOC, Etihad Airways, First Abu Dhabi Bank and e&. Jais 2 arrived in December 2025. It came in two sizes, 8 billion and 70 billion parameters. It was trained from scratch, built from zero rather than adapted from another company's model. It also has its own Arabic-centric vocabulary of more than 150,000 tokens. That's our cashier, finally stocking the right denominations. Its licence permits commercial use. On AraGen, an Arabic benchmark, the large Jais 2 scores about 71 percent, its model card reports. Qwen, a rival open model of similar size, scores about 63. Llama, another rival open model, scores about 61. The same card shows Jais 2 trailing both on English instruction-following. Jais 3 arrived in October 2026, as a fleet of six open models. The smallest has 900 million parameters. The largest has 375 billion. Every Jais 3 model has a context window of 512,000 tokens, which MBZUAI calls the longest of any Arabic-native model. Falcon took a different road. TII launched Falcon Arabic in May 2025. It is built on the seven-billion-parameter version of Falcon 3. It was trained on native Arabic data, not translations. TII says it matches models up to 10 times its size. Falcon-H1 Arabic followed in January 2026, with up to 34 billion parameters. TII says its context of 256,000 tokens equals roughly 100,000 words. On the Open Arabic LLM Leaderboard, TII says its largest model beats bigger rival open models, including Qwen and Llama. Then in October 2026 came Falcon-Emirati, a seven-billion-parameter model for the Emirati dialect. TII says it scored 84.83 percent on Alyah, an Emirati benchmark. So, broadly, Jais's flagships have been large, while Falcon's Arabic line has focused on efficient sizes.
```

## 06-voice (voice, 2341 chars)

```
TII said in May 2025 that Falcon had over 55 million downloads. Next, Riyadh: from a research lab to a consumer app. ALLaM is developed by the National Center for AI at SDAIA, the Saudi Data and AI Authority. Its paper appeared in July 2024. The idea is to teach a model Arabic as a "second language", training on mixed Arabic and English so it doesn't forget its English. According to the Saudi Press Agency, ALLaM reached businesses through IBM, Microsoft Azure and Qualcomm. In March 2025, SDAIA put the 7B model on Hugging Face, the public hub where AI models are shared. Then, in August 2025, HUMAIN, a Public Investment Fund company, launched HUMAIN Chat. It runs on ALLaM 34B, which builds on SDAIA's earlier models. It takes Arabic speech across dialects, and switches between Arabic and English. And for a bank or a ministry, this is the line to notice. HUMAIN says the service runs entirely on its own infrastructure inside the Kingdom of Saudi Arabia. It says it operates under the PDPL, the Saudi personal data protection law. One difference from the 7B: HUMAIN Chat is a service. As of November 2026, our research found no open release of the 34B model's weights, the trained files anyone can download and run. Now to Doha, and then a few players beyond the three hubs. Fanar is built by QCRI, Qatar's national computing research institute, at Hamad Bin Khalifa University. The first version, described in January 2025, had two models: one trained from scratch, and one that started from Google's open Gemma-2 and kept learning. <break time="0.8s"/> Fanar is a platform, not just a model. It includes an Islamic retrieval system for religious questions, meaning it looks things up in trusted sources before answering. Fanar 2.0 was announced in December 2025, with its technical paper in March 2026. Its core model builds on Gemma 3, Google's open model. QCRI says it was trained on eight times less text than Fanar 1.0. Yet on a standard Arabic knowledge test, the model card reports a jump of more than seven points. The score went from 67.35 to 74.67 percent. The stack adds Fanar-Diwan for classical poetry, Fanar-Sadiq for Islamic content, and FanarGuard, a safety filter. Back in Abu Dhabi, MBZUAI, with G42, released K2 Think in September 2025, a reasoning model that is not Arabic-specific. Global companies compete too.
```

## 07-voice (voice, 2360 chars)

```
In February 2025, Cohere, a Canadian AI company, released Command R7B Arabic, a small model. Cohere says it can run on a MacBook, or even on ordinary processors. For a bank that can't send data out, that matters. But its licence does not allow commercial use. And for Egypt, MBZUAI Paris built Nile-Chat, which reads and writes both Arabic script and Arabizi. Now the question from the start. If almost every maker claims number one, who is actually best? Leaderboards rank models on shared tests. The Open Arabic LLM Leaderboard launched in May 2024, from 2A2I, an Arabic AI research initiative, with TII and Hugging Face. In December 2024, Inception and MBZUAI launched AraGen, which its makers call the first leaderboard for generative tasks in Arabic. Ask the makers, and several of them are number one. In January 2026, TII said Falcon-H1 Arabic leads its leaderboard across sizes. The Jais 2 report claims leading results among the models it evaluated. In October 2026, MBZUAI's large-model lab said Jais 3 leads open models on Arabic agentic tasks. Those are tasks where the AI carries out steps on its own. Most of these scores are self-reported, so check who measured them, and against what. This next part is my personal view, and nothing in it is legal or investment advice. I'll say this once, as an Arabic speaker: I'm proud to see models built in this region that try to understand how we actually talk. But in my years selling software here, I've learned that a headline ranking rarely decides a deal. Fit decides it. Does the model understand the dialect your customers speak? Does the licence allow what you plan to do? And where does your data live? A model that tops a leaderboard but doesn't fit your data rules or your contract terms isn't the best model for you. I'd rather see a team run five candidates on its own documents than read five press releases. <break time="0.8s"/> So here's the question I'll be watching. When a Gulf government or bank chooses its AI, will it pick a home-grown Arabic model? Or a global model that has simply got better at Arabic? I don't think the answer will be the same everywhere. Three things to remember. First, Arabic is hard for AI. There's little data, many dialects, mixed languages, and tokenisers built for English. Second, the region's builders take different roads. Jais's flagships are large.
```

## 08-voice (voice, 420 chars)

```
Falcon focuses on efficient models and dialects. ALLaM teaches Arabic as a second language, and powers HUMAIN Chat. Fanar adapts strong open models and wraps them in a platform. Third, read every "number one" claim carefully. Check who measured it, when, and against whom. And check the licence. Jais, Falcon and K2 all come from Abu Dhabi. Next: the who's who of AI in the UAE, and how G42, TII and MBZUAI fit together.
```

## 09-face (face, 111 chars)

```
If this helped, give the video a like, then subscribe and tell me in the comments which model you'd test first.
```
