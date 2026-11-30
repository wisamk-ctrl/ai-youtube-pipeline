Building an AI model is a bill you pay once. Using it is a bill that never stops, and across the market, using it is overtaking building it. By the end, you'll know which line in your AI budget is growing, and why.

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Section: Two phases, two bills]

First, the two phases every AI model goes through, and the very different bills they create.

[On-Screen Text: Training: once, months, hardware + staff | Inference: every request, forever, per token]

The first phase is training. Training is how a model learns. NVIDIA, the AI chipmaker, describes it as a model learning a task by adjusting its "weights" using training data.

Weights are the model's internal settings. Picture a huge panel of tiny dials.

[Pause]

During training, the model sees an example and makes a prediction. Then it compares that prediction with the correct answer. NVIDIA says the gap between the two is called the "loss". The model turns its dials to make that gap smaller. NVIDIA says there are "often millions or billions" of these dials. The model repeats this over many rounds.

[Pause]

Large language models are the kind of AI that reads and writes text. NVIDIA says they learn from data "often requiring trillions of tokens." A token is a small piece of text, often a word or part of a word.

[Pause]

NVIDIA calls this first big stage "pretraining". It says pretraining is "highly resource-intensive" and is done once, to create a base model. A later stage, post-training, adds specialist skills. NVIDIA compares it to job training after school.

So what does training cost? Epoch AI is a research group that tracks AI trends.

[On-Screen Text: Frontier training cost: up 3.5x a year since 2020 (Epoch AI)]

Epoch estimates the cost of training frontier language models, the most advanced ones, has grown [Pause] three and a half times a year since 2020. That means the cost doubles about every seven months.

Where does that money go? Epoch's 2024 study looked at models like GPT-4 and Gemini Ultra. Hardware made up [Pause] 47 to 67 per cent of the cost. Research staff took 29 to 49 per cent. Energy was only 2 to 6 per cent.

[On-Screen Text: Largest training runs: over $1 billion by 2027, if the trend continues (Epoch AI, 2024)]

Epoch also projected that, if the trend continues, the largest training runs will cost [Pause] more than a billion dollars by 2027.

[Section: Every question costs something]

Now the second phase, the one that never ends.

Inference is the use of a trained model. Google defines it as using the model "to make predictions or generate text or images." Every question you type into a chatbot is inference. Every document a model summarises for your team is inference too.

[Pause]

[On-Screen Text: Inference cost is measured per token (NVIDIA)]

NVIDIA says the cost of inference is often measured per token. Your question becomes tokens, and the answer comes back as tokens. A meter ticks for both.

[Pause]

NVIDIA says the core challenge is balancing three things. The first is latency, meaning how fast the answer arrives. The second is cost. The third is throughput, meaning how many requests you can handle at once. NVIDIA says lower latency often costs more, because it needs more powerful hardware.

[Pause]

There are hidden costs as well. Google says serving AI uses energy beyond the chips doing the work. It counts idle machines kept ready for sudden traffic spikes. It counts the supporting processors and memory, plus cooling and power overhead in the data centre.

[Pause]

Deloitte, the consulting firm, makes the key point. Summarising one document takes "only a tiny fraction" of the computing power used to train the model. But billions of such requests add up.

[Pause]

[On-Screen Text: Google TPU 8t (training) and TPU 8i (inference), May 2026]

The chip industry has noticed. Google builds its own AI chips, called TPUs. Google says its eighth generation, presented in May 2026, is split into two chips for the first time. One is for training, and one is for inference.

[Section: The flip: why inference is overtaking]

So why is the never-ending bill becoming the bigger one?

Think of medical school. Training a model is like training a doctor: years of expensive study, paid once. Inference is every consultation that doctor then gives. One consultation is cheap. But a busy clinic sees millions of patients, so the consultations soon cost more than the degree.

[Pause]

[On-Screen Text: Inference share of AI compute (Deloitte): 2023 one-third, 2025 half, 2026 two-thirds (predicted)]

Deloitte predicts that, in 2026, inference will be [Pause] roughly two-thirds of all AI computing. That is up from about a third in 2023. In 2025, Deloitte put it at half.

That shift is already visible in Saudi Arabia. A site in Dammam is dedicated entirely to inference. New racks planned by the Saudi company HUMAIN are built for inference too. We'll come to both in the budget chapter.

[Pause]

[On-Screen Text: Google monthly tokens: 9.7 trillion, 480 trillion, 3.2 quadrillion (Google, May 2026)]

Look at Google's own numbers, from May 2026. Two years earlier, it processed 9.7 trillion tokens a month. A year earlier, it was about 480 trillion. By May 2026, Google says it was [Pause] over 3.2 quadrillion a month. A quadrillion is a thousand trillion. Google calls that a sevenfold jump in one year.

Then there are reasoning models. These "think" through several steps before answering. NVIDIA says reasoning can require [Pause] over 100 times more computing than a single quick answer. In its words, this "moves the compute burden from the training phase to the moment the question is asked." That is the doctor who orders more tests before answering. You get a better answer and a bigger bill per patient.

[Pause]

For balance, the picture differs by company. Epoch AI says [Pause] only 30 per cent of OpenAI's 2024 computing spend went on inference. OpenAI, the maker of ChatGPT, still spends heavily on training. These studies measure different things. But across the whole market, inference is overtaking training.

