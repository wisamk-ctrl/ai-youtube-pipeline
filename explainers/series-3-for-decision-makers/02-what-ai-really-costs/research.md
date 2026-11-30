# Research: What AI really costs: licences, cloud, people and hidden costs

Series 3 "AI for Decision-Makers", episode 02. Researched 2026-11-30. Sources: `items.json` (ids `02-what-ai-really-costs-01` to `-25`).
Vendor prices are published US list prices as shown on the vendor page on the date given; they change often and differ
by country, currency and contract. Token (usage-based) pricing is covered in AI Explained ep 2 ("What is an LLM") and
ep 3 ("Training vs inference"): link to them, do not re-explain tokens here.

Short ids below: `[NN]` = `02-what-ai-really-costs-NN`.

## Facts

### Seat licences (published list prices)
1. Microsoft lists Microsoft 365 Copilot (enterprise add-on) at $30.00 per user per month paid yearly, or $31.50 paid monthly on an annual commitment; it needs a separate qualifying Microsoft 365 licence (US page, accessed 2026-11-30) [01].
2. Microsoft 365 Copilot Business (for up to 300 users) is shown "originally starting from $21.00, now starting from $18.00" per user per month paid yearly, with the promotional price for the first year only; $25.20 on monthly billing (accessed 2026-11-30) [02].
3. Microsoft says some AI experiences "require usage-based billing and may result in charges based on usage, beyond your license fees": the seat is not always the whole bill [02].
4. OpenAI says ChatGPT Business Standard seats cost $25 per user per month, or $20 billed annually; Premium seats $125, or $100 billed annually, with 5x more usage; businesses that hit a usage limit can buy shared workspace credits (announced 2026-08-10, available from 2026-08-25) [03].
5. Google folded Gemini into Workspace Business and Enterprise plans in January 2025: its example Business Standard customer went from $32 per user per month (with the Gemini add-on) to $14, "only $2 more" than Workspace without Gemini [04].
6. On Microsoft's own page, a Forrester study commissioned by Microsoft projects 100%+ ROI and a potential 10-month payback; these are projections from a vendor-commissioned study [01].

### Cloud and GPU rental
7. AWS cut On-Demand prices from 1 June 2025 on NVIDIA GPU instances: P5 up to 45%, P5en up to 26%, P4d/P4de up to 33% [05].
8. Techstrong reported in January 2026 that AWS raised prices about 15% on some reserved H200 "Capacity Block" instances: p5e.48xlarge from about $34.61 to $39.80 per hour in most regions [06].
9. Techstrong links the rise to an ongoing shortage of advanced GPUs and notes reserved capacity was excluded from the 2025 cuts: GPU prices can move both ways [06].
10. Gartner forecasts AI infrastructure at $1.48 trillion of the $2.67 trillion world AI spending total for 2026 [12].
11. IDC expects AI infrastructure capacity to catch up with demand around 2029, which it says should bring costs down [18].

### The whole bill and estimation risk
12. Gartner said in July 2024 that GenAI deployment approaches for business-model innovation cost from $5 million to $20 million [07].
13. Gartner estimates CIOs who don't understand how GenAI costs scale could make a 500%-1,000% error in their cost calculations (October 2024) [08].
14. More than 90% of CIOs told Gartner (June-July 2024) that managing cost limits their ability to get value from AI; Gartner says cost is as big an AI risk as security or hallucinations [08].
15. Gartner advises proofs of concept that test how costs will scale, not just how the technology works [08].
16. Gartner predicts GenAI cost per resolution in customer service will exceed $3 by 2030, higher than many offshore human agents, citing rising data-centre costs and vendors moving "from subsidized growth to profitability" (January 2026) [11].
17. IDC's FERS 2026 survey (n=1,585): 76% of tech leaders ran AI agent spend over forecast, and 63% have a quarter or more of that budget on credits that expire by early 2027 [19].
18. IDC deal guides show negotiated discounts on the same product ranging from 0 to 70% [19].
19. Deloitte (3,500 leaders, May-June 2026): 71% track total AI inference and API spend, but only 51% track token volume and only 44% the per-unit cost [17].
20. Deloitte warns that "the cost of the AI can stealthily exceed the cost of the labor it replaces" [17].
21. IDC (August 2026, n=1,184): 19% of organisations have no formal way to see or manage AI costs; 9% rate their AI FinOps practice fully mature [19].
22. McKinsey (2026): about one in five respondents say AI operating costs, including tokens, constrained their AI use [14].

