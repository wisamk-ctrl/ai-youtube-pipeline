# Research: 02-what-is-an-llm

"What is a large language model? Parameters, tokens and model size". Researched 2026-11-30. 25 sources
(`items.json`), every one fetched on 2026-11-30. Price and context-window figures are as fetched on that date; the
vendors' pages carry no publication date, so on air they should be dated "as of late 2026".

## Facts

### What a model learns from text
1. Google describes a large language model as a system that predicts a token or a sequence of tokens, "sometimes many paragraphs worth" [02-what-is-an-llm-07].
2. Google says LLMs are trained on an enormous amount of text: some tokens are hidden, the model tries to predict them, and its errors guide updates to its parameter values, so it gradually learns patterns and structures in the data [02-what-is-an-llm-07].
3. Google calls LLMs "essentially autocomplete mechanisms that can automatically predict (complete) thousands of tokens", generating probabilities for possible responses to a user's question [02-what-is-an-llm-07].
4. An optional later training step, instruction tuning, improves a model's ability to follow instructions, Google says [02-what-is-an-llm-07].
5. Trendyol's own model card says its model "is primarily designed to predict the next token" and may produce inaccurate or misleading information [02-what-is-an-llm-23].
6. Google lists the problems of using LLMs: they hallucinate, consume enormous computing resources and electricity, and can show bias [02-what-is-an-llm-07].
7. The Transformer, the design behind today's LLMs, was proposed in a 2017 paper as an architecture "based solely on attention mechanisms" that was more parallelizable and faster to train than earlier designs [02-what-is-an-llm-08, 02-what-is-an-llm-07].
8. Google explains self-attention with the sentence "The animal didn't cross the street because it was too tired": the model weighs every other word to decide that "it" means the animal; change "tired" to "wide" and "it" should mean the street [02-what-is-an-llm-07].

### Tokens
9. OpenAI says a token can be a character, part of a word, a whole word or punctuation, and a token count is not the same as a word count [02-what-is-an-llm-01].
10. OpenAI's rule of thumb for English: 1 token is about 4 characters, about three-quarters of a word; 100 tokens is about 75 words [02-what-is-an-llm-01].
11. Google's rule of thumb for Gemini: a token is about 4 characters, and 100 tokens is about 60-80 English words [02-what-is-an-llm-02].
12. Google calls the full set of tokens a model knows its "vocabulary", and splitting text into tokens "tokenization"; long words are split into several tokens [02-what-is-an-llm-02].
13. Images and other non-text inputs are also turned into tokens and counted, Google says [02-what-is-an-llm-02].
14. Meta says Llama 3's tokenizer has a vocabulary of 128K tokens that "encodes language much more efficiently", which improved performance [02-what-is-an-llm-11].
15. Anthropic says its Claude 4.7 and later models use a newer tokenizer that produces about 30% more tokens for the same text, so the same document can cost a different number of tokens on different models [02-what-is-an-llm-04].
16. A NeurIPS 2023 paper found the same text translated into different languages can differ in token length "up to 15 times in some cases", even with tokenizers built for many languages [02-what-is-an-llm-15].
17. The same paper says this makes commercial AI more expensive and slower for some language communities, and lets less of their content fit in the model's context [02-what-is-an-llm-15].
18. Turkcell built a Turkish model on top of Mistral 7B with a tokenizer "specifically extended for Turkish", trained on 5 billion Turkish tokens [02-what-is-an-llm-22].

### Parameters and model size
19. AGBI, reporting Aramco's model, defines parameters as "learnable variables, which it adjusts during training to make predictions or generate outputs" [02-what-is-an-llm-19].
20. GPT-3 (2020) had 175 billion parameters, which its authors said was 10 times more than any previous non-sparse language model [02-what-is-an-llm-09].
21. Google says Transformers contain hundreds of billions or even trillions of parameters, and that research shows Transformers with more parameters consistently outperform those with fewer [02-what-is-an-llm-07].
22. Meta's Llama 3 came in 8B and 70B sizes at launch, with models over 400B parameters still training in April 2024 [02-what-is-an-llm-11].
23. Llama 3 was trained on over 15 trillion tokens, seven times the data used for Llama 2 [02-what-is-an-llm-11].
24. Saudi Aramco's Metabrain AI, launched at LEAP in Riyadh in March 2024, has 250 billion parameters and was trained on 7 trillion data points from the company's 90-year history, Gulf News and AGBI report [02-what-is-an-llm-18, 02-what-is-an-llm-19].
25. At that launch, Aramco said it planned a 1 trillion parameter version by the end of 2024 [02-what-is-an-llm-18, 02-what-is-an-llm-19].
26. The Jais paper (2023) describes a 13-billion-parameter Arabic-centric model that its authors say beat existing open Arabic and multilingual models in Arabic by a sizable margin (Series 2 episode 1 covers Arabic models in depth) [02-what-is-an-llm-16].

