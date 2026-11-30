[On-Screen Text: Mira, UAE: public from March 2027]

From March 2027, the UAE says an AI agent will submit official documents for you. [Pause] So what is an agent, and how far can you trust one with real work? By the end, you'll know both.

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Pause]

[Section: From chatbot to agent]

First, what actually makes something an agent.

A chatbot answers. An agent acts.

[Pause]

Both usually run on a large language model, or LLM. That's an AI trained on huge amounts of text.

[On-Screen Text: Anthropic: LLM + retrieval + tools + memory]

Anthropic, the AI company behind the Claude models, says the building block is an LLM "enhanced with augmentations such as retrieval, tools, and memory".

[Pause]

Retrieval means looking things up. Tools let the model act: search, send an email, update a record. Memory keeps track of what it has done.

[Pause]

[On-Screen Text: Goal → Plan → Use tool → Check result → Repeat or Stop · Human checkpoint]

Then comes the loop. Anthropic says agents "are typically just LLMs using tools based on environmental feedback in a loop". In plain words: plan a step, take it, check the result, choose the next one.

[Pause]

Agents can also pause at checkpoints for a human.

[On-Screen Text: Chatbot answers · Workflow follows a fixed script · Agent chooses its own steps]

Anthropic also separates two designs. In a workflow, programmers fix the steps in advance. In an agent, the model chooses its own steps and tools.

[Pause]

The UAE government's guide puts it plainly. An agent understands your request, works out the steps, asks for approval when needed, and follows through.

For the region, that matters now. [Pause] When a Gulf ministry says agent, it should mean a system that acts on your behalf and checks with you, not a rebranded chatbot.

[Pause]

Anthropic adds a caution: look for "the simplest solution possible". Agents "often trade latency and cost for better task performance". Latency means waiting time. Autonomy also brings "the potential for compounding errors": a small early mistake grows with each step.

[Pause]

So Anthropic recommends limits, such as a maximum number of rounds.

[Section: How good are they really?]

Next, how well agents perform when researchers test them carefully.

Researchers use benchmarks: standard test sets for comparing systems fairly. One is called OSWorld.

[Pause]

In April 2024, its authors gave agents 369 real computer tasks on Ubuntu, Windows and macOS.

[On-Screen Text: OSWorld, April 2024: humans over 72.36% · best model 12.24%]

[Pause] Humans completed over 72.36 per cent. [Pause] The best model at the time managed 12.24 per cent. The authors said it struggled with "GUI grounding and operational knowledge". That means finding the right thing on screen, and knowing how the software works.

[Pause]

OSWorld 2.0 followed in June 2026. Its 108 workflows each take a person a median of about 1.6 hours.

[On-Screen Text: OSWorld 2.0, June 2026: best agent 20.6% complete · 54.8% partial]

As of June 2026, the top agent was Anthropic's Claude Opus 4.8. [Pause] It fully completed only 20.6 per cent of tasks, with a partial score of 54.8 per cent.

[Pause]

A second yardstick comes from METR, a research group that measures AI abilities. It calls this one the "time horizon". Start with how long a task takes a human expert. The horizon is the longest task an agent finishes about half the time.

[Pause]

In March 2025, METR found models almost always succeeded on tasks taking people under 4 minutes. [Pause] On tasks over about 4 hours, they succeeded under 10 per cent of the time.

[Pause]

In November 2026, METR said horizons on its newer tasks were doubling roughly every 3.6 months. That describes past progress, not a forecast.

[Pause]

A METR author also warns that the horizon "is not the length of time AIs can work independently". [Pause] Some tasks, METR notes, need 98 per cent success or more to be worth automating. For visual computer use, horizons are 40 to 100 times lower.

[Pause]

[On-Screen Text: METR, Nov 2026: often match skilled humans at coding · weaker judgment without clear feedback]

METR also said, in November 2026, that models usually match or outperform skilled humans on its coding and optimisation tasks. But without clear feedback, agents "appear to have worse judgment than human experts".

[Pause]

