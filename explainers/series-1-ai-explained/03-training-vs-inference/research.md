# Research: Training versus inference: why running AI costs so much

Episode 03 of series 1, "AI Explained". Researched 2026-11-30. Source ids use the prefix
`03-training-vs-inference-` (shortened to `-NN` below only where noted; every bracket gives the full id).
All facts below come from pages fetched for this episode; see `items.json`.

## Facts

### What training is
1. NVIDIA defines training as the process where a model "learns to perform a specific task by adjusting its weights based on a set of training data", repeated over many iterations [03-training-vs-inference-01].
2. During training the model makes a prediction for each example, compares it with the correct answer (the gap is called the "loss"), and adjusts its internal settings, "often millions or billions of weights", to reduce errors, NVIDIA says [03-training-vs-inference-02].
3. Large language models learn from unstructured data "often requiring trillions of tokens", according to NVIDIA [03-training-vs-inference-02].
4. NVIDIA says pretraining "is typically highly resource-intensive and is performed once to create a base or foundation model"; it compares post-training (fine-tuning) to "job training" after school [03-training-vs-inference-02].
5. Epoch AI estimates the cost to train frontier language models has risen 3.5x per year since 2020, doubling about every seven months; training compute has grown 5x per year [03-training-vs-inference-11].
6. Epoch AI's 2024 study found hardware is 47-67% of the cost of developing a frontier model such as GPT-4 or Gemini Ultra, R&D staff 29-49%, and energy only 2-6% [03-training-vs-inference-10].
7. Epoch AI estimated Gemini Ultra's training needed about 35 megawatts of power, and projected that the largest training runs will cost more than a billion dollars by 2027 if the trend continues [03-training-vs-inference-10].
8. Stanford's AI Index puts training emissions at 588 tons for GPT-3 (2020), 5,184 tons for GPT-4 (2023) and 8,930 tons for Llama 3.1 405B (2024), against 18 tons a year for the average American [03-training-vs-inference-09].

### What inference is
9. NVIDIA defines inference as "the process where a trained AI model generates new outputs by reasoning and making predictions on new data" [03-training-vs-inference-01]; Google calls it "the use of a trained AI model to make predictions or generate text or images" [03-training-vs-inference-07].
10. NVIDIA says the cost of inference is often measured as cost per token, and its core challenge is balancing speed (latency), cost and volume (throughput) [03-training-vs-inference-01].
11. Google says serving AI uses energy not only in the chips doing the work but in idle machines kept ready for traffic spikes, host CPUs and memory, and data-centre cooling and power overhead [03-training-vs-inference-07].
12. Deloitte says asking a model to summarise a document takes "only a tiny fraction" of the compute needed to train it, but billions of such requests add up [03-training-vs-inference-12].
13. Google's newest TPU generation is, for the first time, split into two chips: TPU 8t for training and TPU 8i for inference (May 2026) [03-training-vs-inference-18].

### Why inference now dominates
14. Deloitte predicts inference will be roughly two-thirds of all AI compute in 2026, up from a third in 2023 and half in 2025 [03-training-vs-inference-12].
15. Deloitte predicts the market for inference-optimised chips will exceed US$50 billion in 2026 [03-training-vs-inference-12].
16. Google Research reported that across the three years it studied, machine-learning energy at Google split about three-fifths inference and two-fifths training [03-training-vs-inference-08].
17. Google says it processed 9.7 trillion tokens a month two years before I/O 2026, about 480 trillion a year before, and over 3.2 quadrillion a month by May 2026, a 7x jump in one year [03-training-vs-inference-18].
18. Google says its model APIs process roughly 19 billion tokens per minute (May 2026) [03-training-vs-inference-18].
19. NVIDIA says "reasoning" (test-time scaling) "can require over 100x more compute than a one-shot inference pass" and "moves the compute burden from the training phase to the moment the question is asked" [03-training-vs-inference-02].
20. Deloitte cites estimates that post-training uses 30 times the compute of training the original model, and long thinking more than 100 times the compute of a simple inference [03-training-vs-inference-12].
21. Counterpoint for balance: Epoch AI says "only 30% of OpenAI's compute spending in 2024 was used on inference" [03-training-vs-inference-11].

