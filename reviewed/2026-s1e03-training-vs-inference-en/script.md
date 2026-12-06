[On-Screen Text: Training: paid once · Inference: paid forever]

Building an AI model is a bill you pay once. Using it is a bill that never stops. [Pause] By one major forecast, using AI is overtaking building it. By the end, you'll know which line in your AI budget grows, and why.

[Pause]

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Section: Two phases, two bills]

[On-Screen Text: Training: once, months, hardware + staff | Inference: every request, forever, per token]

The first phase is training. Training is how a model learns. NVIDIA, the AI chipmaker, describes it as a model learning a task by adjusting its "weights" using training data. Weights are the model's internal settings, the parameters from our second episode. Picture a huge panel of tiny dials.

[Pause] During training, the model sees an example and makes a prediction. Then it compares that prediction with the correct answer, and turns its dials to make the gap smaller. NVIDIA says there are "often millions or billions" of these dials, adjusted over many rounds.

That gap between the prediction and the right answer has a name: the loss. Training is one long effort to make the loss smaller, one round of examples at a time.

[Pause] Once training ends, the dials are fixed. That clears up a common misconception. The model answering you is not adjusting its dials as you chat. It is applying what it already learned, and that is inference, the second phase.

[Pause] Large language models, the kind of AI that reads and writes text, learn from data "often requiring trillions of tokens", NVIDIA says. Tokens, as our second episode explained, are small pieces of text, often a word or part of a word. [Pause] NVIDIA calls this first big stage "pretraining". It says pretraining is "highly resource-intensive" and is done once, to create a base model. A later stage, post-training, adds specialist skills. NVIDIA compares it to job training after school.

For a company, post-training is the part it may actually do itself. Picture a made-up ministry in Riyadh adapting an existing model to its own Arabic documents. [Pause] That is post-training on someone else's base model. The pretraining, the costly first stage, was already paid for by the model's maker.

So what does training cost? Epoch AI is a research group that tracks AI trends. [Pause] It looks at frontier models, the most advanced ones. It estimates their training cost has grown three and a half times a year since 2020. That means it doubles about every seven months.

[On-Screen Text: Frontier training cost: up 3.5x a year since 2020 (Epoch AI)]

The computing behind those runs grows even faster. Epoch says training compute for frontier models has grown five times a year since 2020.

Where does that money go? Epoch's 2024 study looked at models like GPT-4 and Gemini Ultra. [Pause] Hardware: 47 to 67 per cent. [Pause] Research staff: 29 to 49. [Pause] And energy, the part everyone asks about? Just 2 to 6.

Energy is a small share of the cost, but the power draw is still large. [Pause] Epoch estimated that training Gemini Ultra, a Google model, needed about 35 megawatts of power.

[Pause] One more detail from that study matters for any company. Epoch says that renting the hardware in the cloud, instead of owning it, gives cost estimates about twice as high on average.

[Pause] Epoch also projected that, if the trend continues, the largest training runs would cost more than a billion dollars by 2027.

[On-Screen Text: Largest training runs: over $1 billion by 2027, if the trend continues (Epoch AI, 2024)]

[Section: Every question costs something]

Now the second phase, the one that never ends.

Inference is the use of a trained model. Google defines it as using the model "to make predictions or generate text or images." Every question you type into a chatbot is inference. Every document a model summarises for your team is inference too.

NVIDIA puts it another way. Inference is applying the trained model to real-world data, and it is tuned for speed and efficiency. [Pause] Training is about getting the dials right. Inference is about using them, quickly and cheaply, again and again.

[On-Screen Text: Inference cost is measured per token (NVIDIA)]

[Pause] NVIDIA says the cost of inference is often measured per token. Your question becomes tokens, and the answer comes back as tokens. A meter ticks for both.

[Pause] NVIDIA says the core challenge is balancing three things. Latency, meaning how fast the answer arrives. Cost. And throughput, meaning how many requests you can handle at once. [Pause] NVIDIA says lower latency often costs more, because it needs more powerful hardware.

Here's an illustration, a made-up bank in Dubai. Its customer chatbot must answer in a second or two, while the customer waits. That needs fast hardware, kept ready. [Pause] Summarising the previous day's call-centre recordings can run overnight, as one big batch. Same model, very different cost: one job needs speed, the other needs volume.

