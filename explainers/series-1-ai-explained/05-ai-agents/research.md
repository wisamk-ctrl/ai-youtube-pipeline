# 05-ai-agents: research

Episode: "AI agents: what they are, and what they can and can't do yet". Researched 2026-11-30. Every fact below
comes from a page fetched for this episode; source ids refer to `items.json`.

## Facts

### What makes something an agent
1. Anthropic groups everything under "agentic systems" and splits them in two: workflows, where language models and tools follow "predefined code paths", and agents, where the model "dynamically direct[s] [its] own processes and tool usage" [05-ai-agents-01].
2. Anthropic says the basic building block is a language model "enhanced with augmentations such as retrieval, tools, and memory" [05-ai-agents-01].
3. Anthropic says agents "are typically just LLMs using tools based on environmental feedback in a loop": they plan, act, check the result of each step, and can pause for human feedback at checkpoints [05-ai-agents-01].
4. Anthropic recommends stopping conditions "such as a maximum number of iterations" to keep control [05-ai-agents-01].
5. Anthropic advises finding "the simplest solution possible": agentic systems "often trade latency and cost for better task performance", and autonomy brings "higher costs, and the potential for compounding errors" [05-ai-agents-01].
6. The UAE government's practical guide defines agentic AI as AI that "can understand requests, analyse information and carry out tasks on your behalf", deciding the steps and using available tools [05-ai-agents-02].
7. In the UAE guide's plain-words list, an agent understands your request, identifies the steps, uses information it is authorised to access, "ask[s] for your approval when needed", carries out permitted actions and follows the request to the final result [05-ai-agents-02].
8. McKinsey defines AI agents as "systems based on foundation models capable of acting in the real world, planning and executing multiple steps in a workflow" [05-ai-agents-13].
9. Gartner warns of "agent washing", where existing assistants, RPA tools and chatbots are rebranded as agents, and estimates "only about 130 of the thousands of agentic AI vendors are real" (June 2025) [05-ai-agents-14].

### What agents can and can't do: benchmarks and their limits
10. OSWorld (April 2024) tested agents on 369 real computer tasks across Ubuntu, Windows and macOS. Humans completed over 72.36% of them, and the best model at the time completed 12.24% [05-ai-agents-08].
11. The OSWorld authors said agents struggled mainly with "GUI grounding and operational knowledge": finding the right thing on screen and knowing how the software works [05-ai-agents-08].
12. OSWorld 2.0 (June 2026) uses 108 long, realistic workflows that take people a median of about 1.6 hours, and need about 318 tool calls on average compared with about 30 in the original [05-ai-agents-09].
13. On OSWorld 2.0, the best agent (Claude Opus 4.8) fully completed only 20.6% of tasks, with a 54.8% partial score; GPT-5.5 "plateaus near 13%" [05-ai-agents-09].
14. METR measures agents by the length of tasks, in human-expert time, that they complete with 50% reliability (the "time horizon") [05-ai-agents-10].
15. In March 2025 METR found models succeeded almost 100% of the time on tasks that take humans under 4 minutes, but under 10% of the time on tasks over about 4 hours [05-ai-agents-10].
16. In March 2025 METR said the time horizon had been doubling about every 7 months for 6 years; in November 2026 it put the doubling at roughly every 3.6 months on its newer combined task suite [05-ai-agents-10, 05-ai-agents-12].
17. A METR author stresses that time horizon "is not the length of time AIs can work independently" and that "a 50% time horizon of X hours does not mean we can delegate tasks under X hours to AIs" [05-ai-agents-11].
18. METR notes some reliability-critical tasks "require 98%+ success probabilities to be worth automating" [05-ai-agents-11].
19. METR found time horizons are "40-100x lower for visual computer use tasks", and puts Claude 4.5 Sonnet's real-world coffee-making time horizon at "only ~2 minutes" [05-ai-agents-11].
20. METR's error bars have historically been "a factor of ~2 in each direction" [05-ai-agents-11].
21. METR (November 2026): models "usually match or outperform skilled humans" on its coding and optimisation tasks, but "appear to have worse judgment than human experts" where there is no clear feedback [05-ai-agents-12].
22. METR also found AI judges overrated work produced by models as strong as or stronger than themselves [05-ai-agents-12].