### Energy use
22. The IEA says data centres used around 415 TWh in 2024, about 1.5% of the world's electricity [03-training-vs-inference-03].
23. In its 2025 Base Case the IEA projects data-centre use doubling to around 945 TWh by 2030, slightly more than Japan's total electricity use today, with AI the most important driver [03-training-vs-inference-03][03-training-vs-inference-04].
24. The IEA's 2026 update projects 485 TWh in 2025 rising to 950 TWh in 2030, about 3% of global electricity; data-centre electricity grew 17% in 2025, and AI-focused data-centre use grew 50% [03-training-vs-inference-05].
25. The IEA says a typical AI-focused data centre uses as much electricity as 100,000 households, and the largest under construction will use 20 times as much [03-training-vs-inference-04].
26. The IEA says energy per AI task has fallen "by at least an order of magnitude annually in recent years", and a simple text query now typically uses less electricity than running a television for the same time [03-training-vs-inference-05].
27. The IEA says video generation, reasoning and agentic tasks "can consume hundreds or thousands of times more energy per query than simple text generation" [03-training-vs-inference-05].
28. Google estimates the median Gemini Apps text prompt (May 2025) used 0.24 Wh, 0.03 gCO2e and 0.26 mL of water, about nine seconds of TV; Google says this was not independently verified [03-training-vs-inference-07].
29. Google says the energy of its median text prompt fell 33x between May 2024 and May 2025 [03-training-vs-inference-07].
30. Epoch AI estimated a typical GPT-4o query at roughly 0.3 Wh (February 2025), but about 2.5 Wh with a 10,000-token input and almost 40 Wh with a 100,000-token input (about 200 pages) [03-training-vs-inference-13].
31. OpenAI's CEO wrote that the average ChatGPT query uses about 0.34 Wh, "about what an oven would use in a little over one second", without publishing a method [03-training-vs-inference-14].
32. Mistral AI's audited lifecycle study puts one 400-token Le Chat answer at 1.14 gCO2e and 45 mL of water, against 20.4 ktCO2e for Mistral Large 2's training footprint (as of January 2025, after 18 months of use) [03-training-vs-inference-15].
33. The Guardian reports the IEA's November 2026 annual report says AI will account for three-quarters of data-centre electricity growth to 2030, and AI data centres will use an extra 350 TWh a year within four years, more than Great Britain's annual use [03-training-vs-inference-06].

### Cost per query trends
34. Stanford's AI Index says the price of a GPT-3.5-level model fell from $20.00 per million tokens (November 2022) to $0.07 (October 2024), more than 280-fold [03-training-vs-inference-09].
35. Epoch AI (March 2025) found prices for a fixed performance level fell 9x to 900x per year depending on the task; GPT-4-level performance on PhD-level science questions got 40x cheaper per year [03-training-vs-inference-16].
36. Epoch AI (September 2026) says the cost of a given level of performance has fallen about 47% per quarter, or 13x per year, since 2023 [03-training-vs-inference-17].
37. Epoch AI's example: a PhD-level science score that cost about 30 cents per question in January 2025 cost $0.0004 per question just under 18 months later, a 725-fold drop [03-training-vs-inference-17].
38. Epoch AI cautions that real users do not switch models often enough to capture all of these savings [03-training-vs-inference-17].

