# Research: 10 questions to ask any AI vendor before you buy

Episode 01, series 3 ("AI for Decision-Makers"). Researched 2026-11-30. Sources: `items.json` (25 sources, ids `01-questions-for-ai-vendors-01` to `-25`; below, `[NN]` is short for `[01-questions-for-ai-vendors-NN]`).

> **Informational only, not legal advice.** This episode describes what published frameworks, government procurement guidance and Gulf regulators say buyers check. It does not tell any company what it must do or what to sign. Regulator texts below mostly bind specific licensed firms (banks, insurers, DIFC entities), not every buyer. Vendors are named only as examples of published terms, and the examples are balanced (Microsoft, Google, OpenAI). The script should say this on air at the start and end.

Link, do not repeat: what an LLM, hallucination, open vs closed models and RAG are (series 1, eps 02, 04, 06, 07); who the Gulf players are, sovereign AI and the regional AI rules map (series 2, eps 02, 04, 06). This episode is the buyer's checklist built on top of those.

## Facts

### The frameworks behind the checklist
1. NIST released its AI Risk Management Framework 1.0 on January 26, 2023. It is "intended for voluntary use" [01].
2. NIST's own page says "The AI RMF 1.0 is being revised as part of the White House AI Action Plan" [01].
3. NIST published a Generative AI Profile of the framework, NIST-AI-600-1, on July 26, 2024 [01][02].
4. ISO/IEC 42001:2023 was published in December 2023; ISO calls it "the world's first AI management system standard" [03].
5. ISO/IEC 42001 certifies a management system, not a product: "Rather than looking at the details of specific AI applications, it provides a practical way of managing AI-related risks and opportunities across an organization" [03].
6. The OECD AI Principles were adopted in May 2019 and updated in May 2024; the OECD says there are 47 adherents, including Türkiye and Egypt [04].
7. The OECD definition of an "AI system" is used by the EU, the Council of Europe, the US and the UN [04].
8. The UK's Guidelines for AI procurement (8 June 2020) list "Top 10 Considerations"; number 8 is "Avoid Black Box algorithms and vendor lock in" [05].
9. The UK AI Playbook (10 February 2025) has 10 principles; Principle 8 is "You work with commercial colleagues from the start" [06].
10. The US OMB memo M-25-22, "Driving Efficient Acquisition of Artificial Intelligence in Government", is dated April 3, 2025 and replaced the earlier memo M-24-18 [07].
11. The Open Contracting Partnership's 2025 "BuyingAI" guidance draws on "over 50 public sector practitioners and experts"; it says it was made possible with support from AWS [08].

### Q1. Will you train on our data?
12. M-25-22 tells US agencies to make contracts "permanently prohibit" using non-public agency inputs and outputs to train publicly or commercially available AI, "absent explicit agency consent" [07].
13. SDAIA's GenAI guidelines say service providers "should provide users with options to give, or refuse, consent to use their data for AI model training purposes", and an option to delete prompt history [16].
14. SDAIA's guidelines tell organisations to bar users "from entering classified information into third-party tools" [16].
15. Example of published terms: OpenAI says "We do not train our models on your data by default" for its business plans and API (page updated January 8, 2026) [22]; its November 2025 post says that applies "unless a customer explicitly opts in" [20].
16. The UK guidance asks buyers to "Seek clarity on the origin and nature of any data the supplier trained the algorithms with" [05].

### Q2. Where is our data stored, and where is it processed?
17. OpenAI separates "Data residency (storage at rest)" from "Inference residency (GPU execution)" [19].
18. OpenAI lists the UAE as both a data residency region and an inference residency region for ChatGPT Enterprise/Edu, with UAE limitations (for example, no workspace agents) [19].
19. Asked whether inference residency means all processing stays in-region, OpenAI's help page answers "No." Logins, billing data and workspace metadata may sit outside the region [19].
20. Microsoft announced on 14 October 2025 in-country processing of Microsoft 365 Copilot in the UAE for "qualified UAE organizations", due in early 2026 from Dubai and Abu Dhabi data centres [18].
21. Microsoft's wording is that Copilot interaction data is stored and processed in the UAE "under normal operations" [18]. (A buyer's follow-up: what happens in abnormal operations?)
22. The CBUAE guidance note for licensed financial institutions refers to "rules on data being retained in the country" [11].
23. When a vendor ships a new feature, residency may not follow: OpenAI says new features "will not be data residency eligible unless explicitly identified as supported" [19].