### Why size isn't everything
27. The 2022 Chinchilla study (over 400 models trained) found the large models of the time were "significantly undertrained": model size and training data should grow together, doubling the data for every doubling of size [02-what-is-an-llm-10].
28. Chinchilla, with 70B parameters and 4 times more data, outperformed Gopher (280B), GPT-3 (175B) and Megatron-Turing NLG (530B), and was cheaper to run [02-what-is-an-llm-10].
29. Meta found its 8B model kept improving even when trained on about 75 times the data the Chinchilla rule suggested (about 200B tokens versus up to 15T) [02-what-is-an-llm-11].
30. phi-3-mini has 3.8 billion parameters and, its authors say, rivals GPT-3.5 and Mixtral 8x7B on benchmarks while being "small enough to be deployed on a phone" [02-what-is-an-llm-12].
31. Google says its Gemma 3 27B open model needs a single GPU where comparable models need up to 32, and comes in 1B, 4B, 12B and 27B sizes that run on phones, laptops and workstations [02-what-is-an-llm-13].
32. Google and TII both offer "quantized" versions of their models, which reduce model size and computing needs while, Google says, keeping high accuracy [02-what-is-an-llm-13, 02-what-is-an-llm-17].
33. DeepSeek-V3 is a "Mixture-of-Experts" model: it has 671 billion parameters in total, but only 37 billion are used for each token [02-what-is-an-llm-14].
34. Abu Dhabi's Technology Innovation Institute released Falcon 3 in December 2024 in 1B, 3B, 7B and 10B sizes, saying they run on light infrastructure including laptops and a single GPU [02-what-is-an-llm-17].
35. TII says Falcon 3 was trained on 14 trillion tokens, and that Falcon 3-10B led all models under 13 billion parameters on Hugging Face's leaderboard at release [02-what-is-an-llm-17].
36. Lelapa AI's InkubaLM has just 400 million parameters, covers isiZulu, Yoruba, Hausa, Swahili and isiXhosa, and runs on laptops; Lelapa says it beat Llama 3-8B on average on one African-language reasoning test (AfriXNLI), though larger models did better on another (AfriMMLU) [02-what-is-an-llm-20].
37. A 2025 Lelapa and Zindi challenge with over 490 participants from 61 countries shrank InkubaLM by up to 75% while preserving performance; one entrant got it down to 40 million parameters [02-what-is-an-llm-21].
38. Türkiye's Trendyol built an 8-billion-parameter Turkish model on top of Qwen 3-8B for e-commerce tasks such as summarising reviews and enriching product catalogues [02-what-is-an-llm-23].

### Context window
39. Anthropic defines the context window as everything the model can refer to when answering, including its answer: a "working memory", separate from what it learned in training [02-what-is-an-llm-03].
40. Anthropic warns that more context isn't automatically better: as the token count grows, accuracy and recall degrade, which it calls "context rot" [02-what-is-an-llm-03].
41. Everything in a request counts toward the window: instructions, the conversation, attached documents and images, and the model's own output [02-what-is-an-llm-03].
42. As of 30 November 2026, several current Claude models have a 1-million-token context window and others 200,000 tokens [02-what-is-an-llm-03]; Google's Gemma 3 has 128,000 [02-what-is-an-llm-13]; Trendyol's model has 32,000 [02-what-is-an-llm-23].

### How per-token pricing works for a business
43. Google says the cost of a Gemini API call is determined in part by the number of input and output tokens [02-what-is-an-llm-02].
44. Vendors price input and output separately, per million tokens, and output costs more: Anthropic lists Claude Haiku 4.5 at $1 input and $5 output, and Claude Opus 4.1 at $15 and $75 (as of 30 Nov 2026) [02-what-is-an-llm-04].
45. OpenAI's price list on 30 Nov 2026 runs from $0.10 per million input tokens for its most efficient model (GPT-6 Luna) to $8.00 for its most capable (GPT-6.2 Astra), an 80-fold spread; output is $0.50 versus $40.00 [02-what-is-an-llm-05].
46. "Reasoning" or "thinking" tokens are not shown in the answer but are billed as output tokens, so a short answer can cost more than it looks, OpenAI and Google say [02-what-is-an-llm-01, 02-what-is-an-llm-06].
47. Reusing the same long instructions or documents ("prompt caching") is cheaper: Anthropic charges a cache read at 0.1 times the normal input price on most models, and OpenAI lists cheaper "cached input" prices [02-what-is-an-llm-04, 02-what-is-an-llm-05].
48. Non-urgent work sent in batches costs less: Google advertises its Batch API at a 50% cost reduction [02-what-is-an-llm-06].
49. Prices change: Google's Gemini 4 Argon is $2.00 per million input tokens through 30 November 2026 and $4.00 from 1 December 2026; output goes from $10.00 to $20.00 [02-what-is-an-llm-06].
50. Where the model runs can change the price: Anthropic applies a 1.1x multiplier for US-only inference on its newer models [02-what-is-an-llm-04].

