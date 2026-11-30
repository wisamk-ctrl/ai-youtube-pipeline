# Research: Open versus closed models: what open weights means for a company

Episode slug `04-open-vs-closed-models`, series 1 "AI Explained". Researched 2026-11-30. All facts below come from
pages fetched on that date; source ids refer to `items.json`. Licences are **described, not advised on**: the
episode should say what a licence's text says and that each company reads its own terms with its own lawyers.

## Facts

### What "weights" and "open" mean
1. The Open Source Initiative (OSI) defines AI weights as "the set of learned parameters that overlay the model architecture to produce an output from a given input" [04-open-vs-closed-models-01]
2. Under the OSI's Open Source AI Definition 1.0 (October 2024), an open source AI must let anyone use it for any purpose without asking permission, study how it works, modify it, and share it [04-open-vs-closed-models-01]
3. The OSI says that to count as open source, a model must come with three things: detailed information about its training data, the complete code used to train and run it, and the weights [04-open-vs-closed-models-01]
4. MBZUAI says most "open" AI models "stop at releasing weights", while its K2 Think release includes training data, weights and deployment code [04-open-vs-closed-models-19]
5. MBZUAI's own comparison chart separates models that are "only open weight" from those that are "fully open source" [04-open-vs-closed-models-20]
6. The OSI says Meta's Llama 3.x licences "continue to fail the Open Source Definition", including the freedom to use the model for any purpose; the OSI calls this "open washing" (the OSI's opinion, attributed) [04-open-vs-closed-models-02]
7. Cohere labels its Command R+ 08-2024 an "open weights research release": the 104-billion-parameter weights are downloadable, under a non-commercial licence [04-open-vs-closed-models-07]
8. OpenAI, best known for closed models, released two "open-weight" models, gpt-oss-120b and gpt-oss-20b, in August 2025 [04-open-vs-closed-models-08]