### Q3. What certificates can you show, and what exactly do they cover?
24. A SOC 2 Type 2 report includes the auditor's opinion on whether controls worked over a period, plus the tests and results; a Type 1 report has neither [09].
25. SOC 2 covers five categories: security, availability, processing integrity, confidentiality and privacy [09].
26. The AICPA says it is looking into anonymously published allegations about a compliance vendor offering SOC services, and that "SOC services should be thoroughly evaluated" [10]. (Allegations only; no vendor named.)
27. An ISO/IEC 42001 certificate has a defined scope: SGS's certificate for Saudi firm Unifonic covers specific AI uses "as defined in the Statement of Applicability" [25].
28. SGS says the Unifonic certificate was its first ISO/IEC 42001 certification in Saudi Arabia (11 November 2025) [25].
29. In the DIFC, misleading "public representations regarding certifications" can count as an unfair or deceptive practice under the data protection regulations [13].
30. DIFC Regulation 10 has its own AI certification: "The System, not the Certification Applicant, is assessed," and certification lasts "a maximum of three (3) years" [13].

### Q4. How did you test accuracy, and can we test it on our own data?
31. NIST's GenAI profile suggests organisations "Evaluate claims of model capabilities using empirically validated methods" [02].
32. NIST names "confabulation", "known colloquially as hallucinations", as one of the generative AI risks [02].
33. M-25-22: agencies test with their own data, which "should not be accessible to the vendor" and should look like real deployment data [07].
34. M-25-22: contracts "must not prohibit agencies from internally disclosing how the vendor conducts testing or the results of testing" [07].
35. The UK guidance lists "Defining acceptable model performance" and "Testing the model under a range of conditions" as practices to look for in bids [05].
36. CBUAE: bias testing "once a year or each time a model is upgraded, materially changed or a new one is introduced" [11].

### Q5. Where is the human, and can we switch it off?
37. CBUAE defines three oversight models: human-in-the-loop, human-on-the-loop, and human-out-of-the-loop, the last "only" for "low-risk, non-material processes" [11].
38. CBUAE: institutions should "at all times retain the clear and immediate ability, with human intervention, to cease use" of an AI system [11].
39. CBUAE: institutions "should not employ AI models that they have no control over" [11].
40. QCB's AI guideline makes "a human oversight protocol" mandatory for using any AI system, and holds the board and senior management accountable for AI outcomes [15].

### Q6. What happens when it goes wrong, or when the model changes?
41. NIST suggests requesting "notification and disclosure for serious incidents" and SLAs covering "incident response, response times, and availability of critical support" [02].
42. NIST suggests incident response plans for third-party generative AI, rehearsed "at a regular cadence" [02].
43. M-25-22 encourages requiring vendors to meet performance standards before a new version goes live, or to "roll-back to a previous version" [07].
44. M-25-22 suggests notice to the buyer "prior to the integration of new AI enhancements, features, or components" [07].
45. CBUAE: automatic updates to AI tools "should be tested before implementation" [11].
46. SDAIA warns that GenAI "developers of such services may update their offerings without informing end users" [16].

### Q7. Can we, and our regulator, audit you?
47. CBUAE: contracts with third-party AI providers should ensure "access to relevant information, audit rights" and compliance with CBUAE requirements [11].
48. CBUAE expects "annual cybersecurity reviews by independent and suitably qualified third parties" when choosing a third-party AI provider [11].
49. QCB: firms register every AI system and disclose to QCB data including "the provider of the AI system", annually and on request [15].
50. QCB: for a high-risk AI system, "any purchase, licensing or outsourcing agreement" needs QCB approval "prior to signing" [15].
51. NIST suggests contract clauses "which allow an organization to evaluate third-party GAI processes and standards" [02].

### Q8. How do we leave?
52. M-25-22 lists lock-in protections: "knowledge transfer, clear data and model portability practices, clear licensing terms, and pricing transparency" [07].
53. At contract end, M-25-22 asks for a "mutual understanding of format and usability of any data" and a plan for data transfers [07].
54. CBUAE asks institutions to "consider and try to utilise a range of AI providers if feasible" to avoid over-reliance on one [11].
55. CBUAE lists "termination/cease provisions" among outsourcing contract terms to consider [11].
56. The UK guidance says contracts should define "end-of-contract roles and processes" and the end of life of the AI system and its data [05].
57. OCP's key question: "How do we guard against vendor lock-in and ensure that contracts include clear exit strategies and data portability?" [08]

