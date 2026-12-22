[On-Screen Text: Training: paid once · Inference: paid forever]

[Face]
Building an AI model is a bill you pay once.
Using it is a bill that never stops. [Pause]
[Visual: title Using AI is overtaking building it]
By one major forecast, using AI is overtaking building it.
[Visual: stock digital data flow, glowing particles]
By the end, you'll know which line in your AI budget grows, and why.

[Pause]

[Face]
Hi everyone, welcome to AI This Week. I'm Wissam Kishek.
[Visual: stock Middle East at night seen from orbit, dawn limb]
I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Visual: title The series: AI Explained]
This episode is part of the series AI Explained: episodes on the ideas behind AI, in plain language.
[Visual: list The series so far | The chips | What an LLM is | Today: Training vs inference]
We've already covered the chips, and what a large language model is. Today: training and inference.
[Visual: stock robot shuttle pulls glowing gold bin from storage aisle]
Links to the earlier episodes are in the description below, one by one, along with a link to our weekly AI news episodes.

[Pause]

[Section: Two phases, two bills]

[Visual: title Part 1 of 7: Two phases, two bills]
Part one: two phases, two bills.

[On-Screen Text: Training: once, months, hardware + staff | Inference: every request, forever, per token]

The first phase is training. Training is how a model learns.
[Visual: source df0c168cd3]
NVIDIA, the AI chipmaker, describes it as a model learning a task by adjusting its "weights" using training data.
[Visual: generated panel of thousands of tiny glowing dials, slow dolly]
Weights are the model's internal settings, also called parameters. Picture a huge panel of tiny dials.

[Visual: stock neural network animation]
[Pause] During training, the model sees an example and makes a prediction. Then it compares that prediction with the correct answer, and turns its dials to make the gap smaller.
[Visual: title Millions or billions of dials]
NVIDIA says there are "often millions or billions" of these dials, adjusted over many rounds.

[Visual: title Loss: the gap between prediction and answer]
That gap between the prediction and the right answer has a name: the loss.
[Visual: stock digital computation animation, blue]
Training is one long effort to make the loss smaller, one round of examples at a time.

[Visual: title After training: the dials are fixed]
[Pause] Once training ends, the dials are fixed. That clears up a common misconception.
[Visual: title Inference: applying what it already learned]
The model answering you is not adjusting its dials as you chat. It is applying what it already learned, and that is inference, the second phase.

[Visual: stock endless archive hall, cyan pulses run toward gold]
[Pause] Large language models, the kind of AI that reads and writes text, learn from data "often requiring trillions of tokens", NVIDIA says. Tokens are small pieces of text, often a word or part of a word. [Pause]
[Visual: list Training stages | Pretraining | Post-training]
NVIDIA calls this first big stage "pretraining". It says pretraining is "highly resource-intensive" and is done once, to create a base model.
[Visual: generated faceted glass AI core receiving glowing skill modules on rails, slow dolly]
A later stage, post-training, adds specialist skills. NVIDIA compares it to job training after school.

[Visual: stock empty Gulf council chamber, mashrabiya sunlight, glowing display wall]
For a company, post-training is the part it may actually do itself. Picture a made-up ministry in Riyadh adapting an existing model to its own Arabic documents. [Pause]
[Visual: stock blue-hour Gulf office, blue task tiles leave screen, gold arrives]
That is post-training on someone else's base model. The pretraining, the costly first stage, was already paid for by the model's maker.

[Visual: title What does training cost?]
So what does training cost? Epoch AI is a research group that tracks AI trends. [Pause] It looks at frontier models, the most advanced ones.
[Visual: number 3.5x | Frontier training cost growth per year]
It estimates their training cost has grown three and a half times a year since 2020. That means it doubles about every seven months.

[On-Screen Text: Frontier training cost: up 3.5x a year since 2020 (Epoch AI)]

[Visual: number 5x | Frontier training compute growth per year]
The computing behind those runs grows even faster. Epoch says training compute for frontier models has grown five times a year since 2020.

