[On-Screen Text: Training: paid once · Inference: paid forever]

Building an AI model is a bill you pay once. Using it is a bill that never stops. [Pause] By one major forecast, using AI is overtaking building it. By the end, you'll know which line in your AI budget grows, and why.

[Pause]

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Section: Two phases, two bills]

[On-Screen Text: Training: once, months, hardware + staff | Inference: every request, forever, per token]

The first phase is training. Training is how a model learns. NVIDIA, the AI chipmaker, describes it as a model learning a task by adjusting its "weights" using training data. Weights are the model's internal settings. Picture a huge panel of tiny dials.

[Pause] During training, the model sees an example and makes a prediction. Then it compares that prediction with the correct answer, and turns its dials to make the gap smaller. NVIDIA says there are "often millions or billions" of these dials, adjusted over many rounds.

[Pause] Large language models, the kind of AI that reads and writes text, learn from data "often requiring trillions of tokens", NVIDIA says. A token is a small piece of text, often a word or part of a word. [Pause] NVIDIA calls this first big stage "pretraining". It says pretraining is "highly resource-intensive" and is done once, to create a base model. A later stage, post-training, adds specialist skills. NVIDIA compares it to job training after school.

So what does training cost? Epoch AI is a research group that tracks AI trends. [Pause] It looks at frontier models, the most advanced ones. It estimates their training cost has grown three and a half times a year since 2020. That means it doubles about every seven months.

[On-Screen Text: Frontier training cost: up 3.5x a year since 2020 (Epoch AI)]

Where does that money go? Epoch's 2024 study looked at models like GPT-4 and Gemini Ultra. [Pause] Hardware: 47 to 67 per cent. [Pause] Research staff: 29 to 49. [Pause] And energy, the part everyone asks about? Just 2 to 6.

[Pause] Epoch also projected that, if the trend continues, the largest training runs would cost more than a billion dollars by 2027.

[On-Screen Text: Largest training runs: over $1 billion by 2027, if the trend continues (Epoch AI, 2024)]

[Section: Every question costs something]

Now the second phase, the one that never ends.

Inference is the use of a trained model. Google defines it as using the model "to make predictions or generate text or images." Every question you type into a chatbot is inference. Every document a model summarises for your team is inference too.

[On-Screen Text: Inference cost is measured per token (NVIDIA)]

[Pause] NVIDIA says the cost of inference is often measured per token. Your question becomes tokens, and the answer comes back as tokens. A meter ticks for both.

[Pause] NVIDIA says the core challenge is balancing three things. Latency, meaning how fast the answer arrives. Cost. And throughput, meaning how many requests you can handle at once. [Pause] NVIDIA says lower latency often costs more, because it needs more powerful hardware.

There are hidden costs as well. Google says serving AI uses energy beyond the chips doing the work: idle machines kept ready for traffic spikes, supporting processors and memory, plus cooling and power overhead in the data centre.

[Pause] Deloitte, the consulting firm, makes the key point. Summarising one document takes "only a tiny fraction" of the computing power used to train the model. But billions of such requests add up.

[On-Screen Text: Google TPU 8t (training) and TPU 8i (inference), announced April 2026]

[Pause] The chip industry has noticed. Google builds its own AI chips, called TPUs. Google says its eighth generation, announced in April 2026, is split into two chips for the first time: one for training, and one for inference.

[Section: The flip: why inference is overtaking]

So why is the never-ending bill becoming the bigger one?

Think of medical school. Training a model is like training a doctor: years of expensive study, paid once. [Pause] Inference is every consultation that doctor then gives. One consultation is cheap. But a busy clinic sees millions of patients, so the consultations soon cost more than the degree.

[On-Screen Text: Inference share of AI compute (Deloitte): 2023 one-third, 2025 half, 2026 two-thirds (predicted)]

[Pause] Deloitte predicts that in 2026, inference will be roughly two-thirds of all AI computing. That's up from about a third in 2023, and half in 2025.

How many tokens do you think Google handles in a month? [Pause] Google says that two years before May 2026, it processed 9.7 trillion tokens a month. A year later, about 480 trillion. By May 2026? [Pause] Over 3.2 quadrillion. A quadrillion is a thousand trillion. Google calls it a sevenfold jump in one year.

[On-Screen Text: Google monthly tokens: 9.7 trillion, 480 trillion, 3.2 quadrillion (Google, May 2026)]

Then there are reasoning models. These "think" through several steps before answering. [Pause] NVIDIA says reasoning can require over 100 times more computing than a single quick answer. That's the doctor who orders more tests before answering. You get a better answer, and a bigger bill per patient.