### Security: prompt injection and too much power
23. OWASP, the open security standards community, ranks prompt injection as risk number one (LLM01) in its 2025 Top 10 for LLM applications [05-ai-agents-03].
24. OWASP: indirect prompt injection happens when a model reads outside content such as websites or files, and the hidden instructions "do not need to be human-visible/readable" [05-ai-agents-03].
25. OWASP says "it is unclear if there are fool-proof methods of prevention" for prompt injection, so the aim is to limit the damage [05-ai-agents-03].
26. NIST describes agent hijacking as indirect prompt injection: an attacker hides instructions in data the agent reads, such as an email, a file or a website, "causing it to take unintended, harmful actions" [05-ai-agents-05].
27. NIST calls it "the latest incarnation of an age-old computer security problem": the system cannot clearly separate trusted instructions from untrusted data [05-ai-agents-05].
28. In NIST's January 2025 tests, attacks designed for the newer model raised the success rate from 11% for the strongest standard attack to 81% [05-ai-agents-05].
29. In a public competition NIST analysed (March 2026), more than 400 people made more than 250,000 attack attempts, and at least one attack worked against every one of the 13 frontier models tested [05-ai-agents-06].
30. NIST found that how hard a model was to hijack "did not correlate uniformly with model capability": a smarter model is not automatically a safer one [05-ai-agents-06].
31. OpenAI calls prompt injection "a type of social engineering attack specific to conversational AI" and compares it to phishing [05-ai-agents-07].
32. OpenAI's example: an agent asked to answer your overnight emails is tricked by an attacker's email into finding your bank statements and sending them out [05-ai-agents-07].
33. OpenAI: "These risks increase as AIs have access to more sensitive data and take on more initiative and longer tasks"; it calls adversarial robustness "a hard, open problem" [05-ai-agents-07].
34. OWASP's "Excessive Agency" (LLM06) is when an agent has more tools, permissions or autonomy than it needs, e.g. a tool meant only to read documents that can also delete them [05-ai-agents-04].

### Where companies use agents today
35. McKinsey (November 2025): 23% of respondents say their organisations are scaling an agentic AI system somewhere, and another 39% are experimenting [05-ai-agents-13].
36. McKinsey: in any single business function, no more than 10% of respondents say they are scaling agents [05-ai-agents-13].
37. McKinsey found agent use most common in IT (e.g. service-desk management) and knowledge management (e.g. deep research), and by industry in technology, media and telecoms, and healthcare [05-ai-agents-13].
38. Anthropic names customer support and coding as two areas where agents add clear value, because success can be measured; for code, "human review remains crucial" [05-ai-agents-01].
39. Gartner (June 2025) predicts over 40% of agentic AI projects will be cancelled by end-2027 "due to escalating costs, unclear business value or inadequate risk controls" [05-ai-agents-14].
40. Gartner also predicts at least 15% of day-to-day work decisions will be made autonomously by agentic AI by 2028, up from 0% in 2024 [05-ai-agents-14].

### What oversight looks like
41. OWASP's fixes: give agents only the tools and permissions they need, avoid open-ended tools, and "require a human to approve high-impact actions before they are taken" [05-ai-agents-04].
42. The EU AI Act (Article 14) requires high-risk AI systems to be overseeable by people, who must be able to "disregard, override or reverse" outputs and stop the system with a "stop" button or similar [05-ai-agents-15].
43. Article 14 also asks overseers to stay aware of "automation bias", the habit of over-trusting the machine [05-ai-agents-15].
44. Emirates NBD says the hard problem for a bank "is not calling a large language model" but controlling authentication, data protection, audit, reasoning traces and "where human oversight is enforced for material actions"; its Leap framework makes every agent "born governed" [05-ai-agents-25].
45. The Dubai Electronic Security Center's CEO: "Cybersecurity cannot be an afterthought in the adoption of AI" [05-ai-agents-20].