[Section: Energy: tiny per question, huge in total]

Next, electricity: small for each question, very large in total.

[On-Screen Text: Data centres: 485 TWh (2025) to 950 TWh (2030) (IEA, April 2026)]

The International Energy Agency, or IEA, advises governments on energy. It measures power in terawatt-hours, the unit used for whole countries. The IEA updated its figures in April 2026. It estimates data centres used [Pause] 485 terawatt-hours in 2025. By 2030, it expects [Pause] 950. That is about 3 per cent of the world's electricity. According to the Guardian, the IEA's November 2026 report says AI will drive three-quarters of that growth.

[Pause]

Now a single question.

[On-Screen Text: Energy per text prompt: Google 0.24 Wh (May 2025) | Epoch AI 0.3 Wh (Feb 2025) | OpenAI CEO 0.34 Wh]

Estimates for one simple text question come to a fraction of a watt-hour. Google says its median Gemini text prompt in May 2025 used [Pause] 0.24 watt-hours. That is less than nine seconds of television. Google notes the figure was not independently checked. It also says that energy fell [Pause] 33 times in one year.

But not every question is simple. Epoch AI estimated that feeding a model about 200 pages raises one query to almost 40 watt-hours. And the IEA says video, reasoning and agents can use [Pause] hundreds or thousands of times more energy per query. Agents are AI systems that carry out multi-step tasks on their own.

Mistral AI, a model maker, published an audited study of its footprint. It says one 400-token answer from its Le Chat assistant emitted [Pause] 1.14 grams of CO2 equivalent. Mistral puts the training footprint of its Mistral Large 2 model at [Pause] 20.4 thousand tonnes. Mistral counts that as of January 2025, "after 18 months of usage". Tiny per answer, huge in total.

[Pause]

For the Gulf and the wider region, this matters as new AI capacity is built. The IEA says cooling can take from about 7 per cent of a data centre's electricity to over 30 per cent. So the energy behind each question is a real line in the cost of running AI here.

[Section: Cheaper per token, bigger bill]

Finally, what this means for your budget.

[On-Screen Text: $20 to $0.07 per million tokens, Nov 2022 to Oct 2024 (Stanford AI Index)]

The price per token is falling fast. Stanford University's AI Index tracked models at the level of GPT-3.5. Prices are quoted per million tokens. In November 2022, the price was [Pause] 20 dollars. By October 2024? [Pause] Seven cents.

Epoch AI published a study in September 2026. It says the cost of a given level of performance has fallen [Pause] about 13 times a year since 2023. Epoch cautions that real users don't switch models often enough to capture all those savings.

And cheaper tokens invite far more use. In May 2026, Google's CEO said, "many companies are already blowing through their annual token budgets, and it's only May."

[Pause]

Running AI on your own premises has a price too. Take a single server with eight GPUs, the chips most AI runs on. Deloitte puts it at [Pause] 300,000 to 500,000 dollars. A full rack of 72 GPUs? [Pause] Three to five million dollars.

[Pause]

Our region is buying inference capacity. In September 2024, Aramco Digital, Aramco's technology subsidiary, announced an inference data centre with Groq, which designs chips for inference. A Groq executive told DatacenterDynamics, a trade publication, that the Dammam site is "all dedicated to inference, no training whatsoever."

[Pause]

HUMAIN is an AI company owned by Saudi Arabia's sovereign wealth fund, PIF. It said in October 2025 it is targeting inference racks from the chipmaker Qualcomm, starting in 2026. In the UAE, the bank Emirates NBD said in October 2026 it will run OpenAI's models on in-country inference.

[Pause]

Beyond inference, adoption is spreading. Abu Dhabi's government says more than 80 AI projects are running across the emirate. Jordan's digital economy ministry says AI helped clean over 2 million old exam records.

[Pause]

Türkiye will get its first large-scale Google Cloud data-centre hub, built with the operator Turkcell. In South Africa, Cassava Technologies sells AI computing to African developers.

[On-Screen Text: Wissam's view]

«[DRAFT VIEW: founder to confirm]»

Here is my own view on all this. This next part is my personal view, not my employer's, and nothing here is investment advice. I feel proud seeing banks, ministries and companies across our region putting AI to work, not just talking about it.

[Pause]

But in my years selling enterprise software, I've seen one pattern repeat. The licence gets negotiated carefully. The running cost gets discovered later.

[Pause]

With AI, that running cost is the token meter. So before your next project starts, ask three plain questions. How many requests will we send each day? Does this task need a reasoning model, or will a simpler one do? Who checks the bill every month?

[Pause]

And here's my question for you. Every answer gets cheaper, but your company may ask a thousand times more questions. So who in your organisation owns the token budget?

The data centres themselves are a story of their own. We cover them in series 2, episode 5.

[Section: The bottom line]

Three things to remember.

One: training is the degree, paid once, mostly in hardware and staff. Inference is every consultation, paid forever, by the token.

Two: across the market, inference is overtaking training. Huge volumes and reasoning models that "think" longer drive that shift.

Three: each token keeps getting cheaper, but total bills can still rise. Simple text questions are light. Long documents, reasoning, video and agents are not. Budget for usage, not just for the licence.

[Pause 2s]

Next time in AI Explained: open versus closed models, and what "open weights" means for a company. If this helped, please like the video. Then subscribe, and tell me in the comments who owns the token budget where you work.