### What it means for a company's budget
39. Google's CEO said in May 2026 that "many companies are already blowing through their annual token budgets, and it's only May", and that top companies process about 1 trillion tokens a day [03-training-vs-inference-18].
40. Deloitte says an enterprise can spend US$300,000 to US$500,000 on an eight-GPU server or US$3 million to US$5 million on a 72-GPU rack for on-premises AI [03-training-vs-inference-12].
41. NVIDIA says lower latency often costs more because it needs more powerful hardware [03-training-vs-inference-01]; Google says serving must include idle capacity kept ready for spikes [03-training-vs-inference-07].
42. Mistral proposes reporting the ratio of total inference impact to total lifecycle impact, so "training phases are amortized, and not wasted" [03-training-vs-inference-15].
43. The IEA says big tech's capital spending passed USD 400 billion in 2025 and is expected to rise another 75% in 2026 [03-training-vs-inference-05]; Google alone expects about $180-190 billion in 2026, up from $31 billion in 2022 [03-training-vs-inference-18].

### Regional facts (uses and buyers only; Gulf data centres are covered in series 2, episode 5)
44. Aramco Digital and Groq announced (September 2024) what they called "the world's largest inferencing data center" in Saudi Arabia, using chips designed for inference and offered "as-a-Service" through Aramco Digital's marketplace nawat [03-training-vs-inference-19].
45. A Groq executive told DCD the Dammam site is "all dedicated to inference, no training whatsoever"; Saudi Arabia committed $1.5 billion to expand it (LEAP, February 2025), supporting SDAIA's Arabic model ALLaM [03-training-vs-inference-20].
46. HUMAIN (a PIF company) is targeting 200 megawatts of Qualcomm AI200/AI250 inference racks from 2026, pitched on performance per total cost of ownership [03-training-vs-inference-21].
47. Emirates NBD will be the first MENA bank to run OpenAI's GPT models on in-country UAE infrastructure, with OpenAI providing "UAE-based inference", for customer engagement, risk and compliance, workflow automation and productivity (October 2026) [03-training-vs-inference-23].
48. Abu Dhabi's government says more than 80 AI projects are running across the emirate, including an Abu Dhabi Customs system that helps officers pick the shipments needing a closer look, as part of its goal to be the world's first AI-native government by 2027 [03-training-vs-inference-22].
49. In Jordan, the digital economy ministry says an AI data-cleansing project processed over 2 million Tawjihi exam records (1985-2004) and linked more than 2.5 million land records; 9,000 government employees were trained in AI by December 2025 [03-training-vs-inference-26].
50. Turkcell and Google Cloud are jointly investing USD 3 billion in Türkiye's first hyperscale cloud region, which will offer AI services and accelerated computing from inside the country [03-training-vs-inference-25].
51. Cassava Technologies is selling GPU and AI services from its NVIDIA-powered "AI Factory" in South Africa to African developers and companies, with plans for Nigeria, Kenya, Egypt and Morocco [03-training-vs-inference-24].

## Conflicts and dates

- **Energy per text query.** Google 0.24 Wh (median Gemini Apps text prompt, May 2025 data, published 2025-08-21) [-07];
  Epoch AI ~0.3 Wh (GPT-4o estimate, 2025-02-07) [-13]; Sam Altman ~0.34 Wh (ChatGPT average, no method; the
  page shows no date) [-14]; the older ~3 Wh figure (de Vries, 2023) is reported by Epoch as an overestimate [-13].
  Google's figure is the newest measured one. All are for simple text, not reasoning, video or agents, which the
  IEA says can be hundreds to thousands of times more [-05]. Say "a fraction of a watt-hour", with the source on screen.
- **Data-centre electricity.** IEA April 2025: 415 TWh (2024) to ~945 TWh (2030) [-03]. IEA April 2026 update:
  485 TWh (2025) to 950 TWh (2030) [-05]. The Guardian (2026-11-19) on the IEA's latest annual report: doubling by 2030,
  AI three-quarters of growth [-06]. The 2026 figures are newest; the projections agree on "roughly doubling by 2030".