There are hidden costs as well. Google says serving AI uses energy beyond the chips doing the work: idle machines kept ready for traffic spikes, supporting processors and memory, plus cooling and power overhead in the data centre.

Think of a call centre that keeps extra agents on shift for the evening rush. Some sit idle much of the time, but they are paid anyway. Spare AI capacity works the same way.

[Pause] Deloitte, the consulting firm, makes the key point. Summarising one document takes "only a tiny fraction" of the computing power used to train the model. But billions of such requests add up.

[On-Screen Text: Google TPU 8t (training) and TPU 8i (inference), announced April 2026]

[Pause] The chip industry has noticed. Google builds its own AI chips, the TPUs from our first episode. Google says its eighth generation, announced in April 2026, is split into two chips for the first time: one for training, and one for inference.

Deloitte predicted that the market for chips built for inference would pass 50 billion dollars in 2026.

[On-Screen Text: Inference-optimised chips: over $50 billion in 2026 (Deloitte prediction)]

[Section: The flip: why inference is overtaking]

So why is the never-ending bill becoming the bigger one?

Think of medical school. Training a model is like training a doctor: years of expensive study, paid once. [Pause] Inference is every consultation that doctor then gives. One consultation is cheap. But a busy clinic sees millions of patients, so the consultations soon cost more than the degree.

Mistral AI, which builds its own models, puts the same idea in accounting terms. It wants the training footprint to be "amortized, and not wasted". [Pause] Amortized means spread across every answer the model ever gives. The more a model is used, the smaller each answer's share of the training bill. But the meter for using it keeps running.

[On-Screen Text: Inference share of AI compute (Deloitte): 2023 one-third, 2025 half, 2026 two-thirds (predicted)]

[Pause] Deloitte predicted that in 2026, inference would be roughly two-thirds of all AI computing. That's up from about a third in 2023, and half in 2025.

Google saw this pattern early, inside its own walls. Google Research reported that in the years it studied, its machine-learning energy split about three-fifths inference, two-fifths training.

How many tokens do you think Google handles in a month? [Pause] Google says that two years before May 2026, it processed 9.7 trillion tokens a month. A year later, about 480 trillion. By May 2026? [Pause] Over 3.2 quadrillion. A quadrillion is a thousand trillion. Google calls it a sevenfold jump in one year.

[Pause] Google also says top companies now process about one trillion tokens a day. At that scale, a tiny cost per token becomes a large line in the budget.

[On-Screen Text: Google monthly tokens: 9.7 trillion, 480 trillion, 3.2 quadrillion (Google, May 2026)]

Then there are reasoning models. These "think" through several steps before answering. [Pause] NVIDIA says reasoning can require over 100 times more computing than a single quick answer. That's the doctor who orders more tests before answering. You get a better answer, and a bigger bill per patient.

NVIDIA says this "moves the compute burden from the training phase to the moment the question is asked". In plain words, the longer a model thinks at answer time, the more of the cost lands on the inference side.

[Pause] Here's how the flip shows up in a single project. Picture a made-up Gulf telecom company launching an AI assistant for customer care. In the first months, the bill is mostly set-up: adapting a model, connecting systems, testing. [Pause] Once customers start using it, the meter takes over. Every chat, every summary and every reasoning step adds tokens. If the assistant is popular, the running bill keeps climbing long after the set-up is paid.

[Pause] One exception. Epoch AI says only 30 per cent of OpenAI's 2024 computing went on inference, because a model builder is still training. For a company that only uses AI, the meter is almost all inference.

[Section: Energy: tiny per question, huge in total]

Next, electricity: small for each question, very large in total.

[On-Screen Text: Data centres: 485 TWh (2025) to 950 TWh (2030) (IEA, April 2026)]

The International Energy Agency, or IEA, advises governments on energy. It measures power in terawatt-hours, the unit used for whole countries. [Pause] In 2025, it estimates, data centres used 485 terawatt-hours. By 2030? [Pause] 950. That's about 3 per cent of the world's electricity.

Why does that matter beyond the bill? The IEA says AI training and model use cause "large and rapid power swings". A grid has to handle demand that jumps and drops quickly, not just demand that is high.