[Visual: stock AI model capsules at sealed amber release gate, one held]
Where does that money go? Epoch's 2024 study looked at models like GPT-4 and Gemini Ultra. [Pause]
[Visual: list Where training money goes | Hardware | Research staff | Energy]
Hardware: 47 to 67 per cent. [Pause] Research staff: 29 to 49. [Pause] And energy, the part everyone asks about? Just 2 to 6.

[Visual: stock aerial desert AI data-centre campus at golden hour, pylons, solar]
Energy is a small share of the cost, but the power draw is still large. [Pause]
[Visual: number 35 MW | Power to train Gemini Ultra]
Epoch estimated that training Gemini Ultra, a Google model, needed about 35 megawatts of power.

[Pause] One more detail from that study matters for any company.
[Visual: number About twice | Hardware cost estimates when rented in the cloud, not owned]
Epoch says that renting the hardware in the cloud, instead of owning it, gives cost estimates about twice as high on average.

[Visual: number $1 billion+ | Largest training runs by 2027]
[Pause] Epoch also projected that, if the trend continues, the largest training runs would cost more than a billion dollars by 2027.

[On-Screen Text: Largest training runs: over $1 billion by 2027, if the trend continues (Epoch AI, 2024)]

[Section: Every question costs something]

[Visual: title Part 2 of 7: Every question costs something]
Part two: every question costs something.

[Visual: stock receipt printer beside server rack feeding blank paper onto a floor pile]
Now the second phase, the one that never ends.

[Visual: stock glowing network nodes, data flow animation]
Inference is the use of a trained model. Google defines it as using the model "to make predictions or generate text or images."
[Visual: stock typing on a laptop keyboard, screen glow]
Every question you type into a chatbot is inference. Every document a model summarises for your team is inference too.

[Visual: source 15aa576568]
NVIDIA puts it another way. Inference is applying the trained model to real-world data, and it is tuned for speed and efficiency. [Pause]
[Visual: stock giant amber training pod beside cyan request-lit inference cabinets]
Training is about getting the dials right. Inference is about using them, quickly and cheaply, again and again.

[On-Screen Text: Inference cost is measured per token (NVIDIA)]

[Visual: stock light pulse traveling along fibre optic cable, macro]
[Pause] NVIDIA says the cost of inference is often measured per token. Your question becomes tokens, and the answer comes back as tokens. A meter ticks for both.

[Visual: list Inference balancing act | Latency | Cost | Throughput]
[Pause] NVIDIA says the core challenge is balancing three things. Latency, meaning how fast the answer arrives. Cost. And throughput, meaning how many requests you can handle at once. [Pause]
[Visual: stock powerful processor chip close-up, glowing circuits]
NVIDIA says lower latency often costs more, because it needs more powerful hardware.

[Visual: stock empty marble bank hall at night, one terminal glowing]
Here's an illustration, a made-up bank in Dubai. Its customer chatbot must answer in a second or two, while the customer waits. That needs fast hardware, kept ready. [Pause]
[Visual: stock cold aisle between server racks, cyan and magenta LED strips, haze]
Summarising the previous day's call-centre recordings can run overnight, as one big batch. Same model, very different cost: one job needs speed, the other needs volume.

[Visual: title Hidden costs]
There are hidden costs as well.
[Visual: stock concrete vault blast door opens onto caged server racks]
Google says serving AI uses energy beyond the chips doing the work: idle machines kept ready for traffic spikes, supporting processors and memory, plus cooling and power overhead in the data centre.

[Visual: title Idle capacity is still paid for]
Think of a call centre that keeps extra agents on shift for the evening rush. Some sit idle much of the time, but they are paid anyway.
[Visual: stock rows of servers in a data centre hall]
Spare AI capacity works the same way.