### Regional: who is using it
51. On 19 October 2026 Emirates NBD and OpenAI announced that the bank will be the first in MENA to run OpenAI's GPT models on in-country inference infrastructure in the UAE, for customer service, risk and compliance, workflow automation and staff productivity [02-what-is-an-llm-24].
52. Emirates NBD says running the models inside the UAE supports local expectations on data residency, privacy and operational resilience [02-what-is-an-llm-24].
53. On 2 November 2026 CNBC reported OpenAI signed four Abu Dhabi agreements, including deploying its technology across ADNOC's operations and an Abu Dhabi Government initiative to translate policies and regulations into machine-readable form [02-what-is-an-llm-25].

## Conflicts and dates
- **Words per token.** OpenAI: 100 tokens is about 75 English words [02-what-is-an-llm-01]. Google: 100 tokens is about 60-80 English words [02-what-is-an-llm-02]. Both pages were current on 2026-11-30. They agree on "about 4 characters per token". On air: "roughly three-quarters of a word in English", and say it varies by model and language.
- **Same text, different token count.** Anthropic says its newer tokenizer yields about 30% more tokens for the same text [02-what-is-an-llm-04]; the NeurIPS paper finds gaps of up to 15x between languages [02-what-is-an-llm-15]. A price per token is only comparable once you know how many tokens your own documents become on that model.
- **Aramco "data points" vs "tokens".** Gulf News and AGBI (March 2024) say "7 trillion data points" [02-what-is-an-llm-18, 02-what-is-an-llm-19]. Search snippets from other outlets (middleeastainews, aiinarabia, imagine.ai) say "7 trillion tokens"; those pages were not fetched. Use "data points", as the two fetched outlets do.
- **Chinchilla vs Llama 3 on data.** Chinchilla (2022) says grow data in step with size [02-what-is-an-llm-10]; Meta (2024) found small models keep improving far beyond that ratio [02-what-is-an-llm-11]. Not a contradiction: Chinchilla optimises training compute, while Meta trades extra training for a smaller model that is cheaper to run. Present both, with dates.
- **Prices change often.** Every price here is as of 2026-11-30. Google's Gemini 4 Argon prices double on 2026-12-01 [02-what-is-an-llm-06]. For an evergreen episode, use the *structure* (input versus output, cheaper cached and batch work, a wide gap between small and large models) and show any specific price on screen with "as of Nov 2026".
- **Context windows change** with every model release (Claude models at 1M versus 200k [02-what-is-an-llm-03]). Use them as orders of magnitude.
- **Model names** (GPT-6.x, Claude 5.x, Gemini 4) will age quickly. Prefer the dated research facts (GPT-3, Chinchilla, phi-3, Llama 3) for the explanation, and the price lists only for the pricing chapter.
- **Size records age.** GPT-3's "10x larger than any previous" claim was true in 2020 [02-what-is-an-llm-09].

## Unverified
- Whether Aramco ever shipped the planned 1-trillion-parameter Metabrain. Only the March 2024 plan is sourced [02-what-is-an-llm-18, 02-what-is-an-llm-19].
- Parameter counts of today's leading closed models (GPT-6.x, Claude, Gemini 4). The vendors do not publish them on the pages fetched; do not quote a figure.
- How many more tokens Arabic text needs than English on current commercial tokenizers. The 15x figure [02-what-is-an-llm-15] is a maximum across many languages in 2023, not an Arabic figure. Series 2 episode 1 (`01-arabic-ai-models-26`, `-27`) has Arabic tokenization papers. Link to that episode rather than quoting a number here.
- The commercial terms, cost or model sizes of the Emirates NBD and ADNOC deals. None were published in the fetched sources.
- Training cost in dollars for any named model. DeepSeek gives GPU hours (2.788M H800 GPU hours) [02-what-is-an-llm-14], not dollars. Leave that to episode 03 (training versus inference).
- A Levant example (Jordan, Lebanon). None was found in this pass.

## Proposed outline
**Working title:** What Is an LLM? Tokens, Parameters and Size Explained (55 characters)