And growth is speeding up. The IEA says data-centre electricity grew 17 per cent in 2025. [Pause] In data centres focused on AI, it grew 50 per cent.

In its report a year earlier, the IEA gave a sense of scale. It said a typical AI-focused data centre uses as much electricity as 100,000 households. [Pause] The largest ones under construction will use 20 times as much.

The Guardian reported in November 2026 that the IEA's latest annual report expects AI to drive three-quarters of data-centre electricity growth to 2030.

Now a single question.

[On-Screen Text: Energy per text prompt: Google 0.24 Wh (May 2025) | Epoch AI 0.3 Wh (Feb 2025) | Sam Altman, OpenAI, 0.34 Wh (no method published)]

[Pause] Google says its median Gemini text prompt in May 2025 used 0.24 watt-hours. That's less than nine seconds of television.

That figure counts the hidden costs from earlier: idle machines, supporting processors and data-centre overhead. [Pause] Google says counting only the active chips would give 0.10 watt-hours, which it calls an underestimate.

Google also estimates that prompt used 0.26 millilitres of water, about five drops. Google notes the figure was not independently checked, and says the energy per prompt fell 33 times in one year.

The IEA sees the same trend across the industry. It says energy per AI task has dropped "by at least an order of magnitude annually in recent years". An order of magnitude means 10 times.

The IEA puts simple questions in perspective. If every ordinary internet search became a simple AI text query, it says, they would use under 1 per cent of data-centre electricity.

[Pause] But not every question is simple. Epoch AI estimated that feeding a model about 200 pages raises one query to almost 40 watt-hours.

Epoch's middle case helps. A 10,000-token input, a long report, takes about 2.5 watt-hours. [Pause] The pattern is simple: the more text you send, the more the model must process, and the more energy each answer takes. And the IEA says video, reasoning and agents can use hundreds or thousands of times more energy per query. Agents are AI systems that carry out multi-step tasks on their own, the subject of our fifth episode.

[Pause] Training, by contrast, comes in big bursts. Stanford's AI Index estimates that training GPT-4, in 2023, produced 5,184 tons of emissions. [Pause] The average American, it says, produces 18 tons a year.

[Pause] Where the AI runs changes the energy too. The IEA says cooling takes about 7 per cent of a data centre's electricity at efficient large sites. [Pause] In less efficient company server rooms, it can be over 30 per cent. Google Research claims that running in the cloud rather than on premises cuts energy by 1.4 to 2 times.

So: tiny per answer, huge in total. As new AI capacity is built across the Gulf, the energy behind each question becomes a real line in the cost of running AI here.

[Section: Cheaper per token, bigger bill]

Finally, what this means for your budget.

[On-Screen Text: $20 to $0.07 per million tokens, Nov 2022 to Oct 2024 (Stanford AI Index)]

The price per token is falling fast. Stanford University's AI Index tracked models at the level of GPT-3.5, priced per million tokens. In November 2022, the price was 20 dollars. [Pause] By October 2024? [Pause] Seven cents.

[Pause] The fall is uneven. Stanford says that, depending on the task, inference prices have fallen 9 to 900 times a year. Epoch AI adds that the fastest drops came in the most recent year, so it's less clear they will last.

Epoch also left reasoning models out of that comparison. They write many more tokens per answer, which makes per-token prices misleading. A cheaper token can still mean a dearer task.

Epoch also says costs fall fastest just after a level of performance first becomes state of the art. Two years later, they fall about half as fast. So the newest capability is the one whose price drops quickest.

[Pause] Epoch AI said in September 2026 that the cost of a given level of performance has fallen about 13 times a year since 2023. It cautions that real users don't switch models often enough to capture all those savings.

Epoch gives an example. A given score on a PhD-level science exam cost about 30 cents a question in January 2025. [Pause] Just under 18 months later, a newer model matched it for four hundredths of a cent.

[On-Screen Text: Same exam score: 30 cents to $0.0004 per question in under 18 months (Epoch AI)]

And cheaper tokens invite far more use. [Pause] In May 2026, Google's chief executive, Sundar Pichai, said, "many companies are already blowing through their annual token budgets, and it's only May."

So both things are true at once. Each token gets cheaper, and the total bill can still grow, because use can grow faster still.