### The licence spectrum (described, not advised)
9. The Apache License 2.0 (January 2004) grants a "perpetual, worldwide, non-exclusive, no-charge, royalty-free, irrevocable" copyright licence, plus a patent licence [04-open-vs-closed-models-03]
10. Apache 2.0 provides the work "AS IS", without warranties, and gives no rights to the licensor's trademarks [04-open-vs-closed-models-03]
11. OpenAI releases gpt-oss under Apache 2.0, which it describes as "ideal for experimentation, customization, and commercial deployment" [04-open-vs-closed-models-08]
12. Mistral says most of its open models are under Apache 2.0; certain models use a modified MIT licence under which companies with monthly revenue above $20M USD must get a commercial licence or use Mistral's platform [04-open-vs-closed-models-06]
13. Meta's Llama 3.1 Community License (23 July 2024) is royalty-free but "limited": products with more than 700 million monthly active users must request a licence that Meta "may grant ... in its sole discretion" [04-open-vs-closed-models-04]
14. The Llama 3.1 licence requires "Built with Llama" to be displayed, and any distributed model built using Llama must start its name with "Llama" [04-open-vs-closed-models-04]
15. The Llama 3.1 licence requires use to follow Meta's Acceptable Use Policy, is governed by California law, and lets Meta terminate it on breach [04-open-vs-closed-models-04]
16. The OSI says newer Llama licences exclude "any persons in the European Union" from using the model (the OSI's description) [04-open-vs-closed-models-02]
17. Google's Gemma terms require anyone redistributing Gemma or a model derived from it to pass on Google's use restrictions, and Google reserves the right to restrict usage "remotely or otherwise" if it believes the terms are violated [04-open-vs-closed-models-05]
18. Google's Gemma terms count models trained on Gemma's outputs (distillation) as "Model Derivatives", but Google "claims no rights in Outputs" [04-open-vs-closed-models-05]
19. Cohere's Command R+ 08-2024 weights are under CC-BY-NC, a Creative Commons non-commercial licence, plus Cohere's Acceptable Use Policy [04-open-vs-closed-models-07]
20. The TII Falcon License used for Falcon 3 is "based on the Apache License Version 2.0 ... with a series of modifications", chiefly an Acceptable Use Policy that users must follow "at all times" [04-open-vs-closed-models-16]
21. TII says its Acceptable Use Policy "may be updated from time to time" and users should monitor it, so the rules can change after download [04-open-vs-closed-models-16]

### Running a model on your own servers
22. gpt-oss-120b (117B parameters, 5.1B active) fits on a single 80GB GPU such as an NVIDIA H100 or AMD MI300X, OpenAI says [04-open-vs-closed-models-08]
23. gpt-oss-20b (21B parameters) is aimed at "lower latency, and local or specialized use cases" [04-open-vs-closed-models-08]
24. TII says its Falcon 3 models (1B to 10B parameters) can run on "light infrastructures, including laptops" [04-open-vs-closed-models-15]
25. The US NTIA said in July 2024 that open models "enable users to leverage models without sharing data with third parties, increasing confidentiality and data protection" [04-open-vs-closed-models-09]
26. The NTIA said open models "decentralize AI market control from a few large AI developers" [04-open-vs-closed-models-09]
27. The NTIA also said widely available weights could create risks through misuse, failures of oversight or unclear accountability; it recommended monitoring rather than restricting, after 332 public comments [04-open-vs-closed-models-09]

### The closed side: what vendors offer instead
28. OpenAI says that by default it does not train its models on data from ChatGPT Enterprise, Business, Edu or its API, inputs or outputs [04-open-vs-closed-models-10]
29. OpenAI says it encrypts business data with AES-256 at rest and TLS 1.2+ in transit, and offers customer-held encryption keys and zero data retention on the API for qualifying organisations [04-open-vs-closed-models-10]
30. OpenAI offers data residency (content stored at rest in-region) in ten regions including the United Arab Emirates; in-region GPU inference is offered in the U.S. or Europe [04-open-vs-closed-models-10, 04-open-vs-closed-models-11]
31. OpenAI said in November 2025 it had over 1 million business customers [04-open-vs-closed-models-11]

### Security and regulation
32. Hugging Face warns that pickle, the default format for PyTorch weights, can enable "arbitrary code execution attacks" when a file is loaded, and advises loading models only from users and organisations you trust [04-open-vs-closed-models-12]
33. Hugging Face scans uploaded files but says its scanning "is not 100% foolproof" and that checking safety is the user's responsibility; it points to the safetensors format [04-open-vs-closed-models-12]
34. Under the EU AI Act, providers of general-purpose models released under a free and open-source licence, "without monetisation" and with public weights, may be exempt from some documentation duties, but not from copyright and training-data-summary duties, and never if the model has systemic risk [04-open-vs-closed-models-13]

### Regional open models (brief; series 2 covers them in depth)
35. TII's Falcon-40B was released under Apache 2.0, which TII says allows "commercial use, without any royalties or restrictions" [04-open-vs-closed-models-14]
36. Falcon 3, released 17 December 2024, was trained on 14 trillion tokens and moved to the TII Falcon License [04-open-vs-closed-models-15, 04-open-vs-closed-models-16]
37. Jais-13b-chat, from Inception, MBZUAI and Cerebras, is an Arabic-English model under Apache 2.0; its card lists commercial use, including businesses targeting Arabic-speaking audiences [04-open-vs-closed-models-17]
38. Jais's base model was trained on 116 billion Arabic tokens and 279 billion English tokens [04-open-vs-closed-models-17]
39. Saudi Arabia's SDAIA listed its 7-billion-parameter Arabic model ALLaM on Hugging Face on 6 March 2025, after offering it through IBM watsonx and Microsoft Azure [04-open-vs-closed-models-18]
40. MBZUAI and G42 launched K2 Think (32B parameters) on 9 September 2025, calling it "fully open source", from training data to deployment code [04-open-vs-closed-models-19]
41. MBZUAI says K2 Think V2 (70B parameters) is "100% sovereign and open from pre-training through post-training" [04-open-vs-closed-models-20]
42. Qatar's QCRI built Fanar-1-9B-Instruct by continuing to train Google's open Gemma 2 9B on 1 trillion Arabic, English and code tokens; the card states Apache 2.0 [04-open-vs-closed-models-21]
43. Fanar supports Modern Standard Arabic plus Gulf, Levantine and Egyptian dialects [04-open-vs-closed-models-21]
44. Nigeria's government launched N-ATLAS, an open-source multilingual model, at the UN General Assembly in September 2025; the ministry says Nigeria has over 500 languages [04-open-vs-closed-models-22]
45. N-ATLaS is a fine-tuned Meta Llama-3 8B, released under its own research licence: limited to organisations with up to 1000 active end-users, and commercial use needs a separate agreement [04-open-vs-closed-models-23]
46. In Türkiye, Daily Sabah reports the T3 Foundation and Baykar's open-source Turkish model T3 AI entered beta in July 2025, and TÜBITAK is building another [04-open-vs-closed-models-24]
47. Daily Sabah reports Turkcell and Google Cloud plan hyperscale data centres in Ankara, fully operational by 2028, to keep sensitive data in the country [04-open-vs-closed-models-24]
48. The Central Bank of the UAE and Core42 announced on 25 February 2026 a sovereign financial cloud on "dedicated and isolated infrastructure" for the financial sector [04-open-vs-closed-models-25]
49. The same week, the UAE central bank issued guidelines to licensed financial institutions on responsible use of AI and machine learning, The National reports [04-open-vs-closed-models-25]

## Conflicts and dates
- **Jais fine-tuning data:** the jais-13b-chat card says 4 million Arabic and 6 million English prompt-response pairs in its summary, and 3.8M Arabic and 5.9M English in its training section. Same page, so neither is newer. Use the 116B/279B pretraining figures, or say "millions of", on air [17].
- **"Open source" as a label:** TII (ATRC) calls Falcon 3 "open-source", Nigeria calls N-ATLAS "open-source", and Daily Sabah calls T3 AI "open-source". By the OSI definition, a licence with use restrictions or a user cap does not meet the "any purpose" test. The episode should quote each organisation's own word and set the OSI definition beside it. It must not judge any of them [01, 15, 22, 23, 24].
- **Fanar and Gemma:** Fanar's card states Apache 2.0, and Fanar is continued training of Google's gemma-2-9b. Google's Gemma terms cover "Model Derivatives". How these fit together is a legal question. The episode must not comment on it. If Fanar appears on air, say only "the card states Apache 2.0" [05, 21].
- **NTIA report context:** the NTIA report (30 July 2024) was written under the October 2023 US Executive Order on AI. US policy may have changed since. Present it as "a 2024 US government report", not current US policy [09].
- **Falcon licence changed between generations:** Falcon-40B (2023 card) is plain Apache 2.0. Falcon 3 (December 2024) is the TII Falcon License with an Acceptable Use Policy. The newer one is Falcon 3. Always name the model generation when stating a licence [14, 16].
- **Changes often:** OpenAI's data-residency region list (ten regions as of the fetched pages; the page dated 25 Nov 2025 and the business-data page agree), Mistral's licence list (help page dated 12 Aug 2026), Gemma terms (last modified 1 Apr 2026; Gemma 4 has a separate licence that was not fetched), and the TII and Meta acceptable-use policies, which their licences say can be updated.
- **Approximate dates in items.json:** Apache 2.0 is dated "January 2004" on the page (entered 2004-01-01). The TII Falcon License is "December 2024" (entered 2024-12-01). The N-ATLaS terms are "Effective September 2025" (entered 2025-09-01). Several model cards (Cohere, Jais, Fanar, K2 Think V2) show no reliable original publication date, so `published` is blank.

## Unverified
- Whether Gemma 4's separate licence is Apache 2.0 or Gemma-style custom terms (the page points to it; not fetched).
- Licences of Meta's Llama 4 (the OSI notes the EU exclusion in newer licences but the Llama 4 licence itself was not fetched).
- Which Mistral models fall under the modified MIT licence versus Apache 2.0, and the status of the Mistral Research License (Mistral's docs page returned 404; only third-party summaries were found).
- ALLaM 7B's exact licence (the model card says "Please see the LICENSE file", which was not fetched).
- T3 AI's licence and whether its weights are downloadable (only Daily Sabah's description).
- Kumru (VNGRS, a Turkish model trained from scratch): the Hugging Face card was fetched but states no licence, so it was left out.
- A Gulf, Levant, Türkiye or African bank publicly running an open-weight model on its own servers. None found from an official or reputable source. The CBUAE-Core42 sovereign cloud is about infrastructure and does not name a model.
- Total cost of self-hosting versus API pricing in dollars: no stable primary figure found, and API prices change too often for an evergreen episode.
- Exact publication date of the K2 Think V2 announcement (the page mentions K2-V2 in December 2025 but gives no date of its own).

## Proposed outline
**Working title (58 chars):** Open vs Closed AI Models: What Open Weights Means for You

**First 15 seconds:** "OpenAI, the company behind ChatGPT, now gives some of its models away for anyone to download. So what exactly is it giving away, and what does it mean for your data, your budget and your lawyers?" (facts 8, 11)

**Chapter 1: What is actually being opened (2-3 min).** Weights in plain words; closed means you rent access through someone else's servers. Open weights means you get the file. Open source, by the OSI's definition, means weights plus training data information plus code. The spectrum runs from closed, to open weights, to fully open, with K2 Think as the regional example of fully open. Facts 1-8, 40-41.

**Chapter 2: Read the licence, not the label (3 min).** The spectrum of licences, described: Apache 2.0 (gpt-oss, Falcon-40B, Jais), custom licences with use policies (Llama, Gemma, TII Falcon License), revenue or user thresholds (Llama's 700M MAU, Mistral's $20M a month, N-ATLaS's 1000 users), and non-commercial licences (Cohere CC-BY-NC). Close on the point that the OSI disputes the "open source" label for Llama. Facts 9-21, 35-36, 45. Caveat on screen: "This is not legal advice."

**Chapter 3: Running it yourself (2-3 min).** What on your own servers means: hardware (one 80GB GPU for gpt-oss-120b, laptops for Falcon 3), data never leaving the building (NTIA), and the closed-model answer to the same worry (no training on business data by default, data residency now including the UAE). Facts 22-31.

**Chapter 4: The trade-offs for a regulated company (2-3 min).** Four lines on screen. Data control: open lets you keep data in-house; closed vendors offer contracts and residency. Cost: you buy and run the hardware, or you pay per use. Support: Apache 2.0 comes "AS IS" with no warranty, while a vendor contract comes with a counterparty. Security: downloaded weights can carry code (Hugging Face pickle warning), so get them from trusted sources. Regulation: the EU AI Act treats genuinely open licences differently, and the UAE central bank is building sovereign infrastructure. Facts 10, 25, 28-34, 48-49.

**Chapter 5: The region's open models, in one minute (1 min).** Falcon, Jais, ALLaM, K2 Think, Fanar, N-ATLAS and T3 AI: a map with one line each, then a pointer to the "AI in the Gulf" series for the full story. Facts 35-47.

**Analogy for the hardest idea (weights vs open source):** Weights are like the finished, printed architectural blueprints of a building you can copy and extend. "Fully open source" also hands you the surveyor's soil reports and the engineer's calculations, so you could design the same building yourself. The licence is the planning permit: it says what you are allowed to build with those blueprints and for whom.

**Visuals (own graphics only):**
- A sliding "openness ladder": closed API, then open weights, then open weights plus code, then fully open (data, code, weights), with example logos replaced by plain name cards.
- A licence comparison table: licence name | commercial use? | conditions (attribution, use policy, thresholds) | example models. Quote each licence's own wording only.
- A threshold strip: 1,000 users (N-ATLaS), $20M monthly revenue (Mistral modified MIT), 700M monthly users (Llama 3.1).
- A data-flow diagram: closed model (company, internet, vendor's servers) versus self-hosted model (company servers only).
- A map of regional open models: UAE (Falcon, Jais, K2 Think), Saudi Arabia (ALLaM), Qatar (Fanar), Nigeria (N-ATLAS), Türkiye (T3 AI).
- A "trade-off scorecard" card with four rows: data control, cost, support, security.

**What to watch next question:** "If an open model can now run on a single GPU in your own data centre, which of your company's data would you still be willing to send outside the building?"

## Shorts (AI in 30 seconds)
1. **"OpenAI gave its model away. Here's the catch: there isn't one in the licence."** Fact: gpt-oss-120b is under Apache 2.0, a royalty-free, irrevocable licence, and fits on one 80GB GPU (facts 9, 11, 22). Takeaway: "open weights" can be very permissive, but you still get the file "AS IS", with no warranty and no support line.
2. **"Free to use, unless you're huge."** Fact: Llama 3.1's licence makes companies with more than 700 million monthly users ask Meta for permission; Nigeria's N-ATLaS caps use at 1,000 active users (facts 13, 45). Takeaway: "open" licences come with conditions, so read the thresholds before you build on one.
3. **"Downloading an AI model can run code."** Fact: Hugging Face warns that pickle-format weights can carry "arbitrary code execution attacks" and that its own scan "is not 100% foolproof" (facts 32-33). Takeaway: treat a model file like software from the internet: only from trusted sources, in safer formats.