[Pause] One exception. Epoch AI says only 30 per cent of OpenAI's 2024 computing went on inference, because a model builder is still training. For a company that only uses AI, the meter is almost all inference.

[Section: Energy: tiny per question, huge in total]

Next, electricity: small for each question, very large in total.

[On-Screen Text: Data centres: 485 TWh (2025) to 950 TWh (2030) (IEA, April 2026)]

The International Energy Agency, or IEA, advises governments on energy. It measures power in terawatt-hours, the unit used for whole countries. [Pause] In 2025, it estimates, data centres used 485 terawatt-hours. By 2030? [Pause] 950. That's about 3 per cent of the world's electricity.

Now a single question.

[On-Screen Text: Energy per text prompt: Google 0.24 Wh (May 2025) | Epoch AI 0.3 Wh (Feb 2025) | Sam Altman, OpenAI, 0.34 Wh (no method published)]

[Pause] Google says its median Gemini text prompt in May 2025 used 0.24 watt-hours. That's less than nine seconds of television. Google notes the figure was not independently checked, and says that energy fell 33 times in one year.

[Pause] But not every question is simple. Epoch AI estimated that feeding a model about 200 pages raises one query to almost 40 watt-hours. And the IEA says video, reasoning and agents can use hundreds or thousands of times more energy per query. Agents are AI systems that carry out multi-step tasks on their own.

So: tiny per answer, huge in total. As new AI capacity is built across the Gulf, the energy behind each question becomes a real line in the cost of running AI here.

[Section: Cheaper per token, bigger bill]

Finally, what this means for your budget.

[On-Screen Text: $20 to $0.07 per million tokens, Nov 2022 to Oct 2024 (Stanford AI Index)]

The price per token is falling fast. Stanford University's AI Index tracked models at the level of GPT-3.5, priced per million tokens. In November 2022, the price was 20 dollars. [Pause] By October 2024? [Pause] Seven cents.

[Pause] Epoch AI said in September 2026 that the cost of a given level of performance has fallen about 13 times a year since 2023. It cautions that real users don't switch models often enough to capture all those savings.

And cheaper tokens invite far more use. [Pause] In May 2026, Google's chief executive, Sundar Pichai, said, "many companies are already blowing through their annual token budgets, and it's only May."

[Pause] Running AI on your own premises has a price too. Take a single server with eight GPUs, the chips most AI runs on. Deloitte puts it at 300,000 to 500,000 dollars. [Pause] A full rack of 72 GPUs? Three to five million.

[Pause] Our region is buying inference capacity. In September 2024, Aramco Digital, Aramco's technology arm, announced an inference data centre in Dammam with Groq, a US company that designs chips for running AI. [Pause] Groq told the trade publication DatacenterDynamics the site is "all dedicated to inference, no training whatsoever." [Pause] At the LEAP event in February 2025, Saudi Arabia committed 1.5 billion dollars to expand it, to support SDAIA's Arabic model, ALLaM.

[Pause] HUMAIN, a Saudi AI company majority-owned by the Public Investment Fund, announced a plan in October 2025 for 200 megawatts of inference racks from the chipmaker Qualcomm. [Pause] In Türkiye, Turkcell and Google Cloud are jointly investing 3 billion dollars in the country's first hyperscale cloud region, offering AI services from inside the country. And in the UAE, Emirates NBD said in October 2026 it will run OpenAI's models on in-country inference.

[On-Screen Text: Wissam's view]

[DRAFT VIEW: founder to confirm]

This next part is my personal view, not my employer's, and nothing here is investment advice. [Pause] I'm proud to see banks, ministries and companies across our region putting AI to work, not just talking about it. [Pause] But in my years selling enterprise software, one pattern kept repeating. In my experience, running costs are often harder to forecast than licence costs. [Pause] With AI, the running cost is the token meter. So before a project starts, I'd want plain answers. How many requests a day? Does it need to answer in one second? Does this task need a reasoning model, or will a simpler one do? And who reads the bill each month? [Pause] My question for you: where you work, is AI planned as a one-off purchase, or as a meter that keeps running?

[Section: The bottom line]

Three things to remember.

One: training is the degree, paid once, mostly in hardware and staff. Inference is every consultation, paid forever, by the token.

[Pause] Two: across the market, inference is overtaking training. Huge volumes and reasoning models that "think" longer drive that shift.

[Pause] Three: each token keeps getting cheaper, but total bills can still rise. Simple text questions are light. Long documents, reasoning, video and agents are not. Budget for usage, not just for the licence.

[Pause 2s]

Next in AI Explained: open versus closed models. One way to control that running bill is to run the model yourself, and that needs open weights. If this helped, please like the video. Then subscribe, and tell me in the comments how AI is planned where you work.