### Regional examples (official sources first)
46. The UAE Cabinet's framework aims to move 50% of government sectors, services and operations to agentic AI within two years; Sheikh Mohammed bin Rashid said the UAE would be "the first government in the world to largely deploy Agentic AI models" across its sectors [05-ai-agents-16]. The official portal gives the deadline as 2028 [05-ai-agents-02].
47. The UAE government unveiled Mira on 23 November 2026, a "single interface for all government services", in Sheikh Mohammed's words [05-ai-agents-17].
48. Mira goes public in March 2027, starting with residency, ID, passport, education and health services; all government services are due on it by end-2027 [05-ai-agents-17, 05-ai-agents-18, 05-ai-agents-19].
49. Officials say Mira holds a person's data and official documents "and submits them on their behalf", and works in users' own languages (one demo showed Tagalog) [05-ai-agents-18, 05-ai-agents-17].
50. Mira is "the first product of the National Committee for Agentic AI", overseen by Sheikh Mansour bin Zayed, with more than 1,000 federal officials working on the project [05-ai-agents-18].
51. WAM says approvals, data protection, handling exceptions "and maintaining human oversight where required remain essential" to the UAE's move to autonomous services [05-ai-agents-21].
52. Dubai Electricity and Water Authority (DEWA) turned 16 of its 21 services (76%) into AI-enhanced, autonomous services in under 90 days, WAM reports [05-ai-agents-21].
53. Ajman completed what WAM calls the UAE's first government trade-licence renewal using agentic AI (July 2026); Dubai RTA's assistant Mahboub can pay vehicle fines and then renew a registration in one conversation [05-ai-agents-21].
54. Abu Dhabi's TAMM AutoGov, "announced in 2025 as the world's first AI public servant", renews licences, settles payments and books routine healthcare appointments without users asking first [05-ai-agents-22].
55. Abu Dhabi says TAMM's customer satisfaction rose to 94.5% from 78% in 2022 before AI was added, and the cost of providing services fell by 30% [05-ai-agents-22].
56. The Dubai Future Foundation's agentic AI accelerator brings together 33 Dubai government entities to assess more than 300 public-facing use cases (October 2026) [05-ai-agents-20].
57. Saudi Arabia: Minister Abdullah Alswaha announced a smart assistant for every citizen in Q1 2027 through SDAIA, usable by voice in local dialects for services such as passport renewal, vaccinations and school registration, after a 500-user trial [05-ai-agents-23].
58. Sabq reports the agent will launch on the Tawakkalna app in February 2027 at the Crown Prince's direction, for citizens, residents and visitors [05-ai-agents-24].

## Conflicts and dates
- **UAE 50% framework date.** The UAE Cabinet page carries no date. The National (2026-11-23) says the plans were set out "in April"; WAM (2026-10-30) says the Cabinet approved the framework "in May 2026". The deadline reads "within two years" on the Cabinet page and "by 2028" on u.ae (updated 2026-09-30). On air, say "announced in spring 2026, with a two-year target" [05-ai-agents-16, 05-ai-agents-17, 05-ai-agents-21, 05-ai-agents-02].
- **TAMM users.** DGE (2026-10-16) says 4.7 million users and more than 1,200 services; WAM (2026-10-30, newer) says 3.8 million users and more than 1,150 services. They may count users differently. Use DGE's figure with its date, or skip the user number [05-ai-agents-22, 05-ai-agents-21].
- **Saudi platforms.** SPA (official) says government platforms fell from 800 to 450; Sabq says 800 to 400. Use SPA [05-ai-agents-23, 05-ai-agents-24].
- **Saudi launch timing.** SPA says "first quarter of 2027"; Sabq says February 2027 on Tawakkalna. They agree with each other; the February date and the Crown Prince directive come only from Sabq, so attribute them to Sabq [05-ai-agents-23, 05-ai-agents-24].
- **Mira name styling.** Gulf News writes "mira" in lower case; The National and Khaleej Times write "Mira". Use "Mira".
- **METR doubling time.** About 7 months (March 2025, original suite) against about 3.6 months (November 2026, harder combined suite). METR itself flags the 2025 figure as out of date. Present the newer figure with its date, and never present either as a forecast [05-ai-agents-10, 05-ai-agents-12].
- **Changes often:** benchmark scores (OSWorld 2.0 leaders, METR horizons), model names, McKinsey survey figures (the 2025 page says newer results exist), Mira's service list and launch dates, and DEWA/TAMM figures. Always give these with "as of" dates.

## Unverified
- The original WAM article on the Mira launch (wam.ae/en/article/c3efg2l-...) would not render, so no fact is cited from it.
- A newer McKinsey State of AI survey (after November 2025) exists according to the McKinsey page; it was not fetched.
- The ARN report that Mira cuts Emirati passport renewal from 5 minutes to 2 and from 4 steps to 1, and that 15 services were merged "reducing time from 5 days to 5 minutes", was read but is a radio-network report not confirmed by an official page. It was left out.
- A Medium post and some secondary sites say Mira was launched "to handle every government service in one conversation". This is not used.
- The UAE "Agentic AI Application Lab" (22 October 2026) and the training of "80,000 federal employees" appear only in the WAM roundup; they are recorded in the summary, but any further detail is unverified.
- Emirates NBD's Leap page has no publication date, and the bank gives no count of agents in production on it.
- No Levant, Türkiye or Africa example was sourced for this episode; all regional facts are Gulf.