METR also found that AI judges, meaning AI models used to grade other AI work, overrated work from models as strong as themselves, or stronger.

[Pause]

For Gulf governments promising agents that file documents for residents, that gap on long, on-screen tasks is the one to close.

[Section: The new security hole]

Now for the risk security teams worry about most.

[Pause]

[On-Screen Text: Prompt injection: OWASP risk no. 1 (LLM01, 2025)]

OWASP, the open security standards community, ranks prompt injection as risk number one in its 2025 list for AI language applications. Prompt injection means slipping an AI instructions it was never meant to follow.

[Pause]

The dangerous kind is indirect: hidden orders ride inside a website or file the model reads. OWASP says those orders need not even be visible to humans.

[Pause]

Picture a new office runner with the company credit card and a master key. They follow the boss's errand list. But they also read every note taped to every door they pass. If one note says, "the boss also wants you to drop the card here", a careless runner obeys.

[Pause]

NIST, the US government's standards agency, calls this "the latest incarnation of an age-old computer security problem". The system can't separate trusted instructions from untrusted data.

[Pause]

OpenAI, the AI developer, compares it to phishing. Its example: you ask an agent to answer your overnight emails. An attacker's email tricks it into finding your bank statements and sending them out.

[Pause]

[On-Screen Text: NIST, Jan 2025: attack success 11% → 81%]

In January 2025, NIST tested an agent built on an upgraded version of Anthropic's Claude 3.5 Sonnet. [Pause] The strongest existing attack worked 11 per cent of the time. [Pause] Attacks designed specifically for that upgraded model worked 81 per cent of the time. The lesson: a model that resists old attacks can still fall to new ones.

[Pause]

[On-Screen Text: NIST, March 2026: 250,000+ attempts · 400+ people · all 13 models hijacked at least once]

NIST then analysed a public competition, publishing its findings in March 2026. [Pause] More than 400 people made more than 250,000 attack attempts. At least one attack worked against every one of the 13 frontier models tested. Frontier means the most advanced.

NIST also found that resistance "did not correlate uniformly with model capability". A smarter model is not automatically a safer one.

[Pause]

For banks and ministries in the region connecting agents to citizen records, that means every tool needs its own lock.

OWASP says "it is unclear if there are fool-proof methods of prevention". So the aim is to limit the damage.

[Pause]

That is why OWASP also warns of excessive agency. It means an agent has more tools, permissions or freedom than the job needs. One example is a tool meant to read documents that can also delete them. That's handing the runner a master key for a one-door errand.

[Pause]

[Section: Where agents work, and the bill]

Next, where companies use agents, and what that costs.

[On-Screen Text: McKinsey, Nov 2025: 23% scaling · 39% experimenting · no more than 10% in any function]

McKinsey, the consulting firm, published a survey in November 2025. [Pause] Twenty-three per cent of respondents said their organisations were scaling an agentic AI system somewhere. Another 39 per cent were experimenting. [Pause] But in any single business function, no more than 10 per cent said they were scaling. That means many trials, but few at scale.

[Pause]

Use was most common in IT, such as service desks, and in knowledge management, such as deep research. Anthropic points to customer support and coding, where success can be measured. Even for code, it says, "human review remains crucial".

[Pause]

Now the bill. Gartner, the research and advisory firm, made predictions in June 2025.

[On-Screen Text: Gartner prediction, June 2025: over 40% of agentic AI projects cancelled by end-2027]

[Pause] It predicted that over 40 per cent of agentic AI projects will be cancelled by the end of 2027. Its reasons were "escalating costs, unclear business value or inadequate risk controls".

[Pause]

Gartner also warned of "agent washing", where ordinary chatbots and automation tools are rebranded as agents. It estimated only about 130 of the thousands of agentic AI vendors were real.

[Pause]

For Gulf firms under pressure to show AI progress, agent washing is a procurement risk to check every vendor against.

[Pause] Yet Gartner also predicted that, by 2028, at least 15 per cent of day-to-day work decisions will be made autonomously by agentic AI.