[Pause] Running AI on your own premises has a price too. Take a single server with eight GPUs, the chips from our first episode that most AI runs on. Deloitte puts it at 300,000 to 500,000 dollars. [Pause] A full rack of 72 GPUs? Three to five million dollars.

So a company faces a choice. It can rent inference from a cloud provider and pay per token, with nothing up front. Or it can buy servers, and pay up front whether traffic is high or low. [Pause] Which is cheaper depends on how heavy and how steady the use is, and how well the company can forecast it.

Another lever is which model does which job. Google claims a company at the trillion-tokens-a-day scale could move 80 per cent of its work to its cheaper model. [Pause] It says that would save over a billion dollars a year. [Pause] That's Google's own claim, and it rests on a simple idea: routine work on a small model, hard problems on a large one.

[Section: Inference at work in our region]

Now, where this is happening across our region.

[Pause] Our region is buying inference capacity. In September 2024, Aramco Digital, Aramco's technology arm, announced an inference data centre in Dammam with Groq, a US company that designs chips for running AI. [Pause] Groq told the trade publication DatacenterDynamics the site is "all dedicated to inference, no training whatsoever." [Pause] At the LEAP event in February 2025, Saudi Arabia committed 1.5 billion dollars to expand it, to support ALLaM, the Arabic model from SDAIA, the Saudi Data and AI Authority.

[Pause] HUMAIN, a Saudi AI company majority-owned by the Public Investment Fund, announced a plan in October 2025 for 200 megawatts of inference racks from the chipmaker Qualcomm. [Pause] In Türkiye, Turkcell and Google Cloud are jointly investing 3 billion dollars in the country's first hyperscale cloud region, offering AI services from inside the country. And in the UAE, the bank Emirates NBD said in October 2026 it will run OpenAI's models on in-country inference.

[Pause] Buying capacity is one side. Using it is the other. In November 2026, the Abu Dhabi Government said it would showcase more than 80 AI projects running across the emirate. [Pause] One is an Abu Dhabi Customs system that helps officers focus on the shipments needing a closer look. Every check it makes is inference. The government says this is part of its ambition to become the world's first AI-native government by 2027.

[Pause] In Jordan, the Ministry of Digital Economy and Entrepreneurship reports a different kind of job. An AI data-cleansing project processed over 2 million records of the Tawjihi, Jordan's school-leaving exam, from 1985 to 2004. [Pause] That's inference too, run as one big batch rather than a live chat. Remember the latency trade-off: work that can wait can run on cheaper capacity.

[On-Screen Text: Jordan: 2 million+ Tawjihi records cleaned with AI (Ministry of Digital Economy)]

And in Africa, Cassava Technologies says it sells GPU and AI services from its NVIDIA-powered AI factory in South Africa. It names target users, from the public sector and telecoms to banks, insurers, mining and retail.

That matters because the starting point is low. The IEA says Africa had the lowest data-centre electricity use per person in 2024, under one kilowatt-hour.

[On-Screen Text: Wissam's view]

This next part is my personal view, and nothing here is investment advice. [Pause] I'm proud to see banks, ministries and companies across our region putting AI to work, not just talking about it. [Pause] But in my years selling enterprise software, one pattern kept repeating. In my experience, running costs are often harder to forecast than licence costs. [Pause] With AI, the running cost is the token meter. So before a project starts, I'd want plain answers. How many requests a day? Does it need to answer in one second? Does this task need a reasoning model, or will a simpler one do? And who reads the bill each month? [Pause] My question for you: where you work, is AI planned as a one-off purchase, or as a meter that keeps running?

[Section: The bottom line]

Three things to remember.

One: training is the degree, paid once, mostly in hardware and staff. Inference is every consultation, paid forever, by the token.

[Pause] Two: across the market, inference is overtaking training. Huge volumes and reasoning models that "think" longer drive that shift.

[Pause] Three: each token keeps getting cheaper, but total bills can still rise. Simple text questions are light. Long documents, reasoning, video and agents are not. Budget for usage, not just for the licence.

[Pause 2s]

Next in AI Explained: open versus closed models. One way to control that running bill is to run the model yourself, and that needs open weights. If this helped, please like the video. Then subscribe, and tell me in the comments how AI is planned where you work.