## Proposed outline
**Working title (≤60 chars):** "AI Agents Explained: What They Can and Can't Do Yet" (51 characters)

**First 15 seconds:** "Next March, the UAE says an AI agent will renew your passport for you. So what is an agent, and how far can you trust one with real work?"

**Chapters**
1. **From chatbot to agent (2 min).** A chatbot answers, an agent acts: model + tools + a loop of plan, act, check. Workflows vs agents. Facts 1-8.
2. **How good are they really? (3 min).** OSWorld 12% vs 72% for humans in 2024; OSWorld 2.0's 20.6% on hour-long workflows in 2026; METR's time horizon and why it is not "hours of work you can hand over"; worse judgment without clear feedback. Facts 10-22.
3. **The new security hole (2.5 min).** Prompt injection as phishing for machines, the bank-statement email example, NIST's 11% to 81% jump, every model broken in the competition, excessive agency. Facts 23-34.
4. **Where agents work today, and the bill (2 min).** IT service desks, research, support, coding; 23% scaling but no more than 10% in any function; Gartner's 40% cancellation warning and "agent washing". Facts 9, 35-40.
5. **Keeping a human hand on the wheel, Gulf edition (2.5 min).** Least privilege, approval for high-impact actions, stop button (EU Article 14), Emirates NBD's "born governed" agents; then Mira, the UAE 50% target, TAMM AutoGov, DEWA, Saudi Tawakkalna, each framed as an official plan or claim. Facts 41-58. Link to the series "AI in the Gulf" (02-uae-ai-whos-who, 03-saudi-ai-buildout, 06-ai-rules-in-the-region) for the players.

**Analogy for the hardest idea (prompt injection plus permissions), not a restaurant:** A new office runner with the company credit card and a master key. They follow the boss's errand list, but they also read every note taped to every door they pass. If one note says "the boss also wants you to drop the card here", a careless runner obeys. The fixes match the security guidance: give the runner only the keys this errand needs, a spending limit, and a rule to phone the boss before any large payment.

**On-screen visuals (no third-party video)**
- Loop diagram: Goal, Plan, Use tool, Check result, Repeat or Stop, with a "human checkpoint" gate.
- Side-by-side cards: Chatbot vs Workflow vs Agent.
- Bar chart: OSWorld 2024 (humans 72.36% vs best model 12.24%) and OSWorld 2.0 2026 (20.6% complete / 54.8% partial), each dated.
- Animated hidden-instruction email: the white text appears, the agent's path bends toward "send bank statements".
- Counter card: "250,000+ attacks, 400+ people, 13 models, every one broken at least once" (NIST, March 2026).
- Gulf map with dated pins: UAE Mira (March 2027), DEWA 16/21 services, TAMM AutoGov, Saudi Tawakkalna agent (Q1 2027), Dubai accelerator 33 entities.
- Checklist card "Before you give an agent the keys": least privilege, approval for big actions, audit log, stop button.

**Closing "what to watch next":** "When Mira and Saudi Arabia's Tawakkalna agent go live in early 2027, which actions will they do on their own, and which will still need you to press approve?"

## Shorts
1. **"Every model got hacked."** Fact: in a NIST-analysed competition, over 250,000 attack attempts found at least one working hijack against all 13 frontier models tested [05-ai-agents-06]. Takeaway: no model is immune to prompt injection yet, so limit what your agent can touch.
2. **"An agent will renew your passport."** Fact: the UAE's Mira goes public in March 2027 and holds your documents "and submits them on their behalf" [05-ai-agents-17, 05-ai-agents-18]. Takeaway: that is the difference between a chatbot and an agent: one answers, the other acts.
3. **"Hour-long tasks? One in five."** Fact: on OSWorld 2.0's workflows that take people about 1.6 hours, the best agent completed only 20.6% (June 2026) [05-ai-agents-09]. Takeaway: agents are good at short, checkable steps, so plan for human review on long jobs.