### Q9. What will we really pay, and how does it scale?
58. M-25-22's examples of transparent pricing: no "minimum spend requirements", and "uniform and publicly available prices" [07].
59. OCP lists "Clear delineation of charges for pilot vs. production environments" and asks how to track AI costs such as "compute, storage, API usage" [08].
60. The UK AI Playbook tells buyers to "provide guidance on budget to consider hidden costs" [06].
61. Example of a published price term: OpenAI says data residency is "included at no additional cost" for its Enterprise and Education plans [19].
(Episode 02 of this series covers AI costs in depth; keep this question short.)

### Q10. Who carries the risk if it infringes, or harms someone?
62. The UK guidance: "Allocate risk to the parties best able to manage it"; supplier liability may cover "technical, security and quality assurance" [05].
63. NIST warns about "non-standard terms that may amplify or defer liability in unexpected ways" and suggests "clear assignment of liability and responsibility for incidents" [02].
64. Microsoft says it will defend commercial Copilot customers against copyright suits over outputs and pay adverse judgments, "as long as the customer used the guardrails and content filters" [23].
65. Google Cloud describes two indemnities, for training data and for generated output; the output one only applies to listed products and if the customer did not try to infringe [24].
66. CBUAE: institutions "should remain responsible for outsourced AI functions" [11]. SDAIA's accountability principle names "vendors, procurers" among those responsible [16].

## Conflicts and dates
- **OpenAI inference location (changes often).** Computerworld (26 Nov 2025) reported residency covered data at rest only, with inference defaulting to the US [21]. OpenAI's current help page (undated, fetched 30 Nov 2026) lists UAE inference residency for ChatGPT Enterprise/Edu [19]. The help page is newer. Re-check right before recording, and say "as of" on air.
- **Microsoft UAE Copilot**: announced 14 Oct 2025 for "early 2026" [18]. We did not confirm general availability or the exact launch date. Say "announced".
- **NIST AI RMF**: version 1.0 (2023) is under revision [01]. Refer to it as "version 1.0, now being revised".
- **SDAIA GenAI guidelines date**: the copy we read (a mirror) has a "May 2025" footer, number SDAIA-P115E, version 1 [16]. The mirror's filename says 2024. The official SDAIA PDF did not return text. Use "SDAIA's guidelines" without a year, or check the official PDF.
- **QCB guideline**: issued 4 Sep 2024 (QNA) [14]. The detailed requirements come from a law firm summary [15], because the QCB PDF was unreachable. Check against the QCB text before quoting clause numbers.
- **CBUAE guidance note**: the rulebook shows "Issued on 11/2/2026" (11 February 2026) [11]. Series 2 ep 06 cites a CBUAE press release dated 23 Feb 2026. Use February 2026.
- **UK guidance**: the 2020 procurement guidelines [05] are older than the 2025 Playbook [06]. Both are live gov.uk pages; give the 2020 date when quoting [05].
- **OECD adherent count (47)** changes as countries join [04].
- **Vendor terms** (OpenAI, Microsoft, Google) change often. The indemnity posts are from 2023 [23][24], and covered product lists have probably changed since. Quote them only as examples of how such terms are built (conditions attached), not as current coverage.
- **OCP guidance** is marked 2025 and was uploaded November 2026; it was funded with AWS support [08]. Disclose that if it is quoted.

## Unverified
- Number of ISO/IEC 42001 certificates worldwide. A company press release (CoLab, 19 Nov 2026) says the ISO Survey 2025 recorded 271 accredited certificates as of 31 Dec 2025. We could not open the ISO Survey dataset (it needs an IAF CertSearch login), so this is not used.
- The exact text of the UAE Cyber Security Council's AI policy that Microsoft says Copilot complies with [18]. Not fetched.
- Contents of the Dubai AI Security Policy beyond the DESC launch release [17]. The policy text was not fetched.
- The QCB guideline's own wording and clause numbers (PDF unreachable). Secondary sites say clause 11 covers the approvals.
- Whether DIFC Regulation 10 moved to full enforcement in January 2026 (stated in series 2 from a law firm; not re-checked here).
- Saudi PDPL cross-border transfer rules and Saudi NCA cloud controls as they apply to AI vendors. Not researched for this episode; they fit episode 03 (data residency).
- Anthropic's data residency options today. Computerworld (Nov 2025) said US only [21]; not checked against Anthropic's own pages, so not used.
- The EU's model contractual clauses for AI procurement. Not fetched.