**First 15 seconds (promise):** "Every AI invoice your company gets is counted in tokens, and every vendor pitch brags about billions of parameters. In eleven minutes you'll know what both words mean, and why the biggest model is often the wrong one to buy."

**Chapter 1: What a language model actually learns (about 2.5 min).** A model reads enormous amounts of text and learns to predict the next piece; Google calls it autocomplete for thousands of words at a time. Instruction tuning turns that predictor into an assistant. Why it can sound right and still be wrong (sets up episode 06). Facts 1-8.

**Chapter 2: Tokens, the unit you pay for (about 2.5 min).** What a token is, the rule of thumb (about 4 characters, three-quarters of a word), and why it differs by language: up to 15x between languages, and Turkcell extending its tokenizer for Turkish. Different models count the same text differently (Anthropic's newer tokenizer: about 30% more tokens). Facts 9-18. Link to Series 2 episode 1 on Arabic.

**Chapter 3: Parameters, and why bigger isn't automatically better (about 3 min).** Parameters are learnable settings adjusted in training. GPT-3's 175B, then Chinchilla's 70B beating 280B and 530B. Aramco's 250B Metabrain as the Gulf's headline number. Then the shift to small and efficient models: phi-3-mini on a phone, Gemma 3 on one GPU, Falcon 3 on a laptop, InkubaLM at 400M parameters for African languages, and Mixture-of-Experts (671B total, 37B used per token). Facts 19-38.

**Chapter 4: The context window, the model's desk (about 1.5 min).** Working memory versus training. Sizes from 32K to 1M tokens. More is not always better ("context rot"), and everything you put in it is billed. Facts 39-42.

**Chapter 5: How per-token pricing works, with a Gulf bank as the example (about 2 min).** Input versus output prices, an 80x spread between a vendor's cheapest and best models, hidden reasoning tokens, caching and batch discounts, prices that change (Gemini doubling on 1 Dec 2026), and location affecting price. Close on Emirates NBD running GPT models in the UAE and Abu Dhabi's government and ADNOC deals: the questions a CIO now asks are which size, where it runs, and the cost per million tokens. Facts 43-53.

**Analogy for the hardest idea (parameters versus context window), not a restaurant:** a seasoned air-traffic controller. Years of training built their instincts: the parameters, fixed before the shift starts. The radar screen in front of them shows only the flights in range right now: the context window. Put too many blips on screen and even a great controller misses one (context rot). And the airport pays per flight handled, not per controller: per-token pricing.

**On-screen visuals (no third-party video):**
- An animated tokenizer: an English sentence splitting into coloured token blocks, next to the same sentence in Turkish and Swahili with more blocks (illustrative; label it "illustrative").
- A "size versus score" chart: Chinchilla 70B against Gopher 280B, GPT-3 175B and MT-NLG 530B [02-what-is-an-llm-10].
- A ladder of model sizes on a log scale: InkubaLM 0.4B, phi-3-mini 3.8B, Falcon 3 10B, Gemma 3 27B, Llama 3 70B, GPT-3 175B, Aramco Metabrain 250B, DeepSeek-V3 671B (37B active).
- A Mixture-of-Experts diagram: a token lighting up only a few "expert" blocks out of many.
- The context window as a desk or radar screen filling up turn by turn, with old items sliding off.
- An invoice-style card: input tokens x price + output tokens x price, with the cached and batch discounts struck through (stamped "prices as of Nov 2026").
- A region map pinning Emirates NBD (Dubai), ADNOC and the Abu Dhabi Government, Aramco (Dhahran/Riyadh), TII Falcon (Abu Dhabi), Turkcell and Trendyol (Türkiye), and Lelapa AI's InkubaLM (Africa).

**What to watch next:** "Now that you know a model is priced per token, why does it cost so much more to *run* AI every day than to build it once? That's the next episode: training versus inference." (Series 1, episode 03.)

## Shorts
1. **"Why the same sentence costs more in some languages."** Fact: the same text can take up to 15 times more tokens in one language than another, even on multilingual tokenizers [02-what-is-an-llm-15]. Takeaway: before you compare AI prices, count the tokens on *your* documents in *your* language.
2. **"The small model that beat the giants."** Fact: in 2022 the 70-billion-parameter Chinchilla model beat models of 175, 280 and 530 billion parameters by training on more data [02-what-is-an-llm-10]. Takeaway: parameter count is a spec, not a score; ask how a model performs on your task.
3. **"Your AI bill, in 30 seconds."** Fact: OpenAI's own price list ranges from $0.10 to $8.00 per million input tokens, an 80-fold spread, and output costs about five times input (Nov 2026) [02-what-is-an-llm-05]. Takeaway: routing simple jobs to small models is often the single biggest saving.