### Data preparation
23. 63% of organisations do not have, or are unsure they have, the right data management practices for AI (Gartner survey of 1,203 data leaders, July 2024) [09].
24. Gartner predicts that through 2026, organisations will abandon 60% of AI projects unsupported by AI-ready data [09].
25. Gartner says AI-ready data is "not one and done": it needs continued investment in metadata, data observability and governance [09].

### Integration
26. Gartner: integrating AI agents into legacy systems "can be technically complex, often disrupting workflows and requiring costly modifications" [10].
27. "Limited integration with existing systems" is tied as the top buyer frustration with AI vendors (34%) in IDC's C-Suite Tech Survey, alongside lock-in and lack of transparency [18].
28. McKinsey: 32% of respondents say their organisation decided against buying at least one software product because it could be built in-house with agentic coding tools [14].

### People and change
29. BCG's 10-20-70 principle: top performers put 10% of effort into algorithms, 20% into data and technology, and 70% into people, processes and culture (AI Radar, January 2025) [16].
30. Less than one-third of companies had upskilled a quarter of their workforce on AI, BCG found [16].
31. McKinsey: nearly three-quarters of AI high performers fundamentally redesigned workflows, against one-quarter of other respondents (2026) [14].
32. Deloitte: 60% have redesigned jobs around AI at least moderately, but only 15% call the changes extensive or complete [17].

### Security, compliance, evaluation and monitoring
33. IBM 2025: a high level of shadow AI (staff using unapproved AI tools) added USD 670,000 to the global average breach cost of USD 4.44 million [20].
34. IBM 2025: 97% of organisations with an AI-related security incident lacked proper AI access controls; 63% had no AI governance policies [20].
35. Gartner forecasts the market for securing AI at $2.8 billion in 2026 and almost $4.8 billion in 2027, including AI governance platforms ($275m in 2026) and AI gateways ($251m) [13].
36. Gartner predicts over half of successful attacks on AI agents will exploit access-control weaknesses and prompt injection by 2029 [13].
37. Deloitte: 23% of companies say accountability is unclear when an AI system produces a negative outcome [17].
38. Only 6% of McKinsey respondents qualify as AI high performers; they are twice as likely to have defined processes to measure the impact of AI initiatives [14].
39. BCG: most companies do not track financial KPIs of their AI initiatives [16].

### Overruns, ROI and abandoned projects
40. Gartner predicted (July 2024) at least 30% of GenAI projects would be abandoned after proof of concept by end-2025, citing poor data, weak risk controls, escalating costs or unclear value [07].
41. Gartner predicts (June 2025) over 40% of agentic AI projects will be canceled by end-2027, and estimates only about 130 of thousands of "agentic" vendors are real [10].
42. McKinsey (2026, 1,719 respondents): 37% attribute at least some EBIT impact to AI, about the same as 2025, even as 60% expect to increase AI investment [14].
43. BCG (2025, 1,250+ firms): 60% report little to no value from AI, 35% are scaling without significant progress, 5% achieve value at scale [15].
44. BCG's "future-built" 5% report five times the revenue increases and three times the cost reductions of others [15].
45. IDC (2026): 69% see a significant gap between AI spending and measurable financial outcomes; only 15% have realised AI ROI above 100% [18].
46. IDC: 73% named excessive AI cost a significant risk (May 2026 survey) [18].
47. IDC: CFOs are now involved in 61% of AI funding decisions [18].
48. Deloitte: 28% of companies report revenue gains from AI, up from 20% in its January 2026 report [17].
49. Gartner says GenAI is "firmly in the Trough of Disillusionment in 2026", while world AI spending rises 49.5% to $2.7 trillion [12].

