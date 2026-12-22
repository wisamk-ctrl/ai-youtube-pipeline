[On-Screen Text: OSWorld 2.0, June 2026: best agent fully completed 20.6% of long office tasks]

[Face]
A chatbot answers. An agent acts.
[Visual: number 1 in 5 | best agent, long office tasks fully completed]
But on long office tasks, the best agent tested in 2026 fully completed only about one in five.
[Visual: stock artificial intelligence digital brain animation]
By the end, you'll know what agents can do, and what they can't yet.

[Pause]

[Face]
Hi everyone, welcome to AI This Week. I'm Wissam Kishek.
[Visual: stock Middle East at night seen from orbit, dawn limb]
I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Visual: title The series: AI Explained]
This episode is part of the series AI Explained: episodes on the ideas behind AI, in plain language.
[Visual: list The series so far | The chips | What an LLM is | Training vs inference | Open vs closed models | Today: AI agents]
We've already covered the chips, what an LLM is, training versus inference, and open versus closed models. Today: AI agents.
[Visual: stock CPU, GPU, TPU and phone NPU chips on lab bench]
Links to the earlier episodes are in the description below, one by one, along with a link to our weekly AI news episodes.

[Pause]

[Section: From chatbot to agent]

[Visual: title Part 1 of 7: From chatbot to agent]
Part one: from chatbot to agent.

So what turns a chatbot into an agent?
[Visual: title Large language model (LLM)]
Both usually run on a large language model, or LLM.
[Visual: stock endless archive hall, cyan pulses run toward gold]
In short, it's an AI trained on huge amounts of text.

[On-Screen Text: Anthropic: LLM + retrieval + tools + memory]

[Visual: source deb334f0ed]
Anthropic, the AI company behind the Claude models, says the building block is an LLM "enhanced with augmentations such as retrieval, tools, and memory".
[Visual: title Retrieval: looking things up]
Retrieval means looking things up.
[Visual: stock data pipeline animation, glowing connected nodes]
Tools let the model act: search, send an email, update a record.
[Visual: stock digital data flow, blue light]
Memory keeps track of what it has done.

[Pause]

[On-Screen Text: Goal → Plan → Use tool → Check result → Repeat or Stop · Human checkpoint]

[Visual: stock three robot arms pick, inspect and place parcels]
Then comes the loop. Anthropic says agents "are typically just LLMs using tools based on environmental feedback in a loop".
[Visual: list The agent loop | Plan a step | Take it | Check the result | Choose the next]
In plain words: plan a step, take it, check the result, choose the next one.
[Visual: title Fixed steps vs its own route]
In a workflow, programmers fix the steps in advance. In an agent, the model chooses its own steps.

[On-Screen Text: Workflow = fixed steps · Agent = the model picks the route]

[Visual: stock chain of linked nodes animation]
Here's the difference in practice. A workflow is like a printed form: the same boxes, in the same order, every time.
[Visual: stock neural network animation, glowing nodes]
An agent is handed a goal and works out the route. [Pause]
[Visual: title Dynamically direct their own processes]
Anthropic's own words: agents "dynamically direct their own processes and tool usage". That freedom is the point, and also the risk.

[Pause]

[On-Screen Text: Mira, UAE: unveiled 23 Nov 2026 · public launch planned for March 2027]

