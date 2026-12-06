[On-Screen Text: OSWorld 2.0, June 2026: best agent fully completed 20.6% of long office tasks]

A chatbot answers. An agent acts. But on long office tasks, the best agent tested in 2026 fully completed only about one in five. By the end, you'll know what agents can do, and what they can't yet.

[Pause]

Hi everyone, welcome to AI This Week. I'm Wissam Kishek. I've spent 25 years in enterprise software, across the Middle East, Türkiye and Africa.

[Pause]

[Section: From chatbot to agent]

First, what turns a chatbot into an agent. Both usually run on a large language model, or LLM. Our second episode explains them; in short, it's an AI trained on huge amounts of text.

[On-Screen Text: Anthropic: LLM + retrieval + tools + memory]

Anthropic, the AI company behind the Claude models, says the building block is an LLM "enhanced with augmentations such as retrieval, tools, and memory". Retrieval means looking things up. Tools let the model act: search, send an email, update a record. Memory keeps track of what it has done.

[Pause]

[On-Screen Text: Goal → Plan → Use tool → Check result → Repeat or Stop · Human checkpoint]

Then comes the loop. Anthropic says agents "are typically just LLMs using tools based on environmental feedback in a loop". In plain words: plan a step, take it, check the result, choose the next one. In a workflow, programmers fix the steps in advance. In an agent, the model chooses its own steps.

[On-Screen Text: Workflow = fixed steps · Agent = the model picks the route]

Here's the difference in practice. A workflow is like a printed form: the same boxes, in the same order, every time. An agent is handed a goal and works out the route. [Pause] Anthropic's own words: agents "dynamically direct their own processes and tool usage". That freedom is the point, and also the risk.

[Pause]

[On-Screen Text: Mira, UAE: unveiled 23 Nov 2026 · public launch planned for March 2027]

Here's a real example. In November 2026, the UAE government unveiled Mira, an agent for government services. Its public launch is planned for March 2027, starting with residency, ID, passports, education and health. [Pause] Officials say Mira holds people's documents "and submits them on their behalf".

[Pause]

The UAE government's own guide gives a clear test. An agent understands your request, works out the steps, asks for approval when needed, and follows through.

[Pause]

Anthropic adds a caution: look for "the simplest solution possible". Agents "often trade latency and cost for better task performance". Latency means waiting time. Autonomy also brings "the potential for compounding errors": a small early mistake grows with each step. [Pause] So Anthropic recommends limits, such as a maximum number of rounds, and checkpoints where the agent pauses for a human.

It also recommends "extensive testing in sandboxed environments". A sandbox is a closed copy of your systems, where a mistake costs nothing.

[Section: Inside the loop: one errand, step by step]

Let's slow the loop down, and follow one errand from start to finish.

