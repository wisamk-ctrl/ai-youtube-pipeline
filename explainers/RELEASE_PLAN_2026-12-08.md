# Explainer release plan: PROPOSAL for the founder (2026-12-08)

**Nothing here is scheduled.** This is a proposed order and calendar for the 19 evergreen explainers, for the
founder to approve or change. Only AI Agents and RAG carry a `release_at` (proposed in #215); the other 17
`meta.yaml` files have no `release_at` on purpose. No voice or render has been run for the 17: every changed line
below must be voiced with phase `voicelisten` and heard by the founder before a render (CLAUDE.md, 2026-11-30).

## Proposed calendar

Two a week, Tuesday and Thursday at 17:00 Gulf (13:00 UTC); the Sunday slot stays with the weekly episode.
Order: the highest score recorded for the title's searched phrases in `explainers/TITLES_2026-12-07.md`, highest
first; ties go to the episode with the stronger second phrase. The score is the number of YouTube search
suggestions that start with the phrase (at most 20): a sign that people search it, **not a search volume**.

| # | Date | release_at (UTC) | Ep | Title | Search evidence (phrase: score) |
|---|---|---|---|---|---|
| 1 | Thu 10 Dec 2026 | 2026-12-10T13:00:00Z | S1.5 | What Are AI Agents? And What Can They Really Do? | what are ai agents: 20 (already proposed in its meta.yaml) |
| 2 | Tue 15 Dec 2026 | 2026-12-15T13:00:00Z | S1.7 | RAG vs Fine-Tuning Explained: AI on Your Company's Data | rag explained: 20; rag vs fine tuning: 10 (already proposed in its meta.yaml) |
| 3 | Thu 17 Dec 2026 | 2026-12-17T13:00:00Z | S3.4 | How to Write a Company AI Policy: AI Governance Basics | ai policy: 20; ai governance: 20 |
| 4 | Tue 22 Dec 2026 | 2026-12-22T13:00:00Z | S1.2 | What Is an LLM? Large Language Models Explained | what is an llm: 20; large language models explained: 14 |
| 5 | Thu 24 Dec 2026 | 2026-12-24T13:00:00Z | S1.1 | CPU vs GPU vs TPU vs NPU: What's the Difference? | cpu vs gpu: 20; the full title is itself a suggestion |
| 6 | Tue 29 Dec 2026 | 2026-12-29T13:00:00Z | S1.3 | Training vs Inference: Why AI Inference Costs So Much | ai inference: 20; training vs inference: 6 |
| 7 | Thu 31 Dec 2026 | 2026-12-31T13:00:00Z | S2.4 | What Is Sovereign AI? Why the Gulf Wants Its Own | sovereign ai: 20 |
| 8 | Tue 5 Jan 2027 | 2027-01-05T13:00:00Z | S3.1 | AI for Business Leaders: 10 Questions for Any AI Vendor | ai for business: 20 ("ai for business leaders" suggested); vendor questions: 0 |
| 9 | Thu 7 Jan 2027 | 2027-01-07T13:00:00Z | S2.2 | G42, MGX and MBZUAI Explained: Who Runs AI in the UAE? | g42: 19 |
| 10 | Tue 12 Jan 2027 | 2027-01-12T13:00:00Z | S1.6 | AI Hallucinations Explained: Why AI Makes Things Up | ai hallucination: 18; "ai hallucinations explained" suggested |
| 11 | Thu 14 Jan 2027 | 2027-01-14T13:00:00Z | S2.5 | AI Data Centers Explained: The Gulf's Gigawatt Build-Out | ai data center: 18 ("ai data centers explained" suggested); gigawatt data center: 4 |
| 12 | Tue 19 Jan 2027 | 2027-01-19T13:00:00Z | S3.5 | AI and Jobs in the Gulf: What Changes First | ai and jobs: 18; "ai jobs in uae" and "ai jobs in dubai" suggested |
| 13 | Thu 21 Jan 2027 | 2027-01-21T13:00:00Z | S2.6 | AI Regulation in the Gulf: UAE, Saudi and Qatar Explained | ai regulation: 18 |
| 14 | Tue 26 Jan 2027 | 2027-01-26T13:00:00Z | S2.3 | HUMAIN AI Explained: Saudi Arabia's AI Build-Out | humain: 17 ("humain ai", "humain saudi" suggested) |
| 15 | Thu 28 Jan 2027 | 2027-01-28T13:00:00Z | S1.4 | Open Source AI Models Explained: Open vs Closed Weights | open weights: 14; open source ai models: 12 |
| 16 | Tue 2 Feb 2027 | 2027-02-02T13:00:00Z | S3.2 | How Much Does AI Really Cost? AI Pricing Explained | ai pricing: 14; "how much does ai really cost" and "ai pricing explained" suggested |
| 17 | Thu 4 Feb 2027 | 2027-02-04T13:00:00Z | S3.3 | Data Sovereignty vs Data Residency: Where AI Data Lives | data sovereignty: 6; data residency: 2; "data sovereignty vs data residency" suggested |
| 18 | Tue 9 Feb 2027 | 2027-02-09T13:00:00Z | S2.7 | AI in the Middle East: Qatar, Egypt, Türkiye and Beyond | "ai in the middle east" suggested, no score recorded |
| 19 | Thu 11 Feb 2027 | 2027-02-11T13:00:00Z | S2.1 | Arabic AI Models Explained: Jais, Falcon, ALLaM, Fanar | arabic llm: 2; jais ai: 2 |

Founder calls on the calendar:
- **24 and 31 December** fall on Christmas Eve and New Year's Eve. Say if those two slots should be skipped and
  everything after moved one slot later.
- **S3.1** scores 20 for "ai for business", but its own subject (vendor questions) scored 0; it may deserve a later slot.
- **S2.7** has no recorded score, only a suggested phrase, so its place next to last is a judgement.
- The order ignores series order by design; every script below now stands alone.

## Lines changed to make each episode stand alone

Each entry is one line of `script.md`, old then new. A changed line needs its audio made again and heard;
a line marked *removed* needs no new audio. Nothing else in the scripts was touched.

**Shot markers.** Ten `[Visual: ...]` markers changed, all in series 2 and 3. Seven belonged to a line that was
removed and went with it. Two title cards that named an episode on screen were reworded (S2.3 `Who builds and
runs the models`, S2.4 `Saudi Arabia's build-out`). One, S2.5 `Episode 7 covers Qai`, was dropped and its line now
sits under the source shot before it. Every other marker is exactly as it was. Say if any card should come back
in another form.

**Sign-off teasers.** Where the "Next in ..." teaser ran over two sentences (S1.1, S1.3, S1.4, S2.4, S2.7, S3.2),
both went, because the second only set up the next episode.

**meta.yaml.** Series 2 carried an unapproved 2026-11-30 draft with four hashtags and up to ten tags; the new block
(three hashtags, six to nine tags, the LinkedIn post) replaces those two keys. S2.5 uses `#DataCentres` (house
spelling) with "AI data center" among the tags, since the founder kept the US spelling for the title only.

### S1.1 `2026-s1e01-gpu-cpu-tpu-npu-en`
2 line(s) reworded (re-voice), 1 line(s) removed.

- old: Why split one generation into two chips? Training is a long effort of learning from data. Inference is answering a steady stream of questions, quickly and cheaply. Our third episode explains why those two jobs pull chip design in different directions. [Pause] Google says both new chips deliver up to twice the performance per watt of the previous generation, called Ironwood.
  new: Why split one generation into two chips? Training is a long effort of learning from data. Inference is answering a steady stream of questions, quickly and cheaply. [Pause] Google says both new chips deliver up to twice the performance per watt of the previous generation, called Ironwood.

- old: [Pause] Many of these are announced plans. Our series "AI in the Gulf" covers the region's build-out in depth.
  new: [Pause] Many of these are announced plans.

- old: Next in AI Explained: what is a large language model? We'll unpack parameters, tokens and model size, in plain words. Every one of these chips is busy running them.
  new: *(line removed)*

### S1.2 `2026-s1e02-what-is-an-llm-en`
10 line(s) reworded (re-voice), 0 line(s) removed.

- old: Why did the Transformer take over? Its authors said it was more parallelizable, and needed significantly less time to train. Parallel means many calculations at once, which is exactly what the GPUs from our first episode are built for. [Pause] Their English-to-French translation model trained in three and a half days, on eight GPUs.
  new: Why did the Transformer take over? Its authors said it was more parallelizable, and needed significantly less time to train. Parallel means many calculations at once, which is exactly what GPUs, the chips that most AI runs on, are built for. [Pause] Their English-to-French translation model trained in three and a half days, on eight GPUs.

- old: What does this mean for a business? Picture a made-up bank in Riyadh using an assistant to draft replies to customer emails. Every draft is a prediction of what a good reply looks like. [Pause] Most drafts may read well. But the model itself does not check them against the bank's records, so a person or a system still has to. Our episode on hallucinations covers how companies guard against this.
  new: What does this mean for a business? Picture a made-up bank in Riyadh using an assistant to draft replies to customer emails. Every draft is a prediction of what a good reply looks like. [Pause] Most drafts may read well. But the model itself does not check them against the bank's records, so a person or a system still has to.

- old: So is your language one of the expensive ones? [Pause] That 15-times figure is the widest gap across many languages, not an Arabic number. The honest answer is to test your own documents. Our episode on Arabic AI models goes deeper.
  new: So is your language one of the expensive ones? [Pause] That 15-times figure is the widest gap across many languages, not an Arabic number. The honest answer is to test your own documents.

- old: Why train a small model far longer than the rule says? Because training is paid once, while a smaller model is cheaper every time it runs. Our next episode, on training versus inference, unpacks that trade.
  new: Why train a small model far longer than the rule says? Because training is paid once, while a smaller model is cheaper every time it runs.

- old: [Pause] Our region has been building its own models too. For Arabic, a 2023 research paper introduced Jais, an Arabic-centric open model with 13 billion parameters. It was trained on a mix of Arabic and English text, plus code. [Pause] Its authors say it beat existing open Arabic and multilingual models in Arabic, by a sizable margin. Our AI in the Gulf series covers it in depth.
  new: [Pause] Our region has been building its own models too. For Arabic, a 2023 research paper introduced Jais, an Arabic-centric open model with 13 billion parameters. It was trained on a mix of Arabic and English text, plus code. [Pause] Its authors say it beat existing open Arabic and multilingual models in Arabic, by a sizable margin.

- old: TII also offers quantized versions. That means the same model with each number stored in less detail, so it needs less memory and computing. Google does the same with its Gemma models. [Pause] It's the trick from our first episode that helps AI run on a laptop's NPU.
  new: TII also offers quantized versions. That means the same model with each number stored in less detail, so it needs less memory and computing. Google does the same with its Gemma models. [Pause] It's a trick that helps AI run on a laptop's NPU, the chip that takes the core AI maths at low power.

- old: That last part matters. What sits in the window is not learned. When you paste your company's policy into a chat, the model can use it for that answer. It does not permanently learn it. [Pause] Teaching a model your own data is a different job, and our episode on RAG and fine-tuning covers it.
  new: That last part matters. What sits in the window is not learned. When you paste your company's policy into a chat, the model can use it for that answer. It does not permanently learn it. [Pause] Teaching a model your own data is a different job.

- old: [Pause] That brings us to the region. Running a model to get answers is called inference, the subject of our next episode. On 19 October 2026, the bank Emirates NBD and OpenAI made an announcement. [Pause] The bank says it will be the first in the Middle East and North Africa to run GPT models on inference infrastructure inside the UAE.
  new: [Pause] That brings us to the region. Running a model to get answers is called inference. On 19 October 2026, the bank Emirates NBD and OpenAI made an announcement. [Pause] The bank says it will be the first in the Middle East and North Africa to run GPT models on inference infrastructure inside the UAE.

- old: The bank plans to use them for customer service, risk and compliance, workflow automation and staff productivity. It says running inside the UAE supports data residency, privacy and operational resilience. Data residency means keeping data inside a chosen region; our episode on open and closed models covers it.
  new: The bank plans to use them for customer service, risk and compliance, workflow automation and staff productivity. It says running inside the UAE supports data residency, privacy and operational resilience. Data residency means keeping data inside a chosen region.

- old: Next in AI Explained: training versus inference, and why running AI costs so much. If this helped, please like the video, then subscribe and tell me in the comments what you want explained next.
  new: If this helped, please like the video, then subscribe and tell me in the comments what you want explained next.

### S1.3 `2026-s1e03-training-vs-inference-en`
6 line(s) reworded (re-voice), 0 line(s) removed.

- old: The first phase is training. Training is how a model learns. NVIDIA, the AI chipmaker, describes it as a model learning a task by adjusting its "weights" using training data. Weights are the model's internal settings, the parameters from our second episode. Picture a huge panel of tiny dials.
  new: The first phase is training. Training is how a model learns. NVIDIA, the AI chipmaker, describes it as a model learning a task by adjusting its "weights" using training data. Weights are the model's internal settings, also called parameters. Picture a huge panel of tiny dials.

- old: [Pause] Large language models, the kind of AI that reads and writes text, learn from data "often requiring trillions of tokens", NVIDIA says. Tokens, as our second episode explained, are small pieces of text, often a word or part of a word. [Pause] NVIDIA calls this first big stage "pretraining". It says pretraining is "highly resource-intensive" and is done once, to create a base model. A later stage, post-training, adds specialist skills. NVIDIA compares it to job training after school.
  new: [Pause] Large language models, the kind of AI that reads and writes text, learn from data "often requiring trillions of tokens", NVIDIA says. Tokens are small pieces of text, often a word or part of a word. [Pause] NVIDIA calls this first big stage "pretraining". It says pretraining is "highly resource-intensive" and is done once, to create a base model. A later stage, post-training, adds specialist skills. NVIDIA compares it to job training after school.

- old: [Pause] The chip industry has noticed. Google builds its own AI chips, the TPUs from our first episode. Google says its eighth generation, announced in April 2026, is split into two chips for the first time: one for training, and one for inference.
  new: [Pause] The chip industry has noticed. Google builds its own AI chips, called TPUs. Google says its eighth generation, announced in April 2026, is split into two chips for the first time: one for training, and one for inference.

- old: Epoch's middle case helps. A 10,000-token input, a long report, takes about 2.5 watt-hours. [Pause] The pattern is simple: the more text you send, the more the model must process, and the more energy each answer takes. And the IEA says video, reasoning and agents can use hundreds or thousands of times more energy per query. Agents are AI systems that carry out multi-step tasks on their own, the subject of our fifth episode.
  new: Epoch's middle case helps. A 10,000-token input, a long report, takes about 2.5 watt-hours. [Pause] The pattern is simple: the more text you send, the more the model must process, and the more energy each answer takes. And the IEA says video, reasoning and agents can use hundreds or thousands of times more energy per query. Agents are AI systems that carry out multi-step tasks on their own.

- old: [Pause] Running AI on your own premises has a price too. Take a single server with eight GPUs, the chips from our first episode that most AI runs on. Deloitte puts it at 300,000 to 500,000 dollars. [Pause] A full rack of 72 GPUs? Three to five million dollars.
  new: [Pause] Running AI on your own premises has a price too. Take a single server with eight GPUs, the chips that most AI runs on. Deloitte puts it at 300,000 to 500,000 dollars. [Pause] A full rack of 72 GPUs? Three to five million dollars.

- old: Next in AI Explained: open versus closed models. One way to control that running bill is to run the model yourself, and that needs open weights. If this helped, please like the video. Then subscribe, and tell me in the comments how AI is planned where you work.
  new: If this helped, please like the video. Then subscribe, and tell me in the comments how AI is planned where you work.

### S1.4 `2026-s1e04-open-vs-closed-models-en`
9 line(s) reworded (re-voice), 0 line(s) removed.

- old: When an AI model learns, it adjusts billions of internal numbers. Each one is called a parameter, as our second episode explained. Together, they're called the weights.
  new: When an AI model learns, it adjusts billions of internal numbers. Each one is called a parameter. Together, they're called the weights.

- old: Self-hosting means the model runs on hardware you control. The key part is the GPU, the chip from our first episode that does huge numbers of calculations at once.
  new: Self-hosting means the model runs on hardware you control. The key part is the GPU, the chip that does huge numbers of calculations at once.

- old: [Pause] OpenAI's larger open model is called gpt-oss one-twenty-B. Despite the name, it has 117 billion parameters. Only 5.1 billion are active at a time, and it fits on a single 80-gigabyte GPU, OpenAI says. [Pause] That GPU, and the people to run it, is your cost line. Our episode on training and inference has the numbers.
  new: [Pause] OpenAI's larger open model is called gpt-oss one-twenty-B. Despite the name, it has 117 billion parameters. Only 5.1 billion are active at a time, and it fits on a single 80-gigabyte GPU, OpenAI says. [Pause] That GPU, and the people to run it, is your cost line.

- old: What does "active" mean here? It's the Mixture-of-Experts idea from our second episode. For each piece of text it handles, the model uses only 5.1 billion of its parameters. Fewer active parameters means less calculation for every word.
  new: What does "active" mean here? It's an idea called Mixture-of-Experts. For each piece of text it handles, the model uses only 5.1 billion of its parameters. Fewer active parameters means less calculation for every word.

- old: [Pause] Its smaller sibling, gpt-oss-20b, has 21 billion parameters, with 3.6 billion active. OpenAI aims it at "lower latency, and local or specialized use cases." Latency is the wait before an answer arrives. [Pause] OpenAI also says both models can be fine-tuned, meaning trained further on a company's own examples. Our episode on RAG and fine-tuning explains how that works.
  new: [Pause] Its smaller sibling, gpt-oss-20b, has 21 billion parameters, with 3.6 billion active. OpenAI aims it at "lower latency, and local or specialized use cases." Latency is the wait before an answer arrives. [Pause] OpenAI also says both models can be fine-tuned, meaning trained further on a company's own examples.

- old: [Pause] It also offers data residency, meaning your content is stored inside a chosen region. As of late 2025, OpenAI listed 10 regions for storage, including the United Arab Emirates. Running the model itself in-region was then offered only in the US or Europe. [Pause] Since then, the bank Emirates NBD has announced in-country inference with OpenAI in the UAE, as our second episode explains.
  new: [Pause] It also offers data residency, meaning your content is stored inside a chosen region. As of late 2025, OpenAI listed 10 regions for storage, including the United Arab Emirates. Running the model itself in-region was then offered only in the US or Europe. [Pause] Since then, the bank Emirates NBD has announced in-country inference with OpenAI in the UAE. Inference means running a model to get answers.

- old: [Pause] Look inside Jais and you see the balance of languages. Its base model was trained on 116 billion Arabic tokens and 279 billion English ones. A token, as our second episode explained, is a small piece of text. [Pause] So even this Arabic-first model saw more than twice as much English. Its model card lists commercial use, including businesses serving Arabic-speaking audiences.
  new: [Pause] Look inside Jais and you see the balance of languages. Its base model was trained on 116 billion Arabic tokens and 279 billion English ones. A token is a small piece of text. [Pause] So even this Arabic-first model saw more than twice as much English. Its model card lists commercial use, including businesses serving Arabic-speaking audiences.

- old: Labels vary. The licence text is what applies. The full story of these models is in our series "AI in the Gulf."
  new: Labels vary. The licence text is what applies.

- old: Next in AI Explained: AI agents, what they are, and what they can and can't do yet. Once a model runs inside your company, the next step is letting it act. If this helped, please like the video, then subscribe and comment.
  new: If this helped, please like the video, then subscribe and comment.

### S1.6 `2026-s1e06-hallucinations-en`
4 line(s) reworded (re-voice), 0 line(s) removed.

- old: OpenAI, the company behind ChatGPT, defines hallucinations as "plausible but false statements generated by language models." A language model is the engine inside a chatbot, and our second episode explains it. In short, it learns patterns from text, then writes new text.
  new: OpenAI, the company behind ChatGPT, defines hallucinations as "plausible but false statements generated by language models." A language model is the engine inside a chatbot. In short, it learns patterns from text, then writes new text.

- old: OpenAI explains the catch. In pre-training, the first big learning phase from our third episode, the model sees fluent text with no "true" or "false" labels. Spelling and brackets follow patterns, so those errors fade as models grow. [Pause] But a pet's birthday follows no pattern. OpenAI says such rare, one-off facts "cannot be predicted from patterns alone." That is where hallucinations come from.
  new: OpenAI explains the catch. In pre-training, the first big learning phase, the model sees fluent text with no "true" or "false" labels. Spelling and brackets follow patterns, so those errors fade as models grow. [Pause] But a pet's birthday follows no pattern. OpenAI says such rare, one-off facts "cannot be predicted from patterns alone." That is where hallucinations come from.

- old: First, grounding. Google defines it as "the ability to connect model output to verifiable sources of information." One form is RAG, retrieval-augmented generation: the model fetches passages from your own documents, then answers from them. That's handing our sales assistant the catalogue. Our next episode covers RAG in depth.
  new: First, grounding. Google defines it as "the ability to connect model output to verifiable sources of information." One form is RAG, retrieval-augmented generation: the model fetches passages from your own documents, then answers from them. That's handing our sales assistant the catalogue.

- old: Next in AI Explained: RAG and fine-tuning, and how companies make AI use their own data. If this helped, please like the video, then subscribe and tell me in the comments how your organisation checks its AI.
  new: If this helped, please like the video, then subscribe and tell me in the comments how your organisation checks its AI.

### S2.1 `2026-s2e01-arabic-ai-models-en`
1 line(s) reworded (re-voice), 0 line(s) removed.

- old: Next: the who's who of AI in the UAE, and how G42, TII and MBZUAI fit together. If this helped, give the video a like, then subscribe and tell me in the comments which model you'd test first.
  new: If this helped, give the video a like, then subscribe and tell me in the comments which model you'd test first.

### S2.2 `2026-s2e02-uae-ai-whos-who-en`
1 line(s) reworded (re-voice), 2 line(s) removed, 1 shot marker(s) changed or removed.

- old: Episode one of this series covers those models in depth.
  new: *(line removed)*

- shot marker on that line, old: `[Visual: title Episode one: the Arabic AI models]`
  new: *(shot marker removed with its line)*

- old: Megawatts and gigawatts measure electrical power, and AI data centres are now sized by the power they use. Episode five of this series explains them.
  new: Megawatts and gigawatts measure electrical power, and AI data centres are now sized by the power they use.

- old: Next in this series: Saudi Arabia's AI build-out, explained.
  new: *(line removed)*

### S2.3 `2026-s2e03-saudi-ai-buildout-en`
6 line(s) reworded (re-voice), 1 line(s) removed, 2 shot marker(s) changed or removed.

- old: So one authority writes data rules, runs government platforms, and builds Arabic AI. Episode six of this series covers the rules side.
  new: So one authority writes data rules, runs government platforms, and builds Arabic AI.

- old: Episode five of this series looks at the data-centre boom behind these deals. Here are the deals themselves.
  new: *(line removed)*

- shot marker on that line, old: `[Visual: title Episode five: the data centre boom]`
  new: *(shot marker removed with its line)*

- old: Data centre size is measured in power, in megawatts and gigawatts. Episode five explains them; in short, a gigawatt is a thousand megawatts.
  new: Data centre size is measured in power, in megawatts and gigawatts. In short, a gigawatt is a thousand megawatts.

- old: Episode one of this series explains how ALLaM was trained, and compares it with the region's other Arabic models. Here, the question is who builds and runs them. [Pause]
  new: Here, the question is who builds and runs the models. [Pause]

- shot marker on that line, old: `[Visual: title Episode one: the Arabic AI models compared]`
  new: `[Visual: title Who builds and runs the models]`

- old: In the UAE, as episode two showed, several bodies share the work: G42 builds, MGX invests, MBZUAI and TII do research.
  new: In the UAE, several bodies share the work: G42 builds, MGX invests, MBZUAI and TII do research.

- old: The UAE's 5 gigawatt AI campus, which episode five covers, is anchored by Stargate UAE, a 1 gigawatt cluster. [Pause]
  new: The UAE's 5 gigawatt AI campus is anchored by Stargate UAE, a 1 gigawatt cluster. [Pause]

- old: Next in this series: Sovereign AI, and why Gulf states want their own. If this helped, give the video a like, subscribe, and tell me in the comments which number you'd track: chips approved, megawatts live, or paying customers.
  new: If this helped, give the video a like, subscribe, and tell me in the comments which number you'd track: chips approved, megawatts live, or paying customers.

### S2.4 `2026-s2e04-sovereign-ai-en`
2 line(s) reworded (re-voice), 3 line(s) removed, 3 shot marker(s) changed or removed.

- old: Episode five in this series follows how that build is going, and explains what gigawatts mean in practice.
  new: *(line removed)*

- shot marker on that line, old: `[Visual: title Episode 5: the data centre boom]`
  new: *(shot marker removed with its line)*

- old: Its partners include NVIDIA, which plans large AI data centres with it. Episode three covers those deals in detail.
  new: Its partners include NVIDIA, which plans large AI data centres with it.

- shot marker on that line, old: `[Visual: title Episode 3: Saudi Arabia's build-out]`
  new: `[Visual: title Saudi Arabia's build-out]`

- old: Episode seven looks at that deal more closely.
  new: *(line removed)*

- shot marker on that line, old: `[Visual: title Episode 7: beyond the UAE and Saudi Arabia]`
  new: *(shot marker removed with its line)*

- old: In March 2026, AWS said two of its UAE facilities were "directly struck" by drones. Episode five covers what followed, in the UAE and in Bahrain.
  new: In March 2026, AWS said two of its UAE facilities were "directly struck" by drones.

- old: Next in the series: the Gulf's AI data centre boom. What does a five-gigawatt campus actually mean, and what does it take to power it?
  new: *(line removed)*

### S2.5 `2026-s2e05-gulf-data-centres-en`
4 line(s) reworded (re-voice), 1 line(s) removed, 2 shot marker(s) changed or removed.

- old: Episode four in this series explains those export rules.
  new: *(line removed)*

- shot marker on that line, old: `[Visual: title Episode 4: sovereign AI and the export rules]`
  new: *(shot marker removed with its line)*

- old: Episode three covers how those targets have moved since.
  new: Those targets have moved since.

- old: The partner list is long, and episode three goes through it deal by deal. A few matter here.
  new: The partner list is long. A few matter here.

- old: That was in December 2025, and episode seven covers it.
  new: That was in December 2025.

- shot marker on that line, old: `[Visual: title Episode 7 covers Qai]`
  new: *(shot marker removed; the line stays under the source shot before it)*

- old: Next in our AI in the Gulf series: AI rules in the Gulf, and what businesses need to know. If this helped, give the video a like, then subscribe and tell me in the comments: if one building went dark, would your systems keep running?
  new: If this helped, give the video a like, then subscribe and tell me in the comments: if one building went dark, would your systems keep running?

### S2.6 `2026-s2e06-ai-rules-in-the-gulf-en`
1 line(s) reworded (re-voice), 0 line(s) removed.

- old: Next in the series: AI beyond the UAE and Saudi Arabia. If this helped, give the video a like, subscribe, and tell me in the comments which country's rules you want a full episode on.
  new: If this helped, give the video a like, subscribe, and tell me in the comments which country's rules you want a full episode on.

### S2.7 `2026-s2e07-beyond-uae-and-saudi-en`
3 line(s) reworded (re-voice), 1 line(s) removed, 1 shot marker(s) changed or removed.

- old: Episode four touched on it; here is the detail.
  new: Here is the detail.

- old: Episode one of this series explains how Fanar works, and compares it with Jais and Falcon.
  new: *(line removed)*

- shot marker on that line, old: `[Visual: stock text being generated by a language model on a screen]`
  new: *(shot marker removed with its line)*

- old: Episode five explains megawatts; in short, a megawatt measures how much power the computers in a data centre can draw.
  new: In short, a megawatt measures how much power the computers in a data centre can draw.

- old: That's the whole AI in the Gulf series, and every episode is in the playlist. Next, in AI Explained: what GPUs, models and AI agents actually are. If this helped, give the video a like, then subscribe and tell me in the comments which country I should go deeper on.
  new: If this helped, give the video a like, then subscribe and tell me in the comments which country I should go deeper on.

### S3.1 `2026-s3e01-questions-for-ai-vendors-en`
5 line(s) reworded (re-voice), 1 line(s) removed, 1 shot marker(s) changed or removed.

- old: If terms like large language model or hallucination are new, series one explains them.
  new: *(line removed)*

- shot marker on that line, old: `[Visual: stock chatbot conversation on a laptop screen]`
  new: *(shot marker removed with its line)*

- old: Those are two separate questions. Episode 3 of this series covers them in depth; here is the short version.
  new: Those are two separate questions. Here is the short version.

- old: That engine work is inference: the moment the model actually computes an answer, on powerful chips called GPUs, which the next episode explains.
  new: That engine work is inference: the moment the model actually computes an answer, on powerful chips called GPUs.

- old: It named data centres in Dubai and Abu Dhabi. Episode 3 follows the dates. As of December 2026, we found no Microsoft confirmation that it is live.
  new: It named data centres in Dubai and Abu Dhabi. As of December 2026, we found no Microsoft confirmation that it is live.

- old: As of late 2026, OpenAI says data residency comes at no extra cost on Enterprise and Education plans. The next episode goes deep on costs.
  new: As of late 2026, OpenAI says data residency comes at no extra cost on Enterprise and Education plans.

- old: Next in AI for Decision-Makers: what AI really costs, from licences and cloud to people and hidden costs. If this helped, please like the video, then subscribe and tell me in the comments which question you'll ask first.
  new: If this helped, please like the video, then subscribe and tell me in the comments which question you'll ask first.

### S3.2 `2026-s3e02-what-ai-really-costs-en`
3 line(s) reworded (re-voice), 1 line(s) removed.

- old: That usage is often measured in tokens, the small pieces of text AI is billed by. We covered tokens in AI Explained episodes two and three. [Pause] In a 2026 survey by McKinsey, a management consulting firm, about one in five respondents said these running costs limited their AI use.
  new: That usage is often measured in tokens, the small pieces of text AI is billed by. [Pause] In a 2026 survey by McKinsey, a management consulting firm, about one in five respondents said these running costs limited their AI use.

- old: Data residency means where your data is stored, the subject of the next episode; in-region compute means computing power located nearby. [Pause]
  new: Data residency means where your data is stored; in-region compute means computing power located nearby. [Pause]

- old: Shadow AI means staff using AI tools the company never approved. Episode 4 looks at it closely.
  new: Shadow AI means staff using AI tools the company never approved.

- old: Once you know what AI costs, the next question is where your data can legally go. Next in AI for Decision-Makers: data residency, and why where your data lives decides which AI you can use.
  new: *(line removed)*

### S3.3 `2026-s3e03-data-residency-en`
2 line(s) reworded (re-voice), 1 line(s) removed.

- old: These are examples, not a full list. Our earlier episode on AI rules in the Gulf covers the laws themselves.
  new: These are examples, not a full list.

- old: It runs on GPUs, the specialised chips episode 2 explained.
  new: It runs on specialised chips called GPUs.

- old: Next in AI for Decision-Makers: how to write a company AI policy, so your teams know what they can use, and how.
  new: *(line removed)*

### S3.4 `2026-s3e04-company-ai-policy-en`
9 line(s) reworded (re-voice), 0 line(s) removed.

- old: Episode 1 introduced the AI Risk Management Framework from NIST, the US National Institute of Standards and Technology. For a policy, its structure is what counts.
  new: The first is the AI Risk Management Framework from NIST, the US National Institute of Standards and Technology. For a policy, its structure is what counts.

- old: [Pause] Its Generative AI Profile, also covered in episode 1, helps organisations spot the risks that are specific to generative AI.
  new: [Pause] Its Generative AI Profile helps organisations spot the risks that are specific to generative AI.

- old: [Pause] Episode 1 also introduced ISO forty-two thousand and one, from ISO, the International Organization for Standardization. Here is what it means for a policy.
  new: [Pause] The second is ISO forty-two thousand and one, from ISO, the International Organization for Standardization. Here is what it means for a policy.

- old: [Pause] Episode 1 also covered the AI Principles of the OECD, an intergovernmental organisation, and who has signed up to them.
  new: [Pause] The third is the AI Principles of the OECD, an intergovernmental organisation.

- old: [Pause] As episode 1 explained, the EU, the Council of Europe, the US and the UN all use the OECD's definition of an AI system.
  new: [Pause] The EU, the Council of Europe, the US and the UN all use the OECD's definition of an AI system.

- old: Episode 1 drew on the UAE central bank's February 2026 AI guidance for licensed financial institutions to frame vendor questions. Here is what it asks inside a firm.
  new: Take the UAE central bank's February 2026 AI guidance for licensed financial institutions. Here is what it asks inside a firm.

- old: [Pause] Qatar Central Bank's AI Guideline for the financial sector, from September 2024, came up in episode 1 too.
  new: [Pause] Qatar Central Bank has its own AI Guideline for the financial sector, from September 2024.

- old: It covers personal data processed by AI systems. Episode 1 covered the DIFC's AI guidance for buyers.
  new: It covers personal data processed by AI systems.

- old: Next in AI for Decision-Makers: AI and jobs in the Gulf, and what changes first. If this helped, please like the video, then subscribe and tell me in the comments what your company's AI policy is missing.
  new: If this helped, please like the video, then subscribe and tell me in the comments what your company's AI policy is missing.

### S3.5 `2026-s3e05-ai-and-jobs-in-the-gulf-en`
2 line(s) reworded (re-voice), 0 line(s) removed.

- old: Saudi Arabia's SAMAI programme, the "One Million Saudis in AI" scheme from episode 2, launched in September 2024.
  new: Saudi Arabia's SAMAI programme, the "One Million Saudis in AI" scheme, launched in September 2024.

- old: That closes AI for Decision-Makers. If this helped, please like the video, then subscribe and tell me in the comments what you're seeing in your organisation.
  new: If this helped, please like the video, then subscribe and tell me in the comments what you're seeing in your organisation.

## Left on purpose

- "this episode" / "the core of the episode" (S2.1, S2.2, S2.3, S2.5, S3.1, S3.3, S3.4): the episode talking about itself.
- S2.6 closing, "which country's rules you want a full episode on": a request to viewers, not a pointer to an existing episode.
- S1.4 "a series of modifications" (a quoted licence) and S2.3 "a time-series model": the word, not a show series.
- "we met earlier", "we saw in Qatar", "as we saw" (S1.1, S1.4, S2.5, S2.7): each points back inside the same episode.
- S2.1 keeps "Jais, Falcon and K2 all come from Abu Dhabi." before the sign-off. It was the lead-in to the removed
  teaser for the UAE episode; it is a true sentence from the script, but the founder may prefer to cut it.
- S2.7 keeps the title card `Sovereign AI, revisited` over "Here is the detail." (no episode is named on screen).