[Visual: title Tiny per request, huge in total]
[Pause] Deloitte, the consulting firm, makes the key point. Summarising one document takes "only a tiny fraction" of the computing power used to train the model.
[Visual: stock thousands of glowing data streams animation]
But billions of such requests add up.

[On-Screen Text: Google TPU 8t (training) and TPU 8i (inference), announced April 2026]

[Visual: stock AI chip on a circuit board, macro]
[Pause] The chip industry has noticed. Google builds its own AI chips, called TPUs. Google says its eighth generation, announced in April 2026, is split into two chips for the first time: one for training, and one for inference.

[Visual: number $50 billion+ | Inference-optimised chips, 2026 (Deloitte prediction)]
Deloitte predicted that the market for chips built for inference would pass 50 billion dollars in 2026.

[On-Screen Text: Inference-optimised chips: over $50 billion in 2026 (Deloitte prediction)]

[Section: The flip: why inference is overtaking]

[Visual: title Part 3 of 7: The flip: why inference is overtaking]
Part three: the flip, and why inference is overtaking.

[Visual: stock glowing data streams flowing through fibre cables]
So why is the never-ending bill becoming the bigger one?

[Visual: title Training is the degree]
Think of medical school. Training a model is like training a doctor: years of expensive study, paid once. [Pause]
[Visual: stock network traffic flowing into servers, light pulses]
Inference is every consultation that doctor then gives. One consultation is cheap. But a busy clinic sees millions of patients, so the consultations soon cost more than the degree.

[Visual: source b716390d66]
Mistral AI, which builds its own models, puts the same idea in accounting terms. It wants the training footprint to be "amortized, and not wasted". [Pause]
[Visual: title Amortized: spread across every answer]
Amortized means spread across every answer the model ever gives. The more a model is used, the smaller each answer's share of the training bill.
[Visual: title The meter keeps running]
But the meter for using it keeps running.

[On-Screen Text: Inference share of AI compute (Deloitte): 2023 one-third, 2025 half, 2026 two-thirds (predicted)]

[Visual: number Two-thirds | Inference share of AI compute in 2026 (predicted)]
[Pause] Deloitte predicted that in 2026, inference would be roughly two-thirds of all AI computing. That's up from about a third in 2023, and half in 2025.

[Visual: source 71225a3589]
Google saw this pattern early, inside its own walls. Google Research reported that in the years it studied, its machine-learning energy split about three-fifths inference, two-fifths training.

[Visual: stock light particles streaming through a tunnel, animation]
How many tokens do you think Google handles in a month? [Pause]
[Visual: source ab50a6a962]
Google says that two years before May 2026, it processed 9.7 trillion tokens a month. A year later, about 480 trillion. By May 2026? [Pause]
[Visual: number 3.2 quadrillion | Google tokens per month, May 2026]
Over 3.2 quadrillion. A quadrillion is a thousand trillion. Google calls it a sevenfold jump in one year.

[Visual: number 1 trillion | Tokens a day at top companies]
[Pause] Google also says top companies now process about one trillion tokens a day. At that scale, a tiny cost per token becomes a large line in the budget.

[On-Screen Text: Google monthly tokens: 9.7 trillion, 480 trillion, 3.2 quadrillion (Google, May 2026)]

[Visual: title Reasoning models: several steps before answering]
Then there are reasoning models. These "think" through several steps before answering. [Pause]
[Visual: number 100x | Computing for reasoning vs a quick answer]
NVIDIA says reasoning can require over 100 times more computing than a single quick answer.
[Visual: title A better answer, a bigger bill]
That's the doctor who orders more tests before answering. You get a better answer, and a bigger bill per patient.

[Visual: title Compute shifts to answer time]
NVIDIA says this "moves the compute burden from the training phase to the moment the question is asked".
[Visual: stock artificial intelligence digital brain animation]
In plain words, the longer a model thinks at answer time, the more of the cost lands on the inference side.