- **How much is inference?** Deloitte (prediction, Nov 2025): one-half of AI compute in 2025, two-thirds in 2026 [-12].
  Google Research: three-fifths of Google's ML energy (data from around 2019-2021) [-08]. Epoch AI: only 30% of OpenAI's
  2024 compute *spending* was inference [-11]. These measure different things (compute share, energy share, one
  lab's spending). Frontier labs still spend heavily on training; across the whole market inference is overtaking it.
  The script should say "is overtaking" / "is predicted to be two-thirds", not "is 90%".
- **Price decline rates.** Stanford: 280-fold for GPT-3.5 level, Nov 2022-Oct 2024 [-09]; Epoch 2025: 9x-900x per year [-16];
  Epoch 2026: 13x per year, with other studies at 5-10x (Gundlach et al., March 2026) and 10x (a16z, 2024) [-17].
  Newest: Epoch September 2026. Note Stanford's page calls the Nov 2022 to Oct 2024 span "approximately 18 months";
  it is about 23 months, so quote the dates, not "18 months".
- **Training cost growth.** Epoch 2024: 2.4x per year since 2016 (hardware plus energy of the final run) [-10];
  Epoch trends page: 3.5x per year since 2020 (frontier language models) [-11]. Different windows; the newer page is the trends one.
- **Mistral's 20.4 ktCO2e.** Mistral labels it "the environmental footprint of training Mistral Large 2: as of January
  2025, and after 18 months of usage" [-15]. It is unclear whether it includes 18 months of serving. Quote it exactly
  as Mistral words it, or present it only as "the training-plus-early-use footprint Mistral reported".
- **Changes often:** token volumes (Google), per-token prices and model names (Epoch's GPT-5.6 Luna example), capex
  figures, Deloitte's 2026 prediction (check against actuals when 2026 data appear), and the status of the Groq Dammam
  and HUMAIN-Qualcomm deployments. For an evergreen episode, show these as dated on-screen cards.
- **Dates not shown on the fetched page:** NVIDIA glossaries [-01][-02], Google Research blog [-08] (the paper's PDF
  carries 2022 metadata), Stanford AI Index page [-09] (press coverage dates the report to April 2025), Epoch trends [-11],
  Altman post [-14] (secondary sources date it June 2025). IEA Key Questions date (2026-04-16) is from the PDF metadata.

## Unverified

- AWS has long said inference can be "up to 90%" of machine-learning infrastructure cost; this appeared only in 2020-era
  AWS search snippets, and the current AWS Inferentia page fetched does not say it. Left out.
- Dollar training costs of specific named models (e.g. GPT-4, Gemini Ultra) were not on any fetched page. Left out.
- No survey was fetched giving the share of a typical *enterprise's* AI budget spent on inference versus training or fine-tuning.
- Whether the Groq Dammam site met its token-volume targets, and its status after any later changes at Groq; check before air.
- Whether HUMAIN's 200 MW Qualcomm deployment has actually started in 2026.
- The method behind the 0.34 Wh ChatGPT figure (OpenAI has not published one, per the page itself).
- Energy figures for reasoning or video queries from a named provider (only the IEA's "hundreds or thousands of times" range was sourced).

## Proposed outline

**Working title (searchable, under 60 characters):** "Training vs inference: why running AI costs so much" (51 characters)

**First 15 seconds (promise):** "Building an AI model is a one-off bill. Using it is a bill that never stops, and it's now the bigger one. In twelve minutes you'll know which line in your AI budget is growing and why."

**Chapter 1: Two phases, two bills (training).** What training is in plain words: showing a model examples, checking its
answers, adjusting billions of settings. Done once, very expensive, mostly hardware and staff, very little energy cost.
Facts 1-8.

**Chapter 2: Every question costs something (inference).** What inference is; tokens as the meter; why serving needs spare
machines, cooling and fast chips; why speed costs money. Facts 9-13, 41.

**Chapter 3: The flip: why inference is overtaking training.** Billions of daily requests, Google's token curve, reasoning
models that "think" 100x more per answer, and Google's training-versus-inference chip split. Balance with Epoch's OpenAI
30% figure. Facts 14-21, 39.

**Chapter 4: Energy: tiny per question, huge in total.** IEA data-centre figures; 0.24-0.34 Wh per text prompt; the
33x efficiency gain; but video, reasoning and agents use hundreds to thousands of times more. Mistral's training-versus-answer
footprint. Facts 22-33.

**Chapter 5: Cheaper per token, bigger bill: what it means for your budget.** 280-fold and 13x-per-year price drops vs
token budgets running out by May; on-premises price points; the regional buyers putting money into inference capacity and
in-country inference (Aramco Digital/Groq, HUMAIN, Emirates NBD, Abu Dhabi, Jordan, Turkcell, Cassava). Close with a link
to series 2 episode 5 for the data centres themselves. Facts 34-51.

**Analogy for the hardest idea (why inference ends up costing more than training), not a restaurant:**
Training is medical school: years of expensive study, paid once, to produce one doctor. Inference is every
consultation that doctor then gives. One consultation is cheap, but a busy clinic sees millions of patients, so the
consultations soon cost more than the degree. A reasoning model is the doctor who orders more tests before answering:
better answers, bigger bill per patient. (Alternative for a Gulf audience: training is building the oil field; inference
is the cost of every barrel you lift.)

**On-screen visuals (no third-party video):**
- Two-column card: "Training: once, months, hardware + staff" vs "Inference: every request, forever, per token".
- Animated meter: a question turning into tokens and a token counter ticking (fact 10).
- Line chart: Google's monthly tokens, 9.7 trillion, 480 trillion, 3.2 quadrillion (fact 17), labelled "Google, May 2026".
- Stacked bar: Deloitte's inference share of AI compute, 2023 one-third, 2025 half, 2026 two-thirds (predicted) (fact 14).
- Comparison table: energy per text prompt, Google 0.24 Wh / Epoch 0.3 Wh / OpenAI CEO 0.34 Wh, each with its date (facts 28-31).
- Bar chart: IEA data-centre electricity 2024/2025 to 2030 (facts 22-24), with the Japan comparison.
- Price-drop card: "$20 to $0.07 per million tokens, Nov 2022 to Oct 2024" (fact 34).
- Simple map card of the region's inference buyers and users (Dammam, Riyadh, Dubai, Abu Dhabi, Amman, Istanbul,
  Johannesburg/Cape Town), labelled with the use, not the data centre size (facts 44-51).

**Closing "what to watch next" question:** "If every answer gets cheaper but your company asks a thousand times more
questions, who in your organisation owns the token budget?" Then point to episode 04 (open versus closed models: running
a model yourself versus paying per token) and series 2 episode 5 (the Gulf's data centres).

## Shorts (AI in 30 seconds)

1. **"Train once, pay forever."** Fact: Deloitte predicts inference will be about two-thirds of all AI compute in 2026,
   up from a third in 2023 [03-training-vs-inference-12]. Takeaway: the cost of AI is moving from building models to using them,
   so budget for usage, not just the licence.
2. **"How much power is one AI question?"** Fact: Google says its median Gemini text prompt used 0.24 Wh, about nine seconds
   of TV, and that figure fell 33x in a year [03-training-vs-inference-07]; the IEA says video, reasoning and agent tasks can
   use hundreds or thousands of times more [03-training-vs-inference-05]. Takeaway: a text question is cheap; the new
   heavy tasks are not.
3. **"Cheaper tokens, bigger bills."** Fact: the price of GPT-3.5-level AI fell from $20 to $0.07 per million tokens between
   November 2022 and October 2024 [03-training-vs-inference-09], yet Google's CEO said in May 2026 many companies were
   already "blowing through their annual token budgets" [03-training-vs-inference-18]. Takeaway: falling prices invite
   far more use, so total spend can still rise.