[Visual: source b9b601e163]
Here's a real example. In November 2026, the UAE government unveiled Mira, an agent for government services.
[Visual: list Mira's first services | Residency | ID | Passports | Education | Health]
Its public launch is planned for March 2027, starting with residency, ID, passports, education and health. [Pause]
[Visual: title Submits them on their behalf]
Officials say Mira holds people's documents "and submits them on their behalf".

[Pause]

[Visual: stock Drone over a Gulf corniche at blue hour]
The UAE government's own guide gives a clear test.
[Visual: list The UAE guide's test | Understands your request | Works out the steps | Asks for approval | Follows through]
An agent understands your request, works out the steps, asks for approval when needed, and follows through.

[Pause]

[Visual: title The simplest solution possible]
Anthropic adds a caution: look for "the simplest solution possible".
[Visual: stock receipt printer beside server rack feeding blank paper onto a floor pile]
Agents "often trade latency and cost for better task performance". Latency means waiting time.
[Visual: title Compounding errors]
Autonomy also brings "the potential for compounding errors": a small early mistake grows with each step. [Pause]
[Visual: list Anthropic's guardrails | Maximum rounds | Human checkpoints]
So Anthropic recommends limits, such as a maximum number of rounds, and checkpoints where the agent pauses for a human.

[Visual: stock software testing code terminal]
It also recommends "extensive testing in sandboxed environments". A sandbox is a closed copy of your systems, where a mistake costs nothing.

[Section: Inside the loop: one errand, step by step]

[Visual: title Part 2 of 7: Inside the loop, one errand step by step]
Part two: inside the loop, step by step.

[Visual: stock slow motion light trails over a circuit board]
Let's slow the loop down, and follow one errand from start to finish.

[On-Screen Text: Illustration: an agent renewing a company's trade licence]

[Visual: title Renew the trade licence]
Picture a made-up trading company in Dubai. Its office manager asks an agent to renew the company's trade licence.

[Pause]

[Visual: list The plan | Find the licence | Check what's needed | File | Pay | Confirm]
Step one is the goal. The agent turns "renew our licence" into a plan: find the licence, check what's needed, file, pay, confirm.

[Visual: stock robot shuttle pulls glowing gold bin from storage aisle]
Step two is retrieval. It looks up the licence number and expiry date in the company's records. It can only see the records it has been given access to.

[Pause]

[Visual: stock cursor moving on a computer screen]
Step three uses a tool. The agent opens the licensing service and fills in the form. Then it checks the result: did the page accept the details, or show an error?

[Visual: title Environmental feedback]
If there's an error, the loop goes round again. It reads the message, fixes the field and tries once more. That is the "environmental feedback" Anthropic describes.

[Pause]

[On-Screen Text: High-impact step → pause for human approval]

[Visual: stock AI model capsules at sealed amber release gate, one held]
Step four is the fee. Paying is a high-impact action, so a well-built agent stops here and asks a person to approve. The UAE's guide says an agent should "ask for your approval when needed".

[Visual: title Check, save the receipt, stop]
Step five is the check, and the stop. The agent confirms the renewal went through, saves the receipt and tells the manager. Then it ends, instead of looping on.

[Pause]

[On-Screen Text: Where it goes wrong: wrong record · small error grows · hidden instruction]

[Visual: list Where it goes wrong | Wrong record | Too many steps | Hidden instructions]
Where can this go wrong? In three places.
[Visual: stock database server racks, close-up]
First, the wrong record. If it picks last year's licence, every later step builds on that mistake. That's the compounding error Anthropic warns about.

[Pause]

[Visual: stock network nodes branching animation]
Second, length. Each extra step is one more chance to slip. That's why long tasks fail more often, as the tests in the next chapter show.

[Visual: title Hidden instructions inside a document]
Third, the documents themselves. If an uploaded file carries hidden instructions, the agent may treat them as orders. That's the security hole we'll come to.

[Pause]

[Visual: list What the person still does | Sets the goal | Grants access | Approves payment | Reads the receipt]
Notice what the person still does: sets the goal, grants the access, approves the payment and reads the receipt.
[Visual: stock blue-hour Gulf office, blue task tiles leave screen, gold arrives]
The agent does the clicking in between.
[Visual: title One emirate has done this renewal for real]
And, as we'll see, one emirate has already done this kind of renewal for real.

[Section: How good are they really?]

[Visual: title Part 3 of 7: How good are they really?]
Part three: how good are they really?

[Visual: stock CMM probe checks a row of machined parts; one stopped]
Let's see what the tests say, when researchers check agents carefully.

Researchers use benchmarks: standard test sets for comparing systems fairly.
[Visual: source 6bc47f6f7f]
One is called OSWorld.
[Visual: number 369 | real computer tasks on Windows, macOS and Linux]
In April 2024, its authors gave agents 369 real computer tasks on Windows, macOS and Linux.

[On-Screen Text: OSWorld, April 2024: humans 72.36% · best model 12.24%]

[Visual: number 72% | humans' completion rate]
Humans completed more than 72 per cent. [Pause]
[Visual: number 12 | best model's success rate, percent]
The best model at the time? Just over 12. The authors said it struggled to find the right thing on screen, and to know how the software works.

[Pause]

[Visual: source 3eef4b104b]
OSWorld 2.0 followed in June 2026.
[Visual: number 108 | workflows, each about an hour and a half for a person]
Each of its 108 workflows takes a person about an hour and a half. [Pause]
[Visual: title Top agent: Claude Opus 4.8]
The top agent was Anthropic's Claude Opus four point eight.
[Visual: number 20% | tasks fully completed]
It fully completed just over 20 per cent of tasks, with a partial score of almost 55.

[On-Screen Text: OSWorld 2.0: ~318 tool calls per task vs ~30 in the original]

[Visual: stock abstract artificial intelligence animation, blue particles]
Why is it so much harder? Length.
[Visual: number 318 | tool calls per task, against about 30 in the original]
The authors say a task needs about 318 tool calls on average, against about 30 in the original OSWorld. [Pause]
[Visual: title Still far from professional-level]
Every call is one more chance for a small error to compound. Their verdict: agents are "still far from professional-level" at computer use.

[Visual: number 13% | OpenAI's GPT-5.5 plateau]
They also found that OpenAI's GPT-5.5 plateaus near 13 per cent.
[Visual: stock switch room energy meters spinning, copper busbars, cyan server-hall door]
It is far more efficient with tokens, the chunks of text a model reads and writes, which drive the bill.

[Pause]

[Visual: title METR: the time horizon]
A second yardstick comes from METR, a research group that measures AI abilities.
[Visual: title Time horizon: the longest task finished half the time]
It calls this one the "time horizon": the longest task, measured in human time, that an agent finishes about half the time.

[Pause]

[Visual: number 4 minutes | tasks models almost always finished]
In March 2025, METR found models almost always succeeded on tasks taking people under four minutes.
[Visual: number under 10% | success on tasks over about four hours]
On tasks over about four hours, they succeeded under 10 per cent of the time. [Pause]
[Visual: number 2 minutes | one model's horizon for making coffee]
And for something physical, METR put one model's horizon for making coffee in a real kitchen at only about two minutes.

[Pause]

[On-Screen Text: Time horizon ≠ hours of work you can hand over (METR)]

[Visual: stock AI neural network, glowing nodes and light paths]
A common misreading needs clearing up here, and METR does it itself. One of its authors writes that the time horizon "is not the length of time AIs can work independently". [Pause]
[Visual: title Half the time, it still fails]
A horizon of a few hours does not mean you can delegate tasks of that length. Half the time, by definition, the agent still fails.

[Pause]

[Visual: number 98% | success rate some critical tasks need]
And METR notes that some reliability-critical tasks need success rates of 98 per cent or more "to be worth automating".
[Visual: title A coin flip is no use]
Think of a payroll run, or a customs declaration. A coin-flip success rate is no use there.

[Visual: title Error bars: a factor of two]
METR also says its estimates have historically carried error bars of about a factor of two in each direction. [Pause]
[Visual: number 40 to 100 times | lower horizons on visual computer-use tasks]
And on visual computer-use tasks, where the agent works through a screen, its horizons are 40 to 100 times lower.

[Pause]

[On-Screen Text: METR, Nov 2026: often match skilled humans at coding · weaker judgment without clear feedback]

[Visual: stock programmer typing code on monitors]
In November 2026, METR said models usually match or outperform skilled humans on its coding and optimisation tasks.
[Visual: title Weaker judgment without clear feedback]
But without clear feedback, agents "appear to have worse judgment than human experts".

[On-Screen Text: METR, Nov 2026: horizons doubling roughly every 3.6 months]

[Visual: number 3.6 months | how often horizons were doubling]
The same update puts the pace on record. On METR's newer task suites, horizons were doubling roughly every 3.6 months, as of November 2026. [Pause]
[Visual: title A record, not a forecast]
That measures the past. It is not a forecast.

[Pause]

[Visual: stock hologram scanning a data cube animation]
One more finding matters to anyone planning to let one AI check another. METR found AI judges overrated work from models as strong as, or stronger than, themselves.
So an AI checker is no full substitute for a human reviewer.

[Pause]

[Visual: source b05e2f3f4b]
Think of Mira, submitting residents' documents. Long, on-screen work like that is exactly where every large deployment, here and elsewhere, has to manage the gap.

[Section: The new security hole]

[Visual: title Part 4 of 7: The new security hole]
Part four: the new security hole.

[Visual: stock digital padlock cybersecurity animation]
Now for the risk security teams worry about most.

[On-Screen Text: Prompt injection: OWASP risk no. 1 (LLM01, 2025)]

[Visual: title Prompt injection: risk number one]
OWASP, the open security standards community, ranks prompt injection as risk number one in its 2025 list for AI language applications.
[Visual: stock digital data streams crossing, blue and red]
Prompt injection means slipping an AI instructions it was never meant to follow.
[Visual: title Indirect: hidden orders in files]
The dangerous kind is indirect: hidden orders ride inside a website or file the model reads.

[Visual: stock binary code scrolling on screen]
OWASP adds that these instructions "do not need to be human-visible". Text a person never sees can still be read by the model. [Pause]
[Visual: title What the agent may touch]
And how bad an injection gets depends, OWASP says, on "the agency with which the model is architected". Put simply: what the agent is allowed to touch.

[Pause]

[Visual: generated glass corridor of doors with glowing paper notes, a floating keycard, slow dolly]
Picture a new office runner with the company credit card and a master key. They follow the boss's errand list. But they also read every note taped to every door they pass.
[Visual: title Notes can give orders]
If one note says, "the boss also wants you to drop the card here", a careless runner obeys.

[Pause]

[On-Screen Text: OpenAI: prompt injection is like phishing, aimed at the AI]

[Visual: source 39f8d47cf4]
OpenAI, the company behind ChatGPT, compares prompt injection to phishing emails, except the target is the AI, not you. [Pause]
[Visual: title Hidden order in an email]
Its example: you ask an agent to answer your overnight emails. One email, from an attacker, tells it to find your bank statements and send them out.

[Visual: stock macro patch cords, one pulse stopped at an inline filter]
OpenAI says "these risks increase as AIs have access to more sensitive data and take on more initiative and longer tasks".
[Visual: title More useful, bigger target]
In other words, the more useful the agent, the bigger the target.

[Pause]

[Visual: title An age-old security problem]
NIST, the US government's standards agency, calls this "the latest incarnation of an age-old computer security problem".
[Visual: stock digital data streams, two colours mixing]
The system can't separate trusted instructions from untrusted data.

[Pause]

[On-Screen Text: NIST, Jan 2025: attack success 11% → 81% (one test model, not a ranking)]

[Visual: number 11% | strongest existing attack success rate]
In January 2025, NIST tested an agent built on an upgraded Claude model. The strongest existing attack worked 11 per cent of the time. [Pause]
[Visual: number 81% | success of attacks designed for that model]
Attacks designed for that model worked 81 per cent of the time.
[Visual: title Old defences, new attacks]
NIST chose that model for its test; it is not a ranking. The lesson: a model that resists old attacks can still fall to new ones.

[Visual: stock empty marble bank hall at night, one terminal glowing]
NIST ran those tests in simulated settings, including a mock bank, using an open-source test kit called AgentDojo. [Pause]
[Visual: title The sandbox idea again]
It's the sandbox idea again: the agent is attacked in a safe copy first, before a real attacker gets the chance.

[Pause]

[On-Screen Text: NIST, March 2026: 250,000+ attempts · 400+ people · all 13 models hijacked at least once]

[Visual: title NIST: a public attack competition]
NIST then analysed a public competition, published in March 2026.
[Visual: number 250,000+ | attack attempts by more than 400 people]
More than 400 people made more than 250,000 attack attempts. [Pause]
[Visual: number 13 | advanced models, each broken at least once]
At least one attack worked against every one of the 13 most advanced models tested.
[Visual: title Smarter is not always safer]
NIST also found that resistance "did not correlate uniformly with model capability". A smarter model is not automatically a safer one.

[Pause]

[Visual: title OWASP: no fool-proof prevention known]
OWASP says "it is unclear if there are fool-proof methods of prevention". So the aim is to limit the damage.
[Visual: title Excessive agency: more freedom than the job needs]
That is why OWASP also warns of excessive agency: an agent with more tools, permissions or freedom than the job needs.
[Visual: stock glowing padlock on circuit board animation]
A tool meant to read documents that can also delete them is a master key for a one-door errand.

[Pause]

[Visual: title A hard, open problem]
The AI labs agree the problem is open. OpenAI calls robustness to these attacks "a hard, open problem". [Pause]
[Visual: list OpenAI's layers of defence | Model training | Attack testing | AI monitors | Product safeguards]
It describes layers of defence instead: training the model to rank whose instructions count, automated attack testing, AI monitors and product safeguards.
[Visual: title NIST: every model tested was broken at least once]
Layers matter because, in NIST's competition, every model tested was broken at least once.

[Pause]

[On-Screen Text: "Cybersecurity cannot be an afterthought in the adoption of AI" (DESC)]

[Visual: stock concrete vault blast door opens onto caged server racks]
In Dubai, the Dubai Electronic Security Center is the emirate's cybersecurity body.
[Visual: title Yousuf Hamad Al Shaibani, CEO of Dubai Electronic Security Center]
Its chief executive, Yousuf Hamad Al Shaibani, puts it plainly: "Cybersecurity cannot be an afterthought in the adoption of AI."

[Section: Where agents work, and the bill]

[Visual: title Part 5 of 7: Where agents work, and the bill]
Part five: where agents work, and the bill.

[Visual: stock engineers and sales team at a long table, laptops, wall screen of node diagrams, dusk]
So where do companies actually use agents, and what does that cost?

[On-Screen Text: McKinsey, Nov 2025: 23% scaling · 39% experimenting · no more than 10% in any function]

[Visual: title McKinsey survey, November 2025]
McKinsey, the consulting firm, published a survey in November 2025.
[Visual: number 23% | scaling an agentic AI system somewhere]
23 per cent of respondents said their organisations were scaling an agentic AI system somewhere.
[Visual: number 39% | experimenting with agents]
Another 39 per cent were experimenting. [Pause]
[Visual: number 10% | the most scaling in any single function]
But in any single business function, no more than 10 per cent said they were scaling. Many trials, few at scale.

Where are those trials?
[Visual: list Where agents are most common | IT service desk | Knowledge management]
McKinsey found agents most common in IT, for example running the service desk, and in knowledge management, such as deep research. [Pause]
[Visual: list Highest use by industry | Technology, media, telecoms | Healthcare]
By industry, use was highest in technology, media and telecoms, and in healthcare.

[Pause]

[Visual: list Where success can be measured | Customer support | Coding]
Anthropic points to customer support and coding, where success can be measured. Even for code, it says, "human review remains crucial".

[Pause]

[Visual: title A first project: IT service desk]
So what might a sensible first project look like for a made-up telecom operator in Riyadh?
[Visual: list A good first project | High volume | Clear right answers | Easy to check]
Think of IT service-desk tickets: high volume, clear right answers, and every result easy to check. [Pause]
[Visual: title Long and open-ended: weakest]
A long, open-ended job with no clear test of success sits at the other end. That's where agents, by the evidence we've seen, are weakest.

[Pause]

[On-Screen Text: Gartner prediction, June 2025: over 40% of agentic AI projects cancelled by end-2027]

[Visual: number over 40% | agentic AI projects predicted cancelled by end of 2027]
Now the bill. In June 2025, Gartner, the research and advisory firm, predicted that over 40 per cent of agentic AI projects will be cancelled by the end of 2027.
[Visual: list Gartner's reasons | Escalating costs | Unclear business value | Inadequate risk controls]
Its reasons were "escalating costs, unclear business value or inadequate risk controls".

[Visual: title Every round is another call]
The cost part follows from the loop. Every round is another call to the model, which is why Anthropic warns that agents trade cost and waiting time for better results.

[Pause]

[On-Screen Text: Gartner prediction: 15%+ of day-to-day work decisions by agentic AI by 2028 (0% in 2024)]

[Visual: number 15% | day-to-day work decisions made by agentic AI by 2028]
But Gartner's view cuts both ways. It also predicts that at least 15 per cent of day-to-day work decisions will be made autonomously by agentic AI by 2028. [Pause]
[Visual: number 0 | share of such decisions in 2024]
In 2024, it put that share at zero.

[Pause]

[Visual: title Agent washing]
Gartner also warned of "agent washing": existing assistants, RPA tools, meaning robotic process automation, and chatbots rebranded as agents.
[Visual: number 130 | real agentic AI vendors, by Gartner's estimate]
It estimated only about 130 of the thousands of agentic AI vendors were real. [Pause]
[Visual: stock tabbed contract under lamp, vendor laptop, Gulf boardroom night]
So when a vendor pitches an agent, it's fair to ask: what can it actually do on its own?

McKinsey's definition makes a useful filter.
[Visual: list McKinsey's filter | Acting in the real world | Planning | Executing multiple steps]
Agents are systems "capable of acting in the real world, planning and executing multiple steps in a workflow". A chatbot that only answers questions doesn't pass that test.

[Section: Keeping a human hand on the wheel]

[Visual: title Part 6 of 7: Keeping a human hand on the wheel]
Part six: keeping a human hand on the wheel.

[Visual: stock empty Gulf council chamber, mashrabiya sunlight, glowing display wall]
So how do you keep control, and what are governments in the region building?

[On-Screen Text: Before you give an agent the keys: least privilege · approval for big actions · audit log · stop button]

[Visual: title OWASP: least privilege]
The fixes match our runner. OWASP says to give agents only the tools and permissions they need.
[Visual: title A human approves high-impact actions]
It also says to "require a human to approve high-impact actions before they are taken".
[Visual: list The runner's safeguards | The right keys | A spending limit | A call before big payments]
For our runner, that means the right keys, a spending limit, and a call to the boss before big payments.

[Pause]

[On-Screen Text: EU AI Act, Article 14: override, reverse, stop button · beware automation bias]

[Visual: stock thick open law book on a walnut lectern, lattice sunlight across pages]
Europe has written this into law for high-risk AI systems. Article 14 of the EU AI Act says the people overseeing them must be able to "disregard, override or reverse the output". [Pause]
[Visual: title A stop button]
They must also be able to stop the system, through "a stop button or a similar procedure".

[Visual: title Automation bias]
Article 14 also names a quieter risk: "automation bias". That's the habit of trusting a machine because it is usually right. [Pause]
[Visual: generated a single glowing approval switch on a dark console, slow push-in]
An approval step only protects you if the person approving actually reads what they approve.

[Pause]

[Visual: title Emirates NBD: the hard part is control]
Emirates NBD, a UAE bank, says the hard problem "is not calling a large language model".
[Visual: list The hard part | Access | Data | Audit | Human oversight]
The hard part is controlling access, data and audit, and "where human oversight is enforced for material actions".
[Visual: title Born governed]
The bank says agents built on its Leap framework are "born governed".

[Pause]

[On-Screen Text: UAE Cabinet framework, spring 2026: 50% of government sectors and services on agentic AI · two-year target]

[Visual: number 50% | government sectors, services and operations on agentic AI in two years]
In spring 2026, the UAE Cabinet announced a framework with a two-year target: to move 50 per cent of government sectors, services and operations to agentic AI. [Pause]
[Visual: title Mira: first product of the National Committee]
Mira is the first product of its National Committee for Agentic AI.

[Visual: title Phased rollout, continuous assessment]
The Cabinet says the rollout is phased across ministries, "based on continuous performance and impact assessment". [Pause]
[Visual: source 9cc9056343]
Khaleej Times reports that more than 1,000 federal officials work on Mira. All government services are due on it before the end of 2027.
[Visual: source b9b601e163]
In one demonstration reported by The National, it guided a worker in Tagalog.

[Pause]

[On-Screen Text: TAMM, Abu Dhabi: satisfaction 78% (2022) → 94.5% · service cost down 30%]

[Visual: list TAMM AutoGov | Renews licences | Settles payments | Books appointments]
Abu Dhabi says its TAMM AutoGov service renews licences, settles payments and books routine healthcare appointments without being asked. [Pause]
[Visual: number 94.5% | customer satisfaction, up from 78% in 2022]
It says TAMM's customer satisfaction rose from 78 per cent in 2022 to 94.5, and the cost of providing services fell by 30 per cent.

[Pause]

[Visual: source c0bcb8595d]
In July 2026, according to WAM, the UAE's state news agency, Ajman completed the UAE's first government trade-licence renewal using agentic AI.

[Pause]

[Visual: number 16 of 21 | DEWA services made autonomous in under 90 days]
In October 2026, WAM reported that the Dubai Electricity and Water Authority, known as DEWA, turned 16 of its 21 services into AI-enhanced, autonomous services in under 90 days.

[Visual: title Human oversight remains essential]
WAM is also clear about the limits. It says approvals, data protection, handling exceptions "and maintaining human oversight where required remain essential".

[Pause]

[Visual: list Mahboub in one conversation | Pay a vehicle fine | Renew a registration]
And Dubai's roads authority says its assistant, Mahboub, can pay a vehicle fine and then renew a registration in one conversation.

[Pause]

[On-Screen Text: Dubai Future Foundation accelerator, Oct 2026: 33 entities · 300+ use cases]

[Visual: title Dubai Future Foundation accelerator]
Dubai is also testing widely before it builds. The Dubai Future Foundation launched an agentic AI accelerator for government services in October 2026. [Pause]
[Visual: number 33 | Dubai government entities in the accelerator]
It brings together 33 Dubai government entities, assessing more than 300 public-facing uses.

[Pause]

[On-Screen Text: Saudi Arabia: smart assistant via SDAIA, planned for Q1 2027]

[Visual: photo Abdullah Alswaha | Abdullah Alswaha, Saudi Minister of Communications and IT]
In Saudi Arabia, His Excellency Abdullah Alswaha, Minister of Communications and Information Technology, announced a smart assistant for every citizen, planned for the first quarter of 2027.
[Visual: title SDAIA: Saudi Data and AI Authority]
It comes through SDAIA, the Saudi Data and AI Authority.
[Visual: stock concentric voice waveform rings flowing into a glass AI core]
It works by voice in local dialects, for services like passport renewal, vaccinations and school registration.

[Visual: source 99be48fd79]
The Saudi Press Agency quotes Alswaha: an initial trial with 500 users will expand to thousands before launch. [Pause]
[Visual: title Launch scope depends on the pilot]
And Sabq, a Saudi news site, notes that the launch scope depends on the results of that pilot.

[Pause]

[On-Screen Text: Wissam's view]

[Visual: title Wissam's view]
This next part is my personal view.

[Pause]

[Visual: stock museum relief model of Arabian Peninsula, Gulf capitals linked by light]
It moves me to see governments in our region putting agents in front of residents, in their own languages and dialects.

[Pause]

[Visual: title Short steps yes, long jobs not yet]
But the evidence here is clear about where agents are today. They do well on short steps you can check. They struggle with long jobs and unclear feedback.

[Pause]

[Visual: list Projects I'd trust | One defined process | Every action written down | Big actions approved]
So the projects I'd trust most start small: one well-defined process, every action written down, the big ones marked for a person to approve.
[Visual: title Audit log, stop button, measured results]
Then an audit log, a stop button, and results measured before anyone hands over more keys.

[Pause]

[On-Screen Text: Which action would you never let an agent take alone?]

[Visual: stock trainees at laptops from behind, glowing agent graph above desks]
My question for you: in your organisation, which action would you never let an agent take alone?

[Section: The bottom line]

[Visual: title Part 7 of 7: The bottom line]
And the last part: the bottom line.

[Visual: list Three things to remember | Agents act | Long tasks still fail | Limit keys, add approval]
Three things to remember.

One: a chatbot answers, an agent acts. An agent is a language model with tools, running a loop of plan, act and check.

[Pause]

[Visual: stock slow data stream light trails on dark glass]
Two: agents are improving fast. But on long, on-screen work they still fail often, and their judgment is weaker without clear feedback.

[Pause]

[Visual: stock digital shield network protection animation]
Three: prompt injection has no proven fool-proof fix. So limit an agent's keys, require approval for big actions, and keep a stop button.

[Pause 2s]

[Face]
This episode is part of our series, AI Explained. You'll find the whole series on the channel.
If this helped, please like the video, then subscribe and comment.