## Proposed outline
**Working title (58 chars):** 10 Questions to Ask Any AI Vendor Before You Sign a Contract

**First 15 seconds:** "Before you sign that AI contract, ask these ten questions. Every one comes from a regulator or a standards body, and the answers tell you more than any demo."

**Chapter 1: Why buying AI is different (about 1.5 min).** Regulators have started writing the buyer's questions down: NIST [1, 3], ISO 42001 [4, 5], UK [8, 9], US OMB [10], CBUAE [22, 37-39], QCB [40, 50]. Point to series 1 for the terms. Open the "10 questions" scorecard on screen.

**Chapter 2: Your data (Q1-Q2, about 2.5 min).** Training on your data: facts 12-16. Stored vs processed: facts 17-23, with the UAE examples (OpenAI UAE residency, Microsoft's "under normal operations"). Analogy below.

**Chapter 3: Proof, not promises (Q3-Q4, about 2.5 min).** Certificates and what they cover: facts 24-30 (Type 1 vs Type 2, ISO scope, DIFC's warning on misleading certification claims, the Saudi 42001 first). Testing on your own data: facts 31-36.

**Chapter 4: When things go wrong (Q5-Q7, about 2.5 min).** The off switch and human oversight: facts 37-40. Incidents and silent model updates: facts 41-46. Audit rights and the regulator's seat at the table: facts 47-51 (QCB approval before signing for high-risk AI).

**Chapter 5: The exit, the bill and the risk (Q8-Q10, about 2.5 min).** Exit and portability: facts 52-57. Pricing: facts 58-61 (pointer to ep 02). Liability and indemnities, described with no advice: facts 62-66. Close with the full scorecard and the disclaimer.

**Analogy (hardest idea: data "stored" vs "processed" in-region, and what a certificate really covers):** Leasing a car. The car is registered and parked in Dubai (data at rest), but where is it serviced? If the engine work is done in another country, the car still crosses the border (inference). And the dealer's "certified" badge may cover only the showroom, not the workshop. So ask to see the certificate's scope (Statement of Applicability), just as you would read the service history.

**On-screen visuals:**
- A 10-question scorecard that fills in, one tick per chapter; each question cites its source on screen (NIST, OMB, CBUAE, QCB...).
- A two-layer map: "where data is stored" vs "where it is processed", with UAE pins (Dubai, Abu Dhabi) and a dotted line for "may still leave: logins, billing, metadata" [19].
- A comparison card: SOC 2 Type 1 vs Type 2 vs ISO/IEC 42001 vs DIFC Regulation 10 certification (what is assessed, for how long) [09][03][13].
- The CBUAE oversight ladder: human-in / on / out of the loop [11].
- A contract-clause checklist card: training ban, test data, incident notice, new-version notice/rollback, audit rights, exit and data format, pricing, indemnity conditions.
- A Gulf regulator strip: CBUAE (Feb 2026), DIFC Reg 10 (Sep 2023), QCB (Sep 2024), SDAIA, DESC (Sep 2024).
No third-party video; all generated tech motion and source cards.

**Closing "what to watch next" question:** "You've asked where your data is processed. Next: why the answer decides which AI you can use at all. Episode 3, data residency." (Or point to Episode 2, "What AI really costs", from Q9.)

## Shorts
1. **"Stored is not processed."** Fact: OpenAI's help page separates data residency (storage) from inference residency (GPU processing), and says even inference residency does not keep all processing in-region [19]. Takeaway: ask "where is it stored?" and "where is it processed?" as two separate questions.
2. **"Can you switch it off?"** Fact: the UAE central bank's February 2026 guidance says financial firms should "at all times retain the clear and immediate ability, with human intervention, to cease use" of an AI system [11]. Takeaway: before buying, ask the vendor to show you the off switch.
3. **"Type 1 or Type 2?"** Fact: a SOC 2 Type 1 report has no opinion on whether controls actually worked; only Type 2 tests them over a period [09]. Takeaway: when a vendor says "SOC 2", ask which type, and for what period.
