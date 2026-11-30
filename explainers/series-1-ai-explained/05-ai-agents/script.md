[On-Screen Text: OSWorld 2.0, June 2026: best agent fully completed 20.6% of long office tasks]

A chatbot answers. An agent acts. But on long office tasks, the best agent tested in 2026 fully completed only about one in five. Here's what agents can do, and what they can't yet.

[Pause]

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Pause]

[Section: From chatbot to agent]

Both usually run on a large language model, or LLM. That's an AI trained on huge amounts of text.

[On-Screen Text: Anthropic: LLM + retrieval + tools + memory]

Anthropic, the AI company behind the Claude models, says the building block is an LLM "enhanced with augmentations such as retrieval, tools, and memory". Retrieval means looking things up. Tools let the model act: search, send an email, update a record. Memory keeps track of what it has done.

[Pause]

[On-Screen Text: Goal → Plan → Use tool → Check result → Repeat or Stop · Human checkpoint]

Then comes the loop. Anthropic says agents "are typically just LLMs using tools based on environmental feedback in a loop". In plain words: plan a step, take it, check the result, choose the next one. In a workflow, programmers fix the steps in advance. In an agent, the model chooses its own steps.

[Pause]

[On-Screen Text: Mira, UAE: unveiled 23 Nov 2026 · public launch planned for March 2027]

Here's a real example. In November 2026, the UAE government unveiled Mira, an agent for government services. Its public launch is planned for March 2027, starting with residency, ID, passports, education and health. [Pause] Officials say Mira holds people's documents "and submits them on their behalf".

[Pause]

The UAE's own guide gives a clear test. An agent understands your request, works out the steps, asks for approval when needed, and follows through.

[Pause]

Anthropic adds a caution: look for "the simplest solution possible". Agents "often trade latency and cost for better task performance". Latency means waiting time. Autonomy also brings "the potential for compounding errors": a small early mistake grows with each step. [Pause] So Anthropic recommends limits, such as a maximum number of rounds, and checkpoints where the agent pauses for a human.

[Section: How good are they really?]

So how well do agents perform when researchers test them carefully?

Researchers use benchmarks: standard test sets for comparing systems fairly. One is called OSWorld. In April 2024, its authors gave agents 369 real computer tasks on Windows, macOS and Linux.

[On-Screen Text: OSWorld, April 2024: humans 72.36% · best model 12.24%]

Humans completed more than 72 per cent. [Pause] The best model at the time? Just over 12. The authors said it struggled to find the right thing on screen, and to know how the software works.

[Pause]

OSWorld 2.0 followed in June 2026. Each of its 108 workflows takes a person about an hour and a half. [Pause] The top agent was Anthropic's Claude Opus four point eight. It fully completed just over 20 per cent of tasks, with a partial score of almost 55.

[Pause]

A second yardstick comes from METR, a research group that measures AI abilities. It calls this one the "time horizon": the longest task, measured in human time, that an agent finishes about half the time.

[Pause]

In March 2025, METR found models almost always succeeded on tasks taking people under four minutes. On tasks over about four hours, they succeeded under 10 per cent of the time. [Pause] And for something physical, METR put one model's horizon for making coffee in a real kitchen at only about two minutes.

[Pause]

[On-Screen Text: METR, Nov 2026: often match skilled humans at coding · weaker judgment without clear feedback]

In November 2026, METR said models usually match or outperform skilled humans on its coding and optimisation tasks. But without clear feedback, agents "appear to have worse judgment than human experts".

[Pause]

Think of Mira, submitting residents' documents. Long, on-screen work like that is exactly where every large deployment, here and elsewhere, has to manage the gap.

[Section: The new security hole]

Now for the risk security teams worry about most.

[On-Screen Text: Prompt injection: OWASP risk no. 1 (LLM01, 2025)]

OWASP, the open security standards community, ranks prompt injection as risk number one in its 2025 list for AI language applications. Prompt injection means slipping an AI instructions it was never meant to follow. The dangerous kind is indirect: hidden orders ride inside a website or file the model reads.

[Pause]

Picture a new office runner with the company credit card and a master key. They follow the boss's errand list. But they also read every note taped to every door they pass. If one note says, "the boss also wants you to drop the card here", a careless runner obeys.

[Pause]

NIST, the US government's standards agency, calls this "the latest incarnation of an age-old computer security problem". The system can't separate trusted instructions from untrusted data.

[Pause]

[On-Screen Text: NIST, Jan 2025: attack success 11% → 81% (one test model, not a ranking)]

In January 2025, NIST tested an agent built on an upgraded Claude model. The strongest existing attack worked 11 per cent of the time. [Pause] Attacks designed for that model worked 81 per cent of the time. NIST chose that model for its test; it is not a ranking. The lesson: a model that resists old attacks can still fall to new ones.

[Pause]

[On-Screen Text: NIST, March 2026: 250,000+ attempts · 400+ people · all 13 models hijacked at least once]