### Regional
50. IDC: AI spending in the Middle East, Turkiye and Africa was $4.5 billion in 2024 and is projected to reach $14.6 billion by 2028, a 34% CAGR (January 2025) [22].
51. Abu Dhabi's Government Digital Strategy 2025-2027 is backed by AED13 billion and aims for a fully AI-native government by 2027, with 100% sovereign cloud adoption [23].
52. Abu Dhabi says over 95% of its 30,000-plus government employees have completed AI training, and every entity now has a Chief Data and AI Officer (September 2025) [23].
53. Saudi Arabia's SDAIA launched "One Million Saudis in AI (SAMAI)" in May 2025 to train 1,000,000 citizens [24].
54. IBM: the average Middle East data breach cost SAR 27.00 million in 2025, down about 18% from SAR 32.80 million; finance was the costliest sector at SAR 34.00 million [21].
55. IBM: 38% of surveyed Middle East organisations have formal AI governance policies and 24% are developing them [21].
56. PwC (300+ Middle East CEOs, January 2026): more than a third of Middle East and GCC CEOs integrate AI into their offerings, against fewer than one in five globally; 70% have a defined AI roadmap [25].
57. PwC says regional CEOs increasingly recognise the need to strengthen data readiness and governance before scaling AI [25].

## Conflicts and dates
- **Copilot price:** $30 (enterprise add-on, [01]) vs $18-$21 (Business add-on, up to 300 users, [02]). They are different products. The $18 is a first-year promotion. Re-check both pages the week of recording.
- **ChatGPT Business:** OpenAI's article page says 2026-08-10 (updated 2026-08-25); the search index showed 2026-11-17. Use August 2026.
- **GPU prices went both ways:** AWS cut On-Demand prices up to 45% (June 2025, [05]); reserved H200 blocks rose about 15% (January 2026, as reported by Techstrong [06], not an AWS announcement). Say "cloud GPU prices move in both directions", not "prices are falling".
- **Gartner world AI spending is revised every quarter:** the September 2026 forecast is $2.7 trillion for 2026 [12]. Search results also showed $2.52 trillion (January 2026) and $2.59 trillion (May 2026), not used here. Quote it as "Gartner's September 2026 forecast".
- **Gartner "governance" figures:** this episode uses the August 2026 securing-AI table ($275m for AI governance platforms in 2026, [13]). A February 2026 Gartner release seen in search gave $492m "spending on AI governance" for 2026. The definitions differ; pick one and name it.
- **McKinsey EBIT:** 37% in 2026 [14]; the 2025 edition gave 39% (seen while researching, not in items). McKinsey calls them "about the same".
- **Gartner abandonment figures are predictions,** not measurements. Say "Gartner predicted" or "Gartner predicts". A secondary site claims Gartner later found 50% were abandoned; not verified, not used.
- **PwC release:** gives both 82% and 80% for "culture enables AI adoption" [25]. Avoid that figure.
- **Deloitte:** the report is dated October 2026 with no day (published field left blank).
- **Prices change often:** every price in facts 1-8 should be re-checked before recording and shown with "list price, as of <date>".

## Unverified
- IDC regional forecast "META AI spending USD 25.9 billion by 2029 at 42% CAGR": seen only in a search snippet of an IDC event page that returned 404. Not used.
- IDC Saudi AI spending: IDC event pages give conflicting figures ($7.43 billion by 2029 at about 54% CAGR on one fetched page; $7.83 billion at 30.3% CAGR in snippets). No IDC press release found. Not used.
- MIT NANDA "95% of organisations get zero return on GenAI" (2025): fetched only via Axios (2025-08-21), not the report itself; it is also a contested figure. Left out of items. If used, attribute to "an MIT study, as reported by Axios".
- Integration cost as a share of project budget, and typical evaluation/monitoring costs: no dated, attributable survey figure found. Do not put a percentage on air.
- People costs in the Gulf (AI salaries, consultant day rates): no official source fetched.
- Azure and Google Cloud GPU list prices; Gulf-region (UAE/KSA) cloud region price premiums: not fetched.
- Gartner "AI governance spending $492m in 2026" (February 2026): seen in search, not fetched.