[On-Screen Text: Illustration: an agent renewing a company's trade licence]

Picture a made-up trading company in Dubai. Its office manager asks an agent to renew the company's trade licence.

[Pause]

Step one is the goal. The agent turns "renew our licence" into a plan: find the licence, check what's needed, file, pay, confirm.

Step two is retrieval. It looks up the licence number and expiry date in the company's records. It can only see the records it has been given access to.

[Pause]

Step three uses a tool. The agent opens the licensing service and fills in the form. Then it checks the result: did the page accept the details, or show an error?

If there's an error, the loop goes round again. It reads the message, fixes the field and tries once more. That is the "environmental feedback" Anthropic describes.

[Pause]

[On-Screen Text: High-impact step → pause for human approval]

Step four is the fee. Paying is a high-impact action, so a well-built agent stops here and asks a person to approve. The UAE's guide says an agent should "ask for your approval when needed".

Step five is the check, and the stop. The agent confirms the renewal went through, saves the receipt and tells the manager. Then it ends, instead of looping on.

[Pause]

[On-Screen Text: Where it goes wrong: wrong record · small error grows · hidden instruction]

Where can this go wrong? In three places. First, the wrong record. If it picks last year's licence, every later step builds on that mistake. That's the compounding error Anthropic warns about.

[Pause]

Second, length. Each extra step is one more chance to slip. That's why long tasks fail more often, as the tests in the next chapter show.

Third, the documents themselves. If an uploaded file carries hidden instructions, the agent may treat them as orders. That's the security hole we'll come to.

[Pause]

Notice what the person still does: sets the goal, grants the access, approves the payment and reads the receipt. The agent does the clicking in between. And, as we'll see, one emirate has already done this kind of renewal for real.

[Section: How good are they really?]

So how well do agents perform when researchers test them carefully?

Researchers use benchmarks: standard test sets for comparing systems fairly. One is called OSWorld. In April 2024, its authors gave agents 369 real computer tasks on Windows, macOS and Linux.

[On-Screen Text: OSWorld, April 2024: humans 72.36% · best model 12.24%]

Humans completed more than 72 per cent. [Pause] The best model at the time? Just over 12. The authors said it struggled to find the right thing on screen, and to know how the software works.

[Pause]

OSWorld 2.0 followed in June 2026. Each of its 108 workflows takes a person about an hour and a half. [Pause] The top agent was Anthropic's Claude Opus four point eight. It fully completed just over 20 per cent of tasks, with a partial score of almost 55.

[On-Screen Text: OSWorld 2.0: ~318 tool calls per task vs ~30 in the original]

Why is it so much harder? Length. The authors say a task needs about 318 tool calls on average, against about 30 in the original OSWorld. [Pause] Every call is one more chance for a small error to compound. Their verdict: agents are "still far from professional-level" at computer use.

They also found that OpenAI's GPT-5.5 plateaus near 13 per cent. It is far more efficient with tokens, the chunks of text a model reads and writes, which drive the bill.

[Pause]

A second yardstick comes from METR, a research group that measures AI abilities. It calls this one the "time horizon": the longest task, measured in human time, that an agent finishes about half the time.

[Pause]

In March 2025, METR found models almost always succeeded on tasks taking people under four minutes. On tasks over about four hours, they succeeded under 10 per cent of the time. [Pause] And for something physical, METR put one model's horizon for making coffee in a real kitchen at only about two minutes.

[Pause]

[On-Screen Text: Time horizon ≠ hours of work you can hand over (METR)]

A common misreading needs clearing up here, and METR does it itself. One of its authors writes that the time horizon "is not the length of time AIs can work independently". [Pause] A horizon of a few hours does not mean you can delegate tasks of that length. Half the time, by definition, the agent still fails.

[Pause]

And METR notes that some reliability-critical tasks need success rates of 98 per cent or more "to be worth automating". Think of a payroll run, or a customs declaration. A coin-flip success rate is no use there.

METR also says its estimates have historically carried error bars of about a factor of two in each direction. [Pause] And on visual computer-use tasks, where the agent works through a screen, its horizons are 40 to 100 times lower.

[Pause]

[On-Screen Text: METR, Nov 2026: often match skilled humans at coding · weaker judgment without clear feedback]

In November 2026, METR said models usually match or outperform skilled humans on its coding and optimisation tasks. But without clear feedback, agents "appear to have worse judgment than human experts".

[On-Screen Text: METR, Nov 2026: horizons doubling roughly every 3.6 months]

The same update puts the pace on record. On METR's newer task suites, horizons were doubling roughly every 3.6 months, as of November 2026. [Pause] That measures the past. It is not a forecast.

[Pause]

One more finding matters to anyone planning to let one AI check another. METR found AI judges overrated work from models as strong as, or stronger than, themselves. So an AI checker is no full substitute for a human reviewer.

[Pause]

Think of Mira, submitting residents' documents. Long, on-screen work like that is exactly where every large deployment, here and elsewhere, has to manage the gap.

[Section: The new security hole]

Now for the risk security teams worry about most.

[On-Screen Text: Prompt injection: OWASP risk no. 1 (LLM01, 2025)]

OWASP, the open security standards community, ranks prompt injection as risk number one in its 2025 list for AI language applications. Prompt injection means slipping an AI instructions it was never meant to follow. The dangerous kind is indirect: hidden orders ride inside a website or file the model reads.

OWASP adds that these instructions "do not need to be human-visible". Text a person never sees can still be read by the model. [Pause] And how bad an injection gets depends, OWASP says, on "the agency with which the model is architected". Put simply: what the agent is allowed to touch.

[Pause]

Picture a new office runner with the company credit card and a master key. They follow the boss's errand list. But they also read every note taped to every door they pass. If one note says, "the boss also wants you to drop the card here", a careless runner obeys.

[Pause]

[On-Screen Text: OpenAI: prompt injection is like phishing, aimed at the AI]

OpenAI, the company behind ChatGPT, compares prompt injection to phishing emails, except the target is the AI, not you. [Pause] Its example: you ask an agent to answer your overnight emails. One email, from an attacker, tells it to find your bank statements and send them out.

OpenAI says "these risks increase as AIs have access to more sensitive data and take on more initiative and longer tasks". In other words, the more useful the agent, the bigger the target.

[Pause]

NIST, the US government's standards agency, calls this "the latest incarnation of an age-old computer security problem". The system can't separate trusted instructions from untrusted data.

[Pause]

[On-Screen Text: NIST, Jan 2025: attack success 11% → 81% (one test model, not a ranking)]

In January 2025, NIST tested an agent built on an upgraded Claude model. The strongest existing attack worked 11 per cent of the time. [Pause] Attacks designed for that model worked 81 per cent of the time. NIST chose that model for its test; it is not a ranking. The lesson: a model that resists old attacks can still fall to new ones.

NIST ran those tests in simulated settings, including a mock bank, using an open-source test kit called AgentDojo. [Pause] It's the sandbox idea again: the agent is attacked in a safe copy first, before a real attacker gets the chance.

[Pause]

[On-Screen Text: NIST, March 2026: 250,000+ attempts · 400+ people · all 13 models hijacked at least once]

NIST then analysed a public competition, published in March 2026. More than 400 people made more than 250,000 attack attempts. [Pause] At least one attack worked against every one of the 13 most advanced models tested. NIST also found that resistance "did not correlate uniformly with model capability". A smarter model is not automatically a safer one.

[Pause]

OWASP says "it is unclear if there are fool-proof methods of prevention". So the aim is to limit the damage. That is why OWASP also warns of excessive agency: an agent with more tools, permissions or freedom than the job needs. A tool meant to read documents that can also delete them is a master key for a one-door errand.

[Pause]

The AI labs agree the problem is open. OpenAI calls robustness to these attacks "a hard, open problem". [Pause] It describes layers of defence instead: training the model to rank whose instructions count, automated attack testing, AI monitors and product safeguards. Layers matter because, in NIST's competition, every model tested was broken at least once.

[Pause]

[On-Screen Text: "Cybersecurity cannot be an afterthought in the adoption of AI" (DESC)]

In Dubai, the Dubai Electronic Security Center is the emirate's cybersecurity body. Its chief executive, Yousuf Hamad Al Shaibani, puts it plainly: "Cybersecurity cannot be an afterthought in the adoption of AI."

[Section: Where agents work, and the bill]

Next, where companies use agents, and what that costs.

[On-Screen Text: McKinsey, Nov 2025: 23% scaling · 39% experimenting · no more than 10% in any function]

McKinsey, the consulting firm, published a survey in November 2025. 23 per cent of respondents said their organisations were scaling an agentic AI system somewhere. Another 39 per cent were experimenting. [Pause] But in any single business function, no more than 10 per cent said they were scaling. Many trials, few at scale.

Where are those trials? McKinsey found agents most common in IT, for example running the service desk, and in knowledge management, such as deep research. [Pause] By industry, use was highest in technology, media and telecoms, and in healthcare.

[Pause]

Anthropic points to customer support and coding, where success can be measured. Even for code, it says, "human review remains crucial".

[Pause]

So what might a sensible first project look like for a made-up telecom operator in Riyadh? Think of IT service-desk tickets: high volume, clear right answers, and every result easy to check. [Pause] A long, open-ended job with no clear test of success sits at the other end. That's where agents, by the evidence we've seen, are weakest.

[Pause]

[On-Screen Text: Gartner prediction, June 2025: over 40% of agentic AI projects cancelled by end-2027]

Now the bill. In June 2025, Gartner, the research and advisory firm, predicted that over 40 per cent of agentic AI projects will be cancelled by the end of 2027. Its reasons were "escalating costs, unclear business value or inadequate risk controls".

The cost part follows from the loop. Every round is another call to the model, which is why Anthropic warns that agents trade cost and waiting time for better results.

[Pause]

[On-Screen Text: Gartner prediction: 15%+ of day-to-day work decisions by agentic AI by 2028 (0% in 2024)]

But Gartner's view cuts both ways. It also predicts that at least 15 per cent of day-to-day work decisions will be made autonomously by agentic AI by 2028. [Pause] In 2024, it put that share at zero.

[Pause]

Gartner also warned of "agent washing": existing assistants, RPA tools, meaning robotic process automation, and chatbots rebranded as agents. It estimated only about 130 of the thousands of agentic AI vendors were real. [Pause] So when a vendor pitches an agent, it's fair to ask: what can it actually do on its own?

McKinsey's definition makes a useful filter. Agents are systems "capable of acting in the real world, planning and executing multiple steps in a workflow". A chatbot that only answers questions doesn't pass that test.

[Section: Keeping a human hand on the wheel]

Finally, how to keep control, and what governments in the region are building.

[On-Screen Text: Before you give an agent the keys: least privilege · approval for big actions · audit log · stop button]

The fixes match our runner. OWASP says to give agents only the tools and permissions they need. It also says to "require a human to approve high-impact actions before they are taken". For our runner, that means the right keys, a spending limit, and a call to the boss before big payments.

[Pause]

[On-Screen Text: EU AI Act, Article 14: override, reverse, stop button · beware automation bias]

Europe has written this into law for high-risk AI systems. Article 14 of the EU AI Act says the people overseeing them must be able to "disregard, override or reverse the output". [Pause] They must also be able to stop the system, through "a stop button or a similar procedure".

Article 14 also names a quieter risk: "automation bias". That's the habit of trusting a machine because it is usually right. [Pause] An approval step only protects you if the person approving actually reads what they approve.

[Pause]

Emirates NBD, a UAE bank, says the hard problem "is not calling a large language model". The hard part is controlling access, data and audit, and "where human oversight is enforced for material actions". The bank says agents built on its Leap framework are "born governed".

[Pause]

[On-Screen Text: UAE Cabinet framework, spring 2026: 50% of government sectors and services on agentic AI · two-year target]

In spring 2026, the UAE Cabinet announced a framework with a two-year target: to move 50 per cent of government sectors, services and operations to agentic AI. [Pause] Mira is the first product of its National Committee for Agentic AI.

The Cabinet says the rollout is phased across ministries, "based on continuous performance and impact assessment". [Pause] Khaleej Times reports that more than 1,000 federal officials work on Mira. All government services are due on it before the end of 2027. In one demonstration reported by The National, it guided a worker in Tagalog.

[Pause]

[On-Screen Text: TAMM, Abu Dhabi: satisfaction 78% (2022) → 94.5% · service cost down 30%]

Abu Dhabi says its TAMM AutoGov service renews licences, settles payments and books routine healthcare appointments without being asked. [Pause] It says TAMM's customer satisfaction rose from 78 per cent in 2022 to 94.5, and the cost of providing services fell by 30 per cent.

[Pause]

In July 2026, according to WAM, the UAE's state news agency, Ajman completed the UAE's first government trade-licence renewal using agentic AI.

[Pause]

In October 2026, WAM reported that the Dubai Electricity and Water Authority, known as DEWA, turned 16 of its 21 services into AI-enhanced, autonomous services in under 90 days.

WAM is also clear about the limits. It says approvals, data protection, handling exceptions "and maintaining human oversight where required remain essential".

[Pause]

And Dubai's roads authority says its assistant, Mahboub, can pay a vehicle fine and then renew a registration in one conversation.

[Pause]

[On-Screen Text: Dubai Future Foundation accelerator, Oct 2026: 33 entities · 300+ use cases]

Dubai is also testing widely before it builds. The Dubai Future Foundation launched an agentic AI accelerator for government services in October 2026. [Pause] It brings together 33 Dubai government entities, assessing more than 300 public-facing uses.

[Pause]

[On-Screen Text: Saudi Arabia: smart assistant via SDAIA, planned for Q1 2027]

In Saudi Arabia, His Excellency Abdullah Alswaha, Minister of Communications and Information Technology, announced a smart assistant for every citizen, planned for the first quarter of 2027. It comes through SDAIA, the Saudi Data and AI Authority. It works by voice in local dialects, for services like passport renewal, vaccinations and school registration.

The Saudi Press Agency quotes Alswaha: an initial trial with 500 users will expand to thousands before launch. [Pause] And Sabq, a Saudi news site, notes that the launch scope depends on the results of that pilot.

[Pause]

[On-Screen Text: Wissam's view]

This next part is my personal view.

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