[Visual: stock lantern-lit dhows moored before a Gulf skyline at night]
[Pause] Here's how the flip shows up in a single project. Picture a made-up Gulf telecom company launching an AI assistant for customer care. In the first months, the bill is mostly set-up: adapting a model, connecting systems, testing. [Pause]
[Visual: stock servers processing requests, blinking lights close-up]
Once customers start using it, the meter takes over. Every chat, every summary and every reasoning step adds tokens. If the assistant is popular, the running bill keeps climbing long after the set-up is paid.

[Visual: number 30% | OpenAI's 2024 computing spent on inference]
[Pause] One exception. Epoch AI says only 30 per cent of OpenAI's 2024 computing went on inference, because a model builder is still training.
[Visual: title A company that only uses AI: almost all inference]
For a company that only uses AI, the meter is almost all inference.

[Section: Energy: tiny per question, huge in total]

[Visual: title Part 4 of 7: Energy]
Part four: energy.

[Visual: stock switch room energy meters spinning, copper busbars, cyan server-hall door]
Electricity: small for each question, very large in total.

[On-Screen Text: Data centres: 485 TWh (2025) to 950 TWh (2030) (IEA, April 2026)]

[Visual: title Terawatt-hours: country-scale power]
The International Energy Agency, or IEA, advises governments on energy. It measures power in terawatt-hours, the unit used for whole countries. [Pause]
[Visual: number 485 TWh | Data-centre electricity use, 2025]
In 2025, it estimates, data centres used 485 terawatt-hours. By 2030? [Pause]
[Visual: number 950 TWh | Data-centre electricity use, 2030]
950. That's about 3 per cent of the world's electricity.

[Visual: stock high voltage power lines at dusk]
Why does that matter beyond the bill? The IEA says AI training and model use cause "large and rapid power swings". A grid has to handle demand that jumps and drops quickly, not just demand that is high.

[Visual: number 17% | Data-centre electricity growth in 2025]
And growth is speeding up. The IEA says data-centre electricity grew 17 per cent in 2025.
[Visual: number 50% | Growth in AI-focused data centres]
[Pause] In data centres focused on AI, it grew 50 per cent.

In its report a year earlier, the IEA gave a sense of scale.
[Visual: number 100,000 households | Electricity of a typical AI data centre]
It said a typical AI-focused data centre uses as much electricity as 100,000 households.
[Visual: stock low drone pass over data-hall steel frame rising in Saudi desert]
[Pause] The largest ones under construction will use 20 times as much.

[Visual: source c20b88c35d]
The Guardian reported in November 2026 that the IEA's latest annual report expects AI to drive three-quarters of data-centre electricity growth to 2030.

[Visual: title The energy of a single question]
Now a single question.

[On-Screen Text: Energy per text prompt: Google 0.24 Wh (May 2025) | Epoch AI 0.3 Wh (Feb 2025) | Sam Altman, OpenAI, 0.34 Wh (no method published)]

[Visual: number 0.24 Wh | Median Gemini text prompt, May 2025]
[Pause] Google says its median Gemini text prompt in May 2025 used 0.24 watt-hours. That's less than nine seconds of television.

[Visual: title Counts idle machines and overhead]
That figure counts the hidden costs from earlier: idle machines, supporting processors and data-centre overhead. [Pause]
[Visual: number 0.10 Wh | Active chips only, called an underestimate]
Google says counting only the active chips would give 0.10 watt-hours, which it calls an underestimate.

[Visual: number 0.26 ml | Water per median prompt, about five drops]
Google also estimates that prompt used 0.26 millilitres of water, about five drops.
[Visual: number 33x | Fall in energy per prompt in one year]
Google notes the figure was not independently checked, and says the energy per prompt fell 33 times in one year.

[Visual: title IEA: energy per AI task keeps falling]
The IEA sees the same trend across the industry. It says energy per AI task has dropped "by at least an order of magnitude annually in recent years".
[Visual: title An order of magnitude = 10 times]
An order of magnitude means 10 times.

[Visual: number Under 1% | Data-centre electricity if every search used AI]
The IEA puts simple questions in perspective. If every ordinary internet search became a simple AI text query, it says, they would use under 1 per cent of data-centre electricity.

[Visual: number Almost 40 Wh | One query over about 200 pages]
[Pause] But not every question is simple. Epoch AI estimated that feeding a model about 200 pages raises one query to almost 40 watt-hours.

[Visual: number 2.5 Wh | A 10,000-token input]
Epoch's middle case helps. A 10,000-token input, a long report, takes about 2.5 watt-hours.
[Visual: stock streaming data lines animation, parallel lanes]
[Pause] The pattern is simple: the more text you send, the more the model must process, and the more energy each answer takes.
[Visual: list Energy-hungry uses | Video | Reasoning | Agents]
And the IEA says video, reasoning and agents can use hundreds or thousands of times more energy per query.
[Visual: stock three robot arms pick, inspect and place parcels]
Agents are AI systems that carry out multi-step tasks on their own.

[Visual: title Training comes in big bursts]
[Pause] Training, by contrast, comes in big bursts.
[Visual: number 5,184 tons | Emissions from training GPT-4, 2023]
Stanford's AI Index estimates that training GPT-4, in 2023, produced 5,184 tons of emissions.
[Visual: number 18 tons | Average American's emissions per year]
[Pause] The average American, it says, produces 18 tons a year.

[Visual: stock macro of liquid-cooled server blade, glass coolant tubes, amber and cyan]
[Pause] Where the AI runs changes the energy too.
[Visual: number About 7% | Cooling share at efficient large sites]
The IEA says cooling takes about 7 per cent of a data centre's electricity at efficient large sites.
[Visual: number Over 30% | Cooling share in less efficient server rooms]
[Pause] In less efficient company server rooms, it can be over 30 per cent.
[Visual: number 1.4 to 2x | Energy cut by running in the cloud]
Google Research claims that running in the cloud rather than on premises cuts energy by 1.4 to 2 times.

[Visual: stock low drone pass over desert solar trackers, power line, data-centre horizon]
So: tiny per answer, huge in total. As new AI capacity is built across the Gulf, the energy behind each question becomes a real line in the cost of running AI here.

[Section: Cheaper per token, bigger bill]

[Visual: title Part 5 of 7: Cheaper per token, bigger bill]
Part five: cheaper per token, bigger bill.
Now, what this means for your budget.

[On-Screen Text: $20 to $0.07 per million tokens, Nov 2022 to Oct 2024 (Stanford AI Index)]

[Visual: title The price per token is falling]
The price per token is falling fast. Stanford University's AI Index tracked models at the level of GPT-3.5, priced per million tokens.
[Visual: number $20 | Per million tokens, November 2022]
In November 2022, the price was 20 dollars. [Pause] By October 2024? [Pause]
[Visual: number $0.07 | Per million tokens, October 2024]
Seven cents.

[Pause] The fall is uneven.
[Visual: number 9 to 900x | Yearly inference price fall, by task]
Stanford says that, depending on the task, inference prices have fallen 9 to 900 times a year.
[Visual: title Less clear the drops will last]
Epoch AI adds that the fastest drops came in the most recent year, so it's less clear they will last.

[Visual: title A cheaper token can still mean a dearer task]
Epoch also left reasoning models out of that comparison. They write many more tokens per answer, which makes per-token prices misleading. A cheaper token can still mean a dearer task.

[Visual: stock circuit board macro, gold light]
Epoch also says costs fall fastest just after a level of performance first becomes state of the art. Two years later, they fall about half as fast. So the newest capability is the one whose price drops quickest.

[Visual: number 13x | Yearly fall in cost for the same performance, since 2023]
[Pause] Epoch AI said in September 2026 that the cost of a given level of performance has fallen about 13 times a year since 2023.
[Visual: stock office worker using a laptop]
It cautions that real users don't switch models often enough to capture all those savings.

Epoch gives an example.
[Visual: number 30 cents | Per question, January 2025]
A given score on a PhD-level science exam cost about 30 cents a question in January 2025.
[Visual: number 0.04 cents | Per question, under 18 months later]
[Pause] Just under 18 months later, a newer model matched it for four hundredths of a cent.

[On-Screen Text: Same exam score: 30 cents to $0.0004 per question in under 18 months (Epoch AI)]

And cheaper tokens invite far more use.
[Visual: photo Sundar Pichai | Sundar Pichai, CEO of Google]
[Pause] In May 2026, Google's chief executive, Sundar Pichai, said, "many companies are already blowing through their annual token budgets, and it's only May."

[Visual: title Cheaper tokens, bigger bills]
So both things are true at once. Each token gets cheaper, and the total bill can still grow, because use can grow faster still.

[Visual: stock macro of AI accelerator die, memory stacks, gold capacitors]
[Pause] Running AI on your own premises has a price too. Take a single server with eight GPUs, the chips that most AI runs on.
[Visual: number $300,000 to $500,000 | One eight-GPU server (Deloitte)]
Deloitte puts it at 300,000 to 500,000 dollars.
[Visual: number $3 to $5 million | A full rack of 72 GPUs (Deloitte)]
[Pause] A full rack of 72 GPUs? Three to five million dollars.

[Visual: list Two ways to buy | Rent from the cloud | Buy your own servers]
So a company faces a choice. It can rent inference from a cloud provider and pay per token, with nothing up front.
[Visual: stock single server rack in a small server room, blue light]
Or it can buy servers, and pay up front whether traffic is high or low. [Pause]
[Visual: title Heavy or steady use decides]
Which is cheaper depends on how heavy and how steady the use is, and how well the company can forecast it.

[Visual: stock small edge box, 2U server and big GPU chassis on bench]
Another lever is which model does which job.
[Visual: number 80% | Work moved to the cheaper model (Google's claim)]
Google claims a company at the trillion-tokens-a-day scale could move 80 per cent of its work to its cheaper model.
[Visual: number $1 billion+ | Yearly saving (Google's claim)]
[Pause] It says that would save over a billion dollars a year.
[Visual: title Routine work small, hard problems large]
[Pause] That's Google's own claim, and it rests on a simple idea: routine work on a small model, hard problems on a large one.

[Section: Inference at work in our region]

[Visual: title Part 6 of 7: Inference at work in our region]
Part six: inference at work in our region.

[Visual: stock museum relief model of Arabian Peninsula, Gulf capitals linked by light]
Now, where this is happening across our region.

[Pause] Our region is buying inference capacity.
[Visual: title Aramco Digital + Groq: Dammam]
In September 2024, Aramco Digital, Aramco's technology arm, announced an inference data centre in Dammam with Groq, a US company that designs chips for running AI. [Pause]
[Visual: source d426f2a71f]
Groq told the trade publication DatacenterDynamics the site is "all dedicated to inference, no training whatsoever."
[Pause]
[Visual: number $1.5 billion | Saudi commitment to expand the Dammam site, Feb 2025]
At the LEAP event in February 2025, Saudi Arabia committed 1.5 billion dollars to expand it, to support ALLaM, the Arabic model from SDAIA, the Saudi Data and AI Authority.

[Visual: number 200 MW | HUMAIN inference racks plan, October 2025]
[Pause] HUMAIN, a Saudi AI company majority-owned by the Public Investment Fund, announced a plan in October 2025 for 200 megawatts of inference racks from the chipmaker Qualcomm. [Pause]
[Visual: number $3 billion | Turkcell and Google Cloud, Türkiye's first hyperscale region]
In Türkiye, Turkcell and Google Cloud are jointly investing 3 billion dollars in the country's first hyperscale cloud region, offering AI services from inside the country.
[Visual: source 81274394ac]
And in the UAE, the bank Emirates NBD said in October 2026 it will run OpenAI's models on in-country inference.

[Visual: stock Drone over a Gulf corniche at blue hour]
[Pause] Buying capacity is one side. Using it is the other.
[Visual: number 80+ | AI projects across Abu Dhabi, announced November 2026]
In November 2026, the Abu Dhabi Government said it would showcase more than 80 AI projects running across the emirate. [Pause]
[Visual: stock automated container port at dusk, cranes and driverless carriers]
One is an Abu Dhabi Customs system that helps officers focus on the shipments needing a closer look. Every check it makes is inference.
[Visual: title World's first AI-native government by 2027]
The government says this is part of its ambition to become the world's first AI-native government by 2027.

[Visual: source d56ffe4745]
[Pause] In Jordan, the Ministry of Digital Economy and Entrepreneurship reports a different kind of job.
[Visual: number Over 2 million | Tawjihi records processed, 1985 to 2004]
An AI data-cleansing project processed over 2 million records of the Tawjihi, Jordan's school-leaving exam, from 1985 to 2004. [Pause]
[Visual: title Work that can wait runs on cheaper capacity]
That's inference too, run as one big batch rather than a live chat. Remember the latency trade-off: work that can wait can run on cheaper capacity.

[On-Screen Text: Jordan: 2 million+ Tawjihi records cleaned with AI (Ministry of Digital Economy)]

[Visual: stock AI factory data centre hall, rows of servers, blue lights]
And in Africa, Cassava Technologies says it sells GPU and AI services from its NVIDIA-powered AI factory in South Africa. It names target users, from the public sector and telecoms to banks, insurers, mining and retail.

[Visual: number Under 1 kWh | Africa's data-centre electricity per person, 2024]
That matters because the starting point is low. The IEA says Africa had the lowest data-centre electricity use per person in 2024, under one kilowatt-hour.

[On-Screen Text: Wissam's view]

[Visual: title My view, not investment advice]
This next part is my personal view, and nothing here is investment advice. [Pause]
[Visual: stock engineers and sales team at a long table, laptops, wall screen of node diagrams, dusk]
I'm proud to see banks, ministries and companies across our region putting AI to work, not just talking about it. [Pause]
[Visual: stock tabbed contract under lamp, vendor laptop, Gulf boardroom night]
But in my years selling enterprise software, one pattern kept repeating. In my experience, running costs are often harder to forecast than licence costs. [Pause]
[Visual: title AI running cost = the token meter]
With AI, the running cost is the token meter. So before a project starts, I'd want plain answers.
[Visual: list Questions before you start | Requests per day | One-second answers? | Reasoning model needed? | Who reads the bill?]
How many requests a day? Does it need to answer in one second? Does this task need a reasoning model, or will a simpler one do?
[Visual: title Who reads the bill each month?]
And who reads the bill each month? [Pause]
[Visual: title One-off purchase, or a running meter?]
My question for you: where you work, is AI planned as a one-off purchase, or as a meter that keeps running?

[Section: The bottom line]

[Visual: title Part 7 of 7: The bottom line]
And the last part: the bottom line.

[Visual: list Three takeaways | Training is paid once | Inference is overtaking | Tokens cheaper, bills higher]
Three things to remember.

One: training is the degree, paid once, mostly in hardware and staff.
[Visual: title Inference: paid forever, by the token]
Inference is every consultation, paid forever, by the token.

[Visual: stock glowing data stream accelerating through server racks]
[Pause] Two: across the market, inference is overtaking training. Huge volumes and reasoning models that "think" longer drive that shift.

[Visual: title Cheaper tokens, bigger totals]
[Pause] Three: each token keeps getting cheaper, but total bills can still rise. Simple text questions are light. Long documents, reasoning, video and agents are not.
[Visual: title Budget for usage, not just the licence]
Budget for usage, not just for the licence.

[Pause 2s]

[Face]
This episode is part of our series, AI Explained. You'll find the whole series on the channel.
If this helped, please like the video. Then subscribe, and tell me in the comments how AI is planned where you work.