NIST then analysed a public competition, published in March 2026. More than 400 people made more than 250,000 attack attempts. [Pause] At least one attack worked against every one of the 13 most advanced models tested. NIST also found that resistance "did not correlate uniformly with model capability". A smarter model is not automatically a safer one.

[Pause]

OWASP says "it is unclear if there are fool-proof methods of prevention". So the aim is to limit the damage. That is why OWASP also warns of excessive agency: an agent with more tools, permissions or freedom than the job needs. A tool meant to read documents that can also delete them is a master key for a one-door errand.

[Section: Where agents work, and the bill]

Next, where companies use agents, and what that costs.

[On-Screen Text: McKinsey, Nov 2025: 23% scaling · 39% experimenting · no more than 10% in any function]

McKinsey, the consulting firm, published a survey in November 2025. Twenty-three per cent of respondents said their organisations were scaling an agentic AI system somewhere. Another 39 per cent were experimenting. [Pause] But in any single business function, no more than 10 per cent said they were scaling. Many trials, few at scale.

[Pause]

Anthropic points to customer support and coding, where success can be measured. Even for code, it says, "human review remains crucial".

[Pause]

[On-Screen Text: Gartner prediction, June 2025: over 40% of agentic AI projects cancelled by end-2027]

Now the bill. In June 2025, Gartner, the research and advisory firm, predicted that over 40 per cent of agentic AI projects will be cancelled by the end of 2027. Its reasons were "escalating costs, unclear business value or inadequate risk controls".

[Pause]

Gartner also warned of "agent washing": existing assistants, RPA tools, meaning robotic process automation, and chatbots rebranded as agents. It estimated only about 130 of the thousands of agentic AI vendors were real. [Pause] So when a vendor pitches an agent, it's fair to ask: what can it actually do on its own?

[Section: Keeping a human hand on the wheel]

Finally, how to keep control, and what governments in the region are building.

[On-Screen Text: Before you give an agent the keys: least privilege · approval for big actions · audit log · stop button]

The fixes match our runner. OWASP says to give agents only the tools and permissions they need. It also says to "require a human to approve high-impact actions before they are taken". For our runner, that means the right keys, a spending limit, and a call to the boss before big payments.

[Pause]

Emirates NBD, a UAE bank, says the hard problem "is not calling a large language model". The hard part is controlling access, data and audit, and "where human oversight is enforced for material actions". The bank says agents built on its Leap framework are "born governed".

[Pause]

[On-Screen Text: UAE Cabinet framework, spring 2026: 50% of government sectors and services on agentic AI · two-year target]

In spring 2026, the UAE Cabinet announced a framework with a two-year target: to move 50 per cent of government sectors, services and operations to agentic AI. [Pause] Mira is the first product of its National Committee for Agentic AI.

[Pause]

[On-Screen Text: TAMM, Abu Dhabi: satisfaction 78% (2022) → 94.5% · service cost down 30%]

Abu Dhabi says its TAMM AutoGov service renews licences, settles payments and books routine healthcare appointments without being asked. [Pause] It says TAMM's customer satisfaction rose from 78 per cent in 2022 to 94.5, and the cost of providing services fell by 30 per cent.

[Pause]

In October 2026, WAM, the UAE's state news agency, reported that the Dubai Electricity and Water Authority, known as DEWA, turned 16 of its 21 services into AI-enhanced, autonomous services in under 90 days.

[Pause]

WAM also says Ajman completed the UAE's first government trade-licence renewal using agentic AI, in July 2026. And Dubai's roads authority says its assistant, Mahboub, can pay a vehicle fine and then renew a registration in one conversation.

[Pause]

[On-Screen Text: Saudi Arabia: smart assistant via SDAIA, planned for Q1 2027]

In Saudi Arabia, His Excellency Abdullah Alswaha, Minister of Communications and Information Technology, announced a smart assistant for every citizen, planned for the first quarter of 2027. It comes through SDAIA, the Saudi Data and AI Authority. It works by voice in local dialects, for services like passport renewal, vaccinations and school registration.

[Pause]

[On-Screen Text: Wissam's view]

This next part is my personal view, not my employer's. [DRAFT VIEW: founder to confirm]

[Pause]

It moves me to see governments in our region putting agents in front of residents, in their own languages and dialects.

[Pause]

But the evidence here is clear about where agents are today. They do well on short steps you can check. They struggle with long jobs and unclear feedback.

[Pause]

So the projects I'd trust most start small: one well-defined process, every action written down, the big ones marked for a person to approve. Then an audit log, a stop button, and results measured before anyone hands over more keys.

[Pause]

My question for you: in your organisation, which action would you never let an agent take alone?

[Section: The bottom line]

Three things to remember.

One: a chatbot answers, an agent acts. An agent is a language model with tools, running a loop of plan, act and check.

[Pause]

Two: agents are improving fast. But on long, on-screen work they still fail often, and their judgment is weaker without clear feedback.

[Pause]

Three: prompt injection has no proven fool-proof fix. So limit an agent's keys, require approval for big actions, and keep a stop button.

[Pause 2s]

Next in AI Explained: hallucinations, and why AI makes things up. If this helped, please like the video, then subscribe and comment.