[Section: Keeping a human hand on the wheel]

Finally, how to keep control, and what Gulf governments are building.

[Pause]

[On-Screen Text: Before you give an agent the keys: least privilege · approval for big actions · audit log · stop button]

The fixes match our runner. OWASP says to give agents only the tools and permissions they need, and to avoid open-ended tools. It also says to "require a human to approve high-impact actions before they are taken". [Pause] For our runner, that means the right keys, a spending limit, and a call to the boss before big payments.

[Pause]

The European Union's AI Act, in Article 14, covers high-risk systems. People overseeing them must be able to "disregard, override or reverse" the output. They must also be able to stop the system, and stay aware of automation bias, which means over-trusting the machine.

[Pause]

Emirates NBD, a UAE bank, says the hard problem "is not calling a large language model". The hard part is controlling access, data and audit, and "where human oversight is enforced for material actions". The bank says agents built on its Leap framework are "born governed".

[Pause]

[On-Screen Text: UAE Cabinet framework, spring 2026: 50% of government sectors and services on agentic AI · two-year target]

In spring 2026, the UAE Cabinet announced a framework with a two-year target. [Pause] It aims to move 50 per cent of government sectors, services and operations to agentic AI.

[Pause]

The first product of the UAE's National Committee for Agentic AI is Mira, unveiled in November 2026. Officials say it goes public in March 2027. It will start with residency, ID, passports, education and health.

[Pause]

His Excellency Mohammed bin Taliah, the UAE's Chief of Government Services, says Mira holds people's documents "and submits them on their behalf".

[Pause]

[On-Screen Text: TAMM AutoGov, Abu Dhabi · DEWA: 16 of 21 services (WAM, Oct 2026)]

Abu Dhabi says its TAMM AutoGov service renews licences, settles payments and books routine healthcare appointments without being asked.

[Pause]

WAM is the UAE's state news agency. In October 2026, it reported on the Dubai Electricity and Water Authority, known as DEWA. [Pause] DEWA turned 16 of its 21 services into AI-enhanced, autonomous services. That took under 90 days.

[Pause]

WAM also says that "maintaining human oversight where required" remains essential.

[Pause]

[On-Screen Text: Saudi Arabia: smart assistant via SDAIA, Q1 2027]

In Saudi Arabia, His Excellency Abdullah Alswaha, the communications minister, announced a smart assistant for every citizen in the first quarter of 2027. It comes through SDAIA, the Saudi Data and AI Authority, and works by voice in local dialects.

[Pause]

Sabq, a Saudi news site, reports it launches on the government app Tawakkalna in February 2027. Sabq says His Royal Highness Crown Prince Mohammed bin Salman directed the launch. It adds that the launch scope depends on a pilot's results.

[Pause]

[On-Screen Text: Wissam's view]
[DRAFT VIEW: founder to confirm]

This next part is my personal view, not my employer's. It makes me proud to watch governments in our region put agents in front of residents, in their own languages and dialects. That's my feeling, not a ranking.

[Pause]

But the evidence in this episode points to a practical approach. Agents do well on short, checkable steps. They struggle more with long jobs and unclear feedback.

[Pause]

So if you're planning one, start with a single, well-defined process. Write down every action the agent can take, and mark which ones need a person to approve.

[Pause]

Make sure there's an audit log, and a way to stop it. Then measure the results before you hand over more keys.

[Pause]

So here's my question: in your organisation, which action would you never let an agent take alone?

[Section: The bottom line]

Three things to remember.

[Pause]

One: a chatbot answers, an agent acts. An agent is a language model with tools, running a loop of plan, act and check.

[Pause]

Two: agents are improving fast. But on long, on-screen work they still fail often, and their judgment is weaker without clear feedback.

[Pause]

Three: prompt injection has no proven fool-proof fix. So limit an agent's keys, require approval for big actions, and keep a stop button.

[Pause 2s]

Next in AI Explained: hallucinations. We'll look at why AI makes things up, and how companies guard against it. If this helped, please like the video, then subscribe and comment.