## Proposed outline
**Working title (58 chars):** What AI Really Costs: Licences, Cloud, People, Hidden Costs

**Promise (first 15 seconds):** "A $30 AI licence is the smallest line on the bill. In 11 minutes: the seven lines your AI budget really has, and the surveys that show where projects overrun."

**Chapter 1: The sticker price (2 min).** Seat licences with dates: Copilot $30 and $18-$21, ChatGPT Business $20-$125, Gemini in Workspace at $14. Usage-based billing on top. Point to AI Explained ep 2/3 for tokens. Facts 1-6, 22.

**Chapter 2: Renting the engine (2 min).** Cloud GPUs: AWS cuts up to 45% in 2025, reserved H200 blocks up about 15% in 2026. Infrastructure is the biggest slice of world AI spend. Promotional credits expire. Facts 7-11, 17, 49.

**Chapter 3: The iceberg (3 min).** Data preparation, integration, security and monitoring. Facts 23-28, 33-37. Regional: IBM Middle East breach cost and governance share. Facts 54-55.

**Chapter 4: People are 70% (2 min).** BCG 10-20-70, upskilling gaps, workflow redesign. Regional: Abu Dhabi's 30,000 trained staff and AED13 billion strategy, Saudi SAMAI. Facts 29-32, 51-53.

**Chapter 5: Where the money is lost, and found (2.5 min).** Gartner's predictions of abandoned projects, the 500%-1,000% estimation error, McKinsey 37% EBIT, BCG 5%, IDC 69% / 15%, Deloitte cost visibility. Regional close: IDC META spending growth, PwC GCC CEO adoption. End with questions a CFO can ask. Facts 12-16, 19-21, 38-48, 50, 56-57.

**Analogy (not a restaurant or kitchen):** Buying AI is like buying a car for a company fleet. The sticker price (the seat licence) is what you compare in the showroom. The real cost of owning it is fuel that changes price every month (usage and GPU rental), insurance (security and compliance), roads and garages to connect it to (integration and data), training the drivers (people and change), and regular inspections (evaluation and monitoring). Fleets that budget only for the sticker price are the ones that park the cars after six months.

**On-screen visuals (no third-party video):**
- An "iceberg" diagram: licence above the waterline; data, integration, people, security, monitoring below.
- A dated price table: vendor / seat / list price / billing / "as of" date (Microsoft, OpenAI, Google side by side).
- A two-arrow chart for GPU prices: AWS -45% (June 2025) vs reserved H200 +15% (January 2026).
- A 10-20-70 stacked bar (BCG).
- A "survey wall": four cards with dates (McKinsey 37% EBIT, BCG 5%, IDC 69%/15%, Gartner 40% of agentic projects canceled, labelled "prediction").
- A cost-visibility pyramid (Deloitte: 71% total bill, 51% tokens, 44% unit cost).
- A map card: IDC META $4.5bn (2024) to $14.6bn (2028); Abu Dhabi AED13bn; Saudi SAMAI 1 million; IBM Middle East breach SAR 27m.

**What to watch next:** "Once you know what it costs, where can your data legally go? Next: data residency, and why where your data lives decides which AI you can use." (episode 03)

## Shorts
1. **"The $30 licence is a decoy."** Fact: Gartner estimates CIOs who don't understand how GenAI costs scale can be off by 500%-1,000% in their cost calculations [08]. Takeaway: run a pilot that tests how costs grow with users, not just whether the tool works.
2. **"Only 44% know the unit cost."** Fact: Deloitte found 71% of companies track their total AI bill, but only 44% track the cost per unit of AI work [17]. Takeaway: if you can't see the cost per task, you can't tell a good use case from an expensive one.
3. **"10-20-70."** Fact: BCG says top AI performers spend 10% of their effort on algorithms, 20% on data and tech, and 70% on people and processes [16]; Abu Dhabi says over 95% of its 30,000-plus government staff completed AI training [23]. Takeaway: budget for the people, not just the platform.
